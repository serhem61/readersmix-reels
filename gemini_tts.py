"""Readers Mix engine v5 — Natural Arabic TTS via Google Gemini Native TTS (Free Tier).

Uses the owner's existing free GEMINI_API_KEY over the v1beta generateContent REST API
with zero extra pip dependencies.

Key features:
- Model priority chain (Dec 2026 Free Tier):
    1. gemini-3.8-flash-tts        (studio-grade fidelity, Standard Arabic, speech_metadata)
    2. gemini-3.8-flash-lite-tts   (high-throughput low-latency, Standard Arabic)
    3. gemini-3.1-flash-tts-preview
    4. gemini-2.5-flash-preview-tts (legacy prebuiltVoiceConfig fallback)
  plus dynamic /v1beta/models discovery if hardcoded models return 404.
- Whole-video synthesis in ONE API call (scenes separated by natural pauses) to conserve
  free-tier RPD/RPM quota and guarantee consistent voice & room tone, then silence-based
  scene splitting (with automatic per-scene Gemini fallback if split is ambiguous).
- Fast, free CPU word-level timing alignment (micro-pause phrase matching + Arabic
  phonological weighting) so word-by-word karaoke captions stay in sync.
- Respects free-tier rate limits with Retry-After / exponential backoff on 429/503.
- Every HTTP call (synthesis and model discovery) runs in a small child process, which is
  killed and reaped on timeout before any retry or fallback starts.
"""
import base64
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
import numpy as np

SR = 44100
DEFAULT_GEMINI_VOICE = "Charon"  # Informative, clear, natural male narrator
DEFAULT_GEMINI_TTS_MODELS = [
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-2.5-flash-preview-tts",
]
CTA_MAX_DUR_S = 3.1

STYLE_PROMPTS = {
    "excited": (
        "Energetic, warm, engaging professional Arabic documentary and social-media narrator; "
        "crisp Modern Standard Arabic pronunciation, lively natural pacing, confident expressive "
        "intonation, human and non-robotic"
    ),
    "calm": (
        "Calm, warm, soothing professional Arabic narrator; crisp Modern Standard Arabic "
        "pronunciation, unhurried thoughtful pacing, gentle reassuring tone, human and non-robotic"
    ),
    "neutral": (
        "Clear, natural, authoritative professional Arabic narrator; crisp Modern Standard Arabic "
        "pronunciation, balanced conversational pacing, studio broadcast quality, non-robotic"
    ),
}

STYLE_ALIASES = {
    "enthusiastic": "excited",
    "energetic": "excited",
    "upbeat": "excited",
    "متحمس": "excited",
    "default": "excited",
    "": "excited",
    "normal": "neutral",
    "original": "neutral",
    "عادي": "neutral",
    "هادئ": "calm",
}

PRO_VOICE_ALIASES = {"pro", "gemini", "gemini-pro", "gemini-tts", "natural", "احترافي"}


def is_pro_voice_cfg(cfg):
    """Return True if cfg requests the natural Gemini Pro voice."""
    raw = cfg.get("voice_tts")
    if isinstance(raw, str):
        return raw.strip().lower() in PRO_VOICE_ALIASES
    if isinstance(raw, dict):
        v = str(raw.get("voice") or raw.get("mode") or "").strip().lower()
        return v in PRO_VOICE_ALIASES
    return False


def normalize_style(cfg):
    """Resolve voice_style from cfg into ('excited' | 'calm' | 'neutral')."""
    raw = cfg.get("voice_style")
    if not raw and isinstance(cfg.get("voice_tts"), dict):
        raw = cfg["voice_tts"].get("style") or cfg["voice_tts"].get("voice_style")
    key = str(raw or "").strip().lower()
    key = STYLE_ALIASES.get(key, key)
    return key if key in STYLE_PROMPTS else "excited"


def _resolve_gemini_voice(cfg):
    env_v = (os.environ.get("GEMINI_TTS_VOICE") or "").strip()
    if env_v:
        return env_v
    if isinstance(cfg.get("voice_tts"), dict):
        v = str(cfg["voice_tts"].get("gemini_voice") or "").strip()
        if v:
            return v
    return DEFAULT_GEMINI_VOICE


def _is_v38_model(model_name):
    m = (model_name or "").lower()
    return "3.8" in m or "3.9" in m or "4." in m


def _style_prefix(style_desc):
    """Natural-language style prefix accepted by every Gemini TTS model."""
    return f"Read the following Arabic narration verbatim as a {style_desc}:\n\n"


def _legacy_transcript(text):
    clean_text = re.sub(r"\s*<long pause>\s*", "...\n\n", text)
    return re.sub(r"\s*<short pause>\s*", "، ", clean_text)


def _build_request_payload(text, model_name, voice_name, style_name, schema="auto"):
    """Build a v1beta generateContent TTS payload using official REST field names.

    Gemini 3.8 REST (ai.google.dev generateContent TTS docs):
      parts[].text, parts[].speech_metadata.style,
      generationConfig.responseModalities=["AUDIO"],
      generationConfig.speechConfig.voiceConfig.voice
    Legacy 2.5/3.1 REST:
      generationConfig.speechConfig.voiceConfig.prebuiltVoiceConfig.voiceName
    Style is also sent as a natural-language prefix so older models still get direction.
    """
    style_desc = STYLE_PROMPTS.get(style_name, STYLE_PROMPTS["excited"])
    use_v38 = schema in ("v38", "v38_camel", "v38_prebuilt") or (
        schema == "auto" and _is_v38_model(model_name)
    )
    if use_v38:
        # Gemini 3.8 treats parts[].text as a verbatim transcript; style belongs in speech_metadata.
        # The natural-language prefix is still attached on the legacy schema fallback below.
        spoken = text
        part = {"text": spoken}
        if schema != "v38_camel":
            # Official generateContent REST example uses snake_case speech_metadata.
            part["speech_metadata"] = {"style": style_desc}
        else:
            part["speechMetadata"] = {"style": style_desc}
        voice_cfg = {"voice": voice_name}
        if schema == "v38_prebuilt":
            voice_cfg = {"prebuiltVoiceConfig": {"voiceName": voice_name}}
        return {
            "contents": [{
                "role": "user",
                "parts": [part],
            }],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": voice_cfg,
                },
            },
        }
    prompt_text = _style_prefix(style_desc) + _legacy_transcript(text)
    return {
        "contents": [{
            "role": "user",
            "parts": [{"text": prompt_text}],
        }],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice_name},
                },
            },
        },
    }


def _payload_variants(text, model_name, voice_name, style_name):
    """Primary official schema first, then close REST fallbacks if a 400 rejects a field."""
    if _is_v38_model(model_name):
        return [
            _build_request_payload(text, model_name, voice_name, style_name, schema="v38"),
            _build_request_payload(text, model_name, voice_name, style_name, schema="v38_camel"),
            _build_request_payload(text, model_name, voice_name, style_name, schema="v38_prebuilt"),
            _build_request_payload(text, model_name, voice_name, style_name, schema="legacy"),
        ]
    return [
        _build_request_payload(text, model_name, voice_name, style_name, schema="legacy"),
        _build_request_payload(text, model_name, voice_name, style_name, schema="v38"),
    ]


def _decode_audio_bytes(raw_bytes, mime_type=""):
    """Decode WAV (RIFF) or raw 16-bit signed LE mono PCM bytes into (float32_mono, sr)."""
    if not raw_bytes:
        raise ValueError("Gemini TTS returned empty audio payload")
    if raw_bytes[:4] == b"RIFF":
        with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
            sr = wf.getframerate()
            nch = wf.getnchannels()
            sw = wf.getsampwidth()
            frames = wf.readframes(wf.getnframes())
        if sw != 2:
            raise ValueError(f"Unsupported WAV sample width: {sw}")
        arr = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
        if nch > 1:
            arr = arr.reshape(-1, nch).mean(axis=1)
        return arr, int(sr)

    # Raw linear 16-bit signed LE PCM (default 24000 Hz)
    m = re.search(r"rate=(\d+)", mime_type or "", re.I)
    sr = int(m.group(1)) if m else 24000
    n_bytes = len(raw_bytes) - (len(raw_bytes) % 2)
    arr = np.frombuffer(raw_bytes[:n_bytes], dtype="<i2").astype(np.float32) / 32768.0
    return arr, sr


def resample_mono(sig, src_sr, dst_sr=SR):
    """High-quality fast mono resampling using linear interpolation on float32 numpy array."""
    if src_sr == dst_sr or len(sig) == 0:
        return sig.astype(np.float32, copy=False)
    dst_len = max(1, int(round(len(sig) * float(dst_sr) / float(src_sr))))
    x_old = np.linspace(0.0, 1.0, len(sig), endpoint=False)
    x_new = np.linspace(0.0, 1.0, dst_len, endpoint=False)
    return np.interp(x_new, x_old, sig).astype(np.float32)


def _discover_tts_models(api_key, timeout=20):
    """Query /v1beta/models to discover any newer Gemini TTS models if hardcoded ones 404."""
    url = f"{GEMINI_API_BASE.rstrip('/')}/models?pageSize=100"
    req = urllib.request.Request(url, headers={"x-goog-api-key": api_key})
    remaining = _remaining_budget()
    if remaining is not None:
        if remaining < MIN_REQUEST_S:
            raise _budget_error()
        timeout = min(float(timeout), 5.0, remaining)
    try:
        data = _read_json_bounded(req, timeout)
    except GeminiTTSBudgetExceeded:
        raise
    except Exception:
        return []
    found = []
    for item in data.get("models") or []:
        name = str(item.get("name") or "").removeprefix("models/")
        if "tts" in name.lower() and "pro" not in name.lower():
            found.append(name)
    # Prefer newer versions first
    found.sort(reverse=True)
    return found


# Whole-video time budget for ALL Gemini TTS HTTP calls of one reel (all models, retries and
# per-scene calls together). When it runs out, Gemini TTS raises and tts.py falls back to
# whole-video edge-tts, so a slow or rate-limited API cannot blow the ~3 minute target.
_BUDGET = {"deadline": None}


def _budget_s():
    try:
        return max(20.0, float(os.environ.get("GEMINI_TTS_BUDGET_S", "120")))
    except ValueError:
        return 120.0


def _remaining_budget():
    dl = _BUDGET.get("deadline")
    if dl is None:
        return None
    return dl - time.monotonic()


class GeminiTTSBudgetExceeded(RuntimeError):
    pass


MIN_REQUEST_S = 5.0


def _budget_error():
    return GeminiTTSBudgetExceeded(
        f"Gemini TTS time budget ({_budget_s():.0f}s) exhausted; falling back to edge-tts"
    )


# Overridable module attribute so tests can point both endpoints at a local server.
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
_HTTP_WORKER = Path(__file__).resolve().with_name("gemini_http_worker.py")
_CHILD_ENV_KEYS = (
    "PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "SYSTEMROOT",
    "SSL_CERT_FILE", "SSL_CERT_DIR",
    "http_proxy", "https_proxy", "no_proxy", "all_proxy",
    "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "ALL_PROXY",
)


def _stop_child(proc):
    """Terminate, then kill if needed, and always reap the child before returning."""
    if proc.poll() is None:
        try:
            proc.terminate()
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
    proc.wait()


def _read_json_bounded(req, timeout):
    """Fetch JSON in a separate process with a hard wall-clock limit.

    A thread cannot be cancelled, and urllib's timeout only limits individual socket
    operations. Killing this child process closes its sockets and ends the request, so no
    Gemini request is still running when a retry or the edge-tts fallback starts.
    The request, including the API key, is sent through the child's stdin.
    """
    remaining = _remaining_budget()
    if remaining is None:
        limit = float(timeout)
    else:
        if remaining < MIN_REQUEST_S:
            raise _budget_error()
        limit = min(float(timeout), remaining)

    end = time.monotonic() + limit
    payload = json.dumps({
        "url": req.full_url,
        "data": base64.b64encode(req.data).decode("ascii") if req.data is not None else None,
        "headers": dict(req.header_items()),
        "method": req.get_method(),
        "timeout": limit,
    }).encode("utf-8")
    # Do not pass the parent's other secrets (e.g. voice reference) to the child.
    env = {k: os.environ[k] for k in _CHILD_ENV_KEYS if k in os.environ}

    proc = subprocess.Popen(
        [sys.executable, "-I", str(_HTTP_WORKER)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=env,
        close_fds=True,
    )
    try:
        try:
            out, _ = proc.communicate(input=payload, timeout=max(0.0, end - time.monotonic()))
        except subprocess.TimeoutExpired:
            _stop_child(proc)
            left = _remaining_budget()
            if left is not None and left < MIN_REQUEST_S:
                raise _budget_error() from None
            raise TimeoutError(f"Gemini TTS request exceeded {limit:.1f}s") from None
        proc.wait()
    finally:
        try:
            _stop_child(proc)
        finally:
            for pipe in (proc.stdin, proc.stdout):
                if pipe is not None:
                    try:
                        pipe.close()
                    except OSError:
                        pass

    left = _remaining_budget()
    if left is not None and left <= 0:
        raise _budget_error()
    if proc.returncode != 0:
        raise RuntimeError(f"Gemini TTS HTTP worker exited with code {proc.returncode}")
    result = json.loads(out.decode("utf-8"))
    kind = result.get("kind")
    if kind == "ok":
        return result["data"]

    def redact(text):
        text = str(text)
        for k, v in req.header_items():
            if k.lower() == "x-goog-api-key" and v:
                text = text.replace(v, "***")
        return text

    if kind == "http":
        headers = {"Retry-After": result["retry_after"]} if result.get("retry_after") else {}
        raise urllib.error.HTTPError(
            req.full_url,
            int(result["code"]),
            redact(result.get("reason", "")),
            headers,
            io.BytesIO(redact(result.get("body", "")).encode("utf-8")),
        )
    if kind == "url":
        raise urllib.error.URLError(redact(result.get("error", "")))
    if kind == "timeout":
        raise TimeoutError(redact(result.get("error", "")))
    raise RuntimeError(redact(result.get("error", "Gemini TTS HTTP worker failed")))


def _call_gemini_tts_api(text, api_key, voice_name, style_name, models=None, max_retries=None, timeout=60):
    """Call Gemini TTS REST API with 429/503 retry+backoff and model fallback.
    Returns (float32_mono_44100, used_model)."""
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")

    if models is None:
        env_m = (os.environ.get("GEMINI_TTS_MODEL") or "").strip()
        models = ([env_m] if env_m else []) + [m for m in DEFAULT_GEMINI_TTS_MODELS if m != env_m]
    if max_retries is None:
        max_retries = int(os.environ.get("GEMINI_TTS_MAX_RETRIES", "3"))

    tried = set()
    queue = list(models)
    discovered = False
    last_err = None

    while queue:
        model = queue.pop(0)
        if not model or model in tried:
            continue
        tried.add(model)

        url = f"{GEMINI_API_BASE.rstrip('/')}/models/{model}:generateContent"
        variants = _payload_variants(text, model, voice_name, style_name)
        model_ok = False

        for variant_idx, payload in enumerate(variants):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            retry_variant = False

            for attempt in range(max_retries + 1):
                remaining = _remaining_budget()
                if remaining is not None and remaining < MIN_REQUEST_S:
                    raise GeminiTTSBudgetExceeded(
                        f"Gemini TTS time budget ({_budget_s():.0f}s) exhausted; falling back to edge-tts"
                    )
                req_timeout = timeout if remaining is None else min(float(timeout), remaining)
                req = urllib.request.Request(
                    url,
                    data=body,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": api_key,
                    },
                    method="POST",
                )
                try:
                    res_data = _read_json_bounded(req, req_timeout)
                    cands = res_data.get("candidates") or []
                    parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
                    audio_part = None
                    for pt in parts:
                        inline = pt.get("inlineData") or pt.get("inline_data")
                        if inline and inline.get("data"):
                            audio_part = inline
                            break
                    if not audio_part:
                        raise RuntimeError(f"Gemini TTS ({model}) returned HTTP 200 with no audio data")
                    raw_bytes = base64.b64decode(audio_part["data"])
                    mime = audio_part.get("mimeType") or audio_part.get("mime_type") or ""
                    sig, src_sr = _decode_audio_bytes(raw_bytes, mime)
                    if len(sig) < int(0.15 * src_sr):
                        raise RuntimeError(f"Gemini TTS ({model}) returned too-short audio ({len(sig)} samples)")
                    return resample_mono(sig, src_sr, SR), model

                except GeminiTTSBudgetExceeded:
                    raise
                except urllib.error.HTTPError as e:
                    code = e.code
                    err_body = ""
                    try:
                        err_body = e.read().decode("utf-8", errors="ignore")[:300]
                    except Exception:
                        pass
                    last_err = RuntimeError(f"Gemini TTS HTTP {code} on {model}: {err_body}")
                    if code == 404:
                        if not discovered:
                            discovered = True
                            for dm in _discover_tts_models(api_key):
                                if dm not in tried and dm not in queue:
                                    queue.append(dm)
                        model_ok = True
                        break  # try next model
                    if code == 400 and variant_idx < len(variants) - 1:
                        print(f"[WARN] Gemini TTS {model} HTTP 400 on schema variant {variant_idx}; trying alternate REST fields...")
                        retry_variant = True
                        break
                    # 429 on a free-tier model: one short retry at most, then try the next model
                    # (quotas are per model), instead of burning the budget on the same model.
                    retry_limit = min(max_retries, 1) if code == 429 else max_retries
                    if code in (429, 500, 502, 503, 504) and attempt < retry_limit:
                        retry_after = e.headers.get("Retry-After") if e.headers else None
                        try:
                            delay = float(retry_after) if retry_after else (2.0 * (2 ** attempt))
                        except ValueError:
                            delay = 2.0 * (2 ** attempt)
                        delay = min(delay, 8.0 if code == 429 else 15.0)
                        remaining = _remaining_budget()
                        if remaining is not None and delay > remaining - MIN_REQUEST_S:
                            raise GeminiTTSBudgetExceeded(
                                f"Gemini TTS time budget ({_budget_s():.0f}s) exhausted; falling back to edge-tts"
                            )
                        print(f"[WARN] Gemini TTS {model} HTTP {code}; retrying in {delay:.1f}s...")
                        time.sleep(delay)
                        continue
                    model_ok = True
                    break  # non-retryable or retries exhausted -> try next model
                except Exception as e:
                    last_err = e
                    if attempt < max_retries:
                        delay = min(2.0 * (2 ** attempt), 15.0)
                        remaining = _remaining_budget()
                        if remaining is not None and delay > remaining - MIN_REQUEST_S:
                            raise GeminiTTSBudgetExceeded(
                                f"Gemini TTS time budget ({_budget_s():.0f}s) exhausted; falling back to edge-tts"
                            )
                        print(f"[WARN] Gemini TTS {model} error ({e}); retrying in {delay:.1f}s...")
                        time.sleep(delay)
                        continue
                    model_ok = True
                    break
            if retry_variant:
                continue
            if model_ok:
                break

    raise last_err or RuntimeError("All Gemini TTS models failed")


def _trim_silence(sig, sr=SR, thresh_db=-38.0, pad_s=0.04):
    """Trim leading/trailing silence from float32 mono signal. Returns (trimmed, offset_s)."""
    if len(sig) == 0:
        return sig, 0.0
    peak = float(np.max(np.abs(sig)))
    if peak < 1e-5:
        return sig, 0.0
    thresh = peak * (10.0 ** (thresh_db / 20.0))
    win = max(1, int(0.015 * sr))
    env = np.convolve(np.abs(sig), np.ones(win, dtype=np.float32) / win, mode="same")
    nz = np.where(env > thresh)[0]
    if len(nz) == 0:
        return sig, 0.0
    pad = int(pad_s * sr)
    i0 = max(0, int(nz[0]) - pad)
    i1 = min(len(sig), int(nz[-1]) + pad)
    return sig[i0:i1], i0 / float(sr)


def _find_silence_runs(sig, sr=SR, thresh_db=-36.0, min_dur_s=0.22):
    """Find contiguous low-energy silence intervals as [(start_s, end_s, mid_s, depth_score), ...]."""
    if len(sig) == 0:
        return []
    peak = float(np.max(np.abs(sig)))
    if peak < 1e-5:
        return []
    frame_len = max(1, int(0.020 * sr))  # 20 ms frames
    hop = max(1, int(0.010 * sr))        # 10 ms hop
    n_frames = max(1, (len(sig) - frame_len) // hop + 1)
    rms = np.empty(n_frames, dtype=np.float32)
    for k in range(n_frames):
        s = k * hop
        seg = sig[s: s + frame_len]
        rms[k] = float(np.sqrt(np.mean(seg * seg) + 1e-12))

    thresh = peak * (10.0 ** (thresh_db / 20.0))
    is_sil = rms < thresh
    runs = []
    i = 0
    while i < n_frames:
        if is_sil[i]:
            j = i
            while j < n_frames and is_sil[j]:
                j += 1
            t0 = (i * hop) / float(sr)
            t1 = (j * hop + frame_len) / float(sr)
            dur = t1 - t0
            if dur >= min_dur_s:
                mean_e = float(np.mean(rms[i:j]))
                depth = dur / (mean_e / (peak + 1e-9) + 0.01)
                runs.append((t0, t1, 0.5 * (t0 + t1), depth))
            i = j
        else:
            i += 1
    return runs


def _arabic_word_weight(word):
    """Estimate relative speaking duration weight of an Arabic/Latin token."""
    w = (word or "").strip()
    if not w:
        return 0.5
    # Count base letters (excluding diacritics)
    letters = re.findall(r"[\u0621-\u064A\u066E-\u06D3A-Za-z0-9]", w)
    long_vowels = re.findall(r"[اويآى]", w)
    shadda = w.count("\u0651")
    base = max(1.5, float(len(letters)) + 0.35 * len(long_vowels) + 0.4 * shadda)
    # Pause bonus for trailing punctuation
    if w[-1] in ".؟!":
        base += 2.2
    elif w[-1] in "،,:;؛":
        base += 1.2
    return base


def _scene_text_weight(text):
    tokens = (text or "").strip().split()
    if not tokens:
        return 1.0
    return sum(_arabic_word_weight(t) for t in tokens)


def split_audio_to_scenes(full_sig, scene_texts, sr=SR):
    """Split a single whole-video waveform into per-scene segments using detected silences.
    Returns list of float32 arrays (one per non-empty scene) or None if split is unreliable."""
    n = len(scene_texts)
    if n == 0:
        return []
    trimmed, _ = _trim_silence(full_sig, sr=sr, thresh_db=-38.0, pad_s=0.05)
    total_dur = len(trimmed) / float(sr)
    if n == 1:
        return [trimmed]
    if total_dur < 0.4 * n:
        return None

    weights = [_scene_text_weight(t) for t in scene_texts]
    total_w = sum(weights) or 1.0
    cum = []
    acc = 0.0
    for w in weights[:-1]:
        acc += w
        cum.append(total_dur * (acc / total_w))

    # Try progressively slightly looser silence thresholds if needed
    silences = _find_silence_runs(trimmed, sr=sr, thresh_db=-34.0, min_dur_s=0.22)
    if len(silences) < n - 1:
        silences = _find_silence_runs(trimmed, sr=sr, thresh_db=-30.0, min_dur_s=0.14)
    if len(silences) < n - 1:
        return None

    # Ignore leading/trailing silences near the very edges
    inner_sil = [s for s in silences if 0.30 < s[2] < (total_dur - 0.30)]
    if len(inner_sil) < n - 1:
        return None

    # Greedy monotonic matching of each expected boundary to best nearby silence valley
    chosen = []
    last_t = 0.25
    max_window = max(2.8, total_dur * 0.28)
    for idx, exp_t in enumerate(cum):
        remaining_needed = (n - 1) - idx - 1
        max_allowed_t = total_dur - 0.35 * (remaining_needed + 1)
        cands = [
            s for s in inner_sil
            if last_t + 0.35 <= s[2] <= max_allowed_t and abs(s[2] - exp_t) <= max_window
        ]
        if not cands:
            return None
        # Score: prefer close to expected proportional timestamp AND longer/deeper silence
        best = max(
            cands,
            key=lambda s: (s[1] - s[0]) * 2.5 - abs(s[2] - exp_t) * 0.65,
        )
        chosen.append(best[2])
        last_t = best[2]

    # Slice into n segments and validate each segment has real speech energy
    bounds = [0.0] + chosen + [total_dur]
    segs = []
    for i in range(n):
        i0 = int(round(bounds[i] * sr))
        i1 = int(round(bounds[i + 1] * sr))
        seg, _ = _trim_silence(trimmed[i0:i1], sr=sr, thresh_db=-38.0, pad_s=0.04)
        if len(seg) < int(0.30 * sr) or float(np.max(np.abs(seg))) < 1e-4:
            return None
        segs.append(seg)
    return segs


def align_words_to_audio(sig, text, sr=SR, t_offset=0.0):
    """Derive word-level timestamps on CPU (free, <10ms) using micro-pause phrase detection
    + Arabic phonological character/syllable weighting."""
    words = (text or "").strip().split()
    if not words:
        return []
    dur = len(sig) / float(sr)
    if dur <= 0.05:
        return []

    # Split text into punctuation-delimited phrases
    phrases = []
    cur = []
    for w in words:
        cur.append(w)
        if w[-1] in ".؟!،,;؛:":
            phrases.append(cur)
            cur = []
    if cur:
        phrases.append(cur)

    # Detect internal micro-silences (>= 130 ms) to anchor phrases when count matches
    silences = _find_silence_runs(sig, sr=sr, thresh_db=-34.0, min_dur_s=0.13)
    inner_sil = [s for s in silences if 0.18 < s[2] < (dur - 0.18)]

    if len(phrases) > 1 and len(inner_sil) >= len(phrases) - 1:
        p_weights = [sum(_arabic_word_weight(w) for w in ph) for ph in phrases]
        tot_pw = sum(p_weights) or 1.0
        exp_bounds = []
        acc = 0.0
        for pw in p_weights[:-1]:
            acc += pw
            exp_bounds.append(dur * (acc / tot_pw))

        chosen = []
        last_t = 0.10
        ok = True
        for exp_t in exp_bounds:
            cands = [s for s in inner_sil if s[2] > last_t + 0.15 and abs(s[2] - exp_t) <= max(1.2, dur * 0.25)]
            if not cands:
                ok = False
                break
            best = min(cands, key=lambda s: abs(s[2] - exp_t))
            chosen.append(best)
            last_t = best[2]

        if ok and len(chosen) == len(phrases) - 1:
            spans = []
            prev_end = 0.0
            for s in chosen:
                spans.append((prev_end, max(prev_end + 0.12, s[0])))
                prev_end = min(dur - 0.05, s[1])
            spans.append((prev_end, dur))
            out = []
            for ph, (p0, p1) in zip(phrases, spans):
                out.extend(_distribute_words_in_span(ph, p0, p1, t_offset))
            return out

    return _distribute_words_in_span(words, 0.0, dur, t_offset)


def _distribute_words_in_span(words, start_s, end_s, t_offset):
    span = max(0.10, end_s - start_s)
    weights = [_arabic_word_weight(w) for w in words]
    tot = sum(weights) or 1.0
    out = []
    cur = start_s
    for w, wt in zip(words, weights):
        wdur = span * (wt / tot)
        ws = t_offset + cur
        we = t_offset + cur + max(0.08, wdur * 0.94)
        out.append({"text": w, "start": round(ws, 3), "end": round(we, 3)})
        cur += wdur
    return out


def _write_wav_mono(path, samples, sr=SR):
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _chunk_captions(all_words, max_words=3, max_chars=24):
    """Group word timestamps into punchy 2-3 word karaoke caption phrases."""
    phrases = []
    cur = []
    cur_chars = 0
    for w in all_words:
        txt = (w.get("text") or "").strip()
        if not txt:
            continue
        would_exceed = (
            len(cur) >= max_words
            or (cur and cur_chars + 1 + len(txt) > max_chars)
            or (cur and (w["start"] - cur[-1]["end"]) > 0.65)
        )
        if would_exceed:
            phrases.append({
                "start": round(cur[0]["start"], 3),
                "end": round(cur[-1]["end"], 3),
                "text": " ".join(x["text"] for x in cur),
                "words": list(cur),
            })
            cur = []
            cur_chars = 0
        cur.append(w)
        cur_chars += len(txt) + (1 if len(cur) > 1 else 0)
        if txt[-1] in ".؟!،":
            phrases.append({
                "start": round(cur[0]["start"], 3),
                "end": round(cur[-1]["end"], 3),
                "text": " ".join(x["text"] for x in cur),
                "words": list(cur),
            })
            cur = []
            cur_chars = 0
    if cur:
        phrases.append({
            "start": round(cur[0]["start"], 3),
            "end": round(cur[-1]["end"], 3),
            "text": " ".join(x["text"] for x in cur),
            "words": list(cur),
        })
    return phrases


def synthesize_scenes(cfg, cache_root, api_key=None, fallback_from_clone=False):
    """Synthesize whole-video narration using Google Gemini Native TTS (free tier).
    Returns dict compatible with tts.synthesize_scenes(), or raises on failure so caller
    can fall back to whole-video Edge-TTS."""
    api_key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY missing; cannot run Gemini TTS")

    scenes = cfg.get("scenes") or []
    if not scenes:
        return None

    style_name = normalize_style(cfg)
    voice_name = _resolve_gemini_voice(cfg)
    cdir = Path(cache_root) / "tts"
    cdir.mkdir(parents=True, exist_ok=True)

    narr_list = [(sc.get("narr") or "").strip() for sc in scenes]
    env_model = (os.environ.get("GEMINI_TTS_MODEL") or "").strip()
    sig_payload = json.dumps({
        "engine": "gemini_tts_v1",
        "voice": voice_name,
        "style": style_name,
        "narr": narr_list,
        # Requested model preference, so changing GEMINI_TTS_MODEL never reuses another model's audio
        "model_pref": env_model or DEFAULT_GEMINI_TTS_MODELS[0],
    }, ensure_ascii=False, sort_keys=True)
    key = hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()[:16]
    wav_file = cdir / f"gemini_{key}.wav"
    meta_file = cdir / f"gemini_{key}.json"

    if wav_file.exists() and meta_file.exists():
        data = json.loads(meta_file.read_text(encoding="utf-8"))
        data["voice_path"] = str(wav_file)
        data["voice_engine"] = "gemini_fallback" if fallback_from_clone else "gemini_tts"
        return data

    prev_deadline = _BUDGET.get("deadline")
    _BUDGET["deadline"] = time.monotonic() + _budget_s()
    try:
        return _synthesize_uncached(
            cfg, scenes, narr_list, style_name, voice_name, api_key,
            wav_file, meta_file, fallback_from_clone,
        )
    finally:
        _BUDGET["deadline"] = prev_deadline


def _synthesize_uncached(cfg, scenes, narr_list, style_name, voice_name, api_key,
                         wav_file, meta_file, fallback_from_clone):
    # Indices of scenes that actually have narration
    active_indices = [i for i, t in enumerate(narr_list) if t]
    active_texts = [narr_list[i] for i in active_indices]

    scene_audio = {}
    used_model = None

    if active_texts:
        # 1. Try single-call whole-video synthesis with <long pause> between scenes
        joined_38 = " <long pause> ".join(active_texts)
        full_sig, used_model = _call_gemini_tts_api(
            joined_38, api_key=api_key, voice_name=voice_name, style_name=style_name
        )
        segs = split_audio_to_scenes(full_sig, active_texts, sr=SR)
        if segs is not None and len(segs) == len(active_indices):
            for idx, seg in zip(active_indices, segs):
                scene_audio[idx] = seg
        else:
            # 2. If silence split was ambiguous, synthesize per-scene with the SAME model & voice
            print(f"[INFO] Gemini TTS single-call silence split ambiguous ({len(active_indices)} scenes); synthesizing per-scene with {used_model}...")
            for idx, txt in zip(active_indices, active_texts):
                seg, _ = _call_gemini_tts_api(
                    txt, api_key=api_key, voice_name=voice_name, style_name=style_name, models=[used_model]
                )
                seg, _ = _trim_silence(seg, sr=SR, thresh_db=-38.0, pad_s=0.04)
                scene_audio[idx] = seg

    # Assemble timeline with natural scene lead-in and pause spacing (matching tts.py)
    lead_mult = 0.85 if style_name == "excited" else 1.0
    pause_mult = 0.80 if style_name == "excited" else 1.0

    chunks = []
    timings = []
    t_cur = 0.0

    for idx, sc in enumerate(scenes):
        sc_type = sc.get("type", "")
        is_cta = (sc_type == "cta")
        is_hook = (sc_type == "hook")
        lead_s = (0.04 if is_hook else (0.10 if is_cta else 0.14)) * lead_mult
        pause_s = (0.12 if is_hook else (0.20 if is_cta else 0.24)) * pause_mult

        sig = scene_audio.get(idx)
        narr = narr_list[idx]
        if sig is None or len(sig) == 0:
            dur = float(sc.get("dur") or (2.4 if is_cta else 3.0))
            chunks.append(np.zeros(int(round(dur * SR)), dtype=np.float32))
            timings.append({
                "index": idx,
                "start": round(t_cur, 3),
                "end": round(t_cur + dur, 3),
                "dur": round(dur, 3),
                "words": [],
            })
            t_cur += dur
            continue

        # Normalize peak of each scene gently so volume is rock-steady across scenes
        peak = float(np.max(np.abs(sig)))
        if peak > 1e-4:
            sig = sig * (0.85 / peak)

        speech_dur = len(sig) / float(SR)
        if is_cta and (lead_s + speech_dur + pause_s) > CTA_MAX_DUR_S:
            target_speech = max(1.4, CTA_MAX_DUR_S - lead_s - pause_s)
            if speech_dur > target_speech:
                sig = resample_mono(sig, int(round(SR * (speech_dur / target_speech))), SR)
                speech_dur = len(sig) / float(SR)

        scene_dur = max(1.6 if is_hook else (1.8 if is_cta else 2.2), lead_s + speech_dur + pause_s)
        total_samples = int(round(scene_dur * SR))
        buf = np.zeros(total_samples, dtype=np.float32)
        lead_n = int(round(lead_s * SR))
        end_n = min(total_samples, lead_n + len(sig))
        if end_n > lead_n:
            buf[lead_n:end_n] = sig[: end_n - lead_n]

        sc_words = align_words_to_audio(sig, narr, sr=SR, t_offset=t_cur + lead_s)
        chunks.append(buf)
        timings.append({
            "index": idx,
            "start": round(t_cur, 3),
            "end": round(t_cur + scene_dur, 3),
            "dur": round(scene_dur, 3),
            "words": sc_words,
            "timing_source": "audio_estimated",
        })
        t_cur += scene_dur

    full_audio = np.concatenate(chunks) if chunks else np.zeros(SR, dtype=np.float32)
    _write_wav_mono(wav_file, full_audio, sr=SR)

    data = {
        "voice_path": str(wav_file),
        "voice": f"gemini:{voice_name}",
        "model": used_model or DEFAULT_GEMINI_TTS_MODELS[0],
        "voice_style": style_name,
        "scenes": timings,
        "captions": [ph for s in timings for ph in _chunk_captions(s["words"])],
        "total_dur": round(len(full_audio) / float(SR), 3),
        "mode": "gemini_tts",
        "voice_engine": "gemini_fallback" if fallback_from_clone else "gemini_tts",
    }
    meta_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data
