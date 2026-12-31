"""Readers Mix engine v5 — Arabic neural TTS with whole-video fallback chain:
  1. clone (owner's VoxCPM cloned voice) -> Gemini Pro -> Edge-TTS
  2. pro   (Google Gemini Native TTS, free tier) -> Edge-TTS
  3. edge  (Edge-TTS Arabic neural voice, parallel per-scene + natural prosody)

Never mixes two voices in the same video. If every voice path fails, the job fails
  clearly instead of shipping a video without narration."""
import asyncio
import hashlib
import json
import os
import re
import subprocess
import threading
import wave
from pathlib import Path
import numpy as np

SR = 44100
DEFAULT_VOICE = "pro"
DEFAULT_EDGE_VOICE = "ar-SA-HamedNeural"
DEFAULT_EDGE_RATE = "+7%"
DEFAULT_EDGE_PITCH = "+1Hz"
CTA_MAX_DUR_S = 1.95
# Reduced from 1800s (30m) to 540s (9m) default so a congested public demo never stalls a job for 25+ min.
CLONE_TIMEOUT_S = int(os.environ.get("RMR_CLONE_TIMEOUT_S", "180"))

EDGE_STYLE_PROSODY = {
    "excited": ("+7%", "+1Hz"),
    "calm": ("-2%", "-1Hz"),
    "neutral": ("+3%", "+0Hz"),
}

RECOMMENDED_VOICES = {
    "pro": "صوت احترافي طبيعي (Gemini) — نبرة بشرية طبيعية مجانية عبر مفتاح Gemini",
    "clone": "صوتي (مستنسخ) — صوت صاحب القناة عبر VoxCPM",
    "ar-SA-HamedNeural": "سعودي — رجالي عميق وواثق (احتياطي ممتاز للمحتوى المعرفي)",
    "ar-AE-HamdanNeural": "إماراتي — رجالي فصيح ودافئ",
    "ar-SA-ZariyahNeural": "سعودي — نسائي واضح وهادئ",
    "ar-EG-ShakirNeural": "مصري — رجالي حيوي وواضح",
    "ar-EG-SalmaNeural": "مصري — نسائي دافئ وسلس",
    "ar-DZ-IsmaelNeural": "جزائري — رجالي",
    "ar-DZ-AminaNeural": "جزائري — نسائي",
    "ar-JO-TaimNeural": "أردني — رجالي متزن",
}

_EDGE_ALIASES = {
    "hamed": "ar-SA-HamedNeural",
    "hamdan": "ar-AE-HamdanNeural",
    "shakir": "ar-EG-ShakirNeural",
}


def _resolve_edge_prosody(cfg, explicit_rate=None, explicit_pitch=None):
    import gemini_tts
    style = gemini_tts.normalize_style(cfg)
    s_rate, s_pitch = EDGE_STYLE_PROSODY.get(style, (DEFAULT_EDGE_RATE, DEFAULT_EDGE_PITCH))
    return (explicit_rate or s_rate), (explicit_pitch or s_pitch)


def _naturalize_arabic_text(text):
    """Add subtle phrase breaks to long unpunctuated Arabic clauses so edge-tts breathes naturally."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    if not t:
        return t
    # If a sentence has >10 words with no comma/punctuation, insert a light Arabic comma before connectors
    if len(t.split()) >= 10 and not any(ch in t for ch in "،,؛;:"):
        t = re.sub(r"\s+(لكن|ولكن|لأن|لذلك|بينما|حتى|ثم|وبعدها|عندها)\s+", r"، \1 ", t, count=2)
    return t


def _parse_tts_cfg(cfg):
    raw = cfg.get("voice_tts")
    if not raw:
        return None
    rate_def, pitch_def = _resolve_edge_prosody(cfg)
    if raw is True:
        return {"voice": DEFAULT_EDGE_VOICE, "rate": rate_def, "pitch": pitch_def}
    if isinstance(raw, str):
        voice = raw.strip()
        vl = voice.lower()
        if vl == "clone":
            return {"voice": "clone", "rate": rate_def, "pitch": pitch_def}
        if vl in _EDGE_ALIASES:
            voice = _EDGE_ALIASES[vl]
        return {"voice": voice, "rate": rate_def, "pitch": pitch_def}
    if isinstance(raw, dict):
        voice = str(raw.get("voice", DEFAULT_EDGE_VOICE)).strip()
        vl = voice.lower()
        if vl == "clone":
            voice = "clone"
        elif vl in _EDGE_ALIASES:
            voice = _EDGE_ALIASES[vl]
        rate, pitch = _resolve_edge_prosody(cfg, raw.get("rate"), raw.get("pitch"))
        return {
            "voice": voice or DEFAULT_EDGE_VOICE,
            "rate": str(rate),
            "pitch": str(pitch),
        }
    return None


def _clone_fallback_warning(reason, target=DEFAULT_EDGE_VOICE):
    print(
        "تحذير: تعذّر استخدام الصوت المستنسخ (%s)؛ سيتم الرجوع لصوت بديل (%s / %s) حتى لا يفشل الفيديو. / "
        "WARNING: cloned voice failed (%s); falling back to %s (or %s) so the video can finish."
        % (reason, target, DEFAULT_EDGE_VOICE, reason, target, DEFAULT_EDGE_VOICE)
    )


def _run_clone_with_timeout(cfg, cache_root, timeout_s=None):
    """Run clone_tts in a daemon thread so a hung demo cannot stall the whole job."""
    import clone_tts

    if timeout_s is None:
        timeout_s = CLONE_TIMEOUT_S
    box = {}

    def worker():
        try:
            box["data"] = clone_tts.synthesize_scenes_clone(cfg, cache_root)
        except Exception as exc:
            box["err"] = exc

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    thread.join(timeout_s)
    if thread.is_alive():
        raise TimeoutError("cloned voice timed out after %ss" % timeout_s)
    if "err" in box:
        raise box["err"]
    return box.get("data")


def _decode_mp3_to_float(mp3_path, sr=SR):
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(mp3_path), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"],
        capture_output=True,
    )
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(f"ffmpeg failed decoding TTS mp3: {r.stderr.decode('utf-8', 'replace')}")
    return np.frombuffer(r.stdout, np.float32).copy()


def _trim_silence(x, sr=SR, thresh=0.008, pad_s=0.05):
    if len(x) == 0:
        return x, 0.0
    above = np.where(np.abs(x) > thresh)[0]
    if len(above) == 0:
        return x, 0.0
    pad = int(pad_s * sr)
    start = max(0, int(above[0]) - pad)
    end = min(len(x), int(above[-1]) + pad)
    return x[start:end], start / sr


def _write_wav_mono(path, x, sr=SR):
    x16 = (np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(x16.tobytes())


async def _synth_one(text, voice, rate, pitch, out_mp3):
    import edge_tts
    spoken = _naturalize_arabic_text(text)
    comm = edge_tts.Communicate(spoken, voice=voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    words = []
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                t0 = chunk["offset"] / 1e7
                dur = max(0.06, chunk["duration"] / 1e7)
                wtxt = str(chunk["text"]).strip()
                if wtxt:
                    words.append({"text": wtxt, "start": round(t0, 3), "end": round(t0 + dur, 3)})
    return words


def chunk_captions(words, max_words=3, max_chars=24):
    """Group word-level timestamps into crisp 2-4 word karaoke caption phrases."""
    phrases = []
    cur = []
    cur_chars = 0
    for w in words:
        t = w["text"]
        need_break = False
        if cur and (len(cur) >= max_words or (cur_chars + len(t) + 1 > max_chars and len(cur) >= 2)):
            need_break = True
        if cur and (w["start"] - cur[-1]["end"] > 0.55):
            need_break = True
        if need_break:
            phrases.append({
                "start": cur[0]["start"],
                "end": cur[-1]["end"],
                "words": cur,
            })
            cur = []
            cur_chars = 0
        cur.append(w)
        cur_chars += len(t) + 1
        if t.endswith((".", "؟", "!", "،", "؛", ":")):
            if len(cur) >= 2 or t.endswith((".", "؟", "!")):
                phrases.append({
                    "start": cur[0]["start"],
                    "end": cur[-1]["end"],
                    "words": cur,
                })
                cur = []
                cur_chars = 0
    if cur:
        phrases.append({
            "start": cur[0]["start"],
            "end": cur[-1]["end"],
            "words": cur,
        })
    return phrases


class NarrationError(RuntimeError):
    """Raised when no TTS engine could produce narration for the whole video."""


EDGE_TTS_ATTEMPTS = max(1, int(os.environ.get("RMR_EDGE_TTS_ATTEMPTS", "2")))


def voice_file_problem(path):
    """Return None if path is a decodable, non-silent narration file, else a short reason."""
    if not path:
        return "no narration file"
    p = Path(path)
    if not p.exists() or p.stat().st_size < 128:
        return f"narration file missing or empty: {p}"
    try:
        import voice as V
        V.decode(str(p), 16000, 1)
    except Exception as exc:
        return f"narration file unusable ({exc})"
    return None


def _offline_fallback(scenes):
    """Proportional word timings WITHOUT any voice audio (voice_path is None).

    Kept for callers that only need estimated timings (e.g. previews). The render
    pipeline never uses it: synthesize_scenes() raises NarrationError instead."""
    t = 0.0
    timings = []
    all_words = []
    for idx, sc in enumerate(scenes):
        narr = (sc.get("narr") or sc.get("title") or "").strip()
        raw_words = [w for w in narr.split() if w]
        default_dur = float(sc.get("dur") or max(2.2, len(raw_words) * 0.42 + 0.6))
        if sc.get("type") == "cta":
            default_dur = float(sc.get("dur") or max(2.8, len(raw_words) * 0.45 + 0.9))
        sc_words = []
        if raw_words:
            speak_dur = max(0.8, default_dur - 0.35)
            step = speak_dur / len(raw_words)
            for j, rw in enumerate(raw_words):
                ws = round(t + 0.12 + j * step, 3)
                we = round(ws + max(0.12, step * 0.92), 3)
                wobj = {"text": rw, "start": ws, "end": we}
                sc_words.append(wobj)
                all_words.append(wobj)
        timings.append({
            "index": idx,
            "start": round(t, 3),
            "end": round(t + default_dur, 3),
            "dur": round(default_dur, 3),
            "words": sc_words,
        })
        t += default_dur
    return {
        "voice_path": None,
        "scenes": timings,
        "captions": [ph for s in timings for ph in chunk_captions(s["words"])],
        "total_dur": round(t, 3),
        "mode": "offline_fallback",
    }


def synthesize_scenes(cfg, cache_root):
    """Synthesize whole-video Arabic TTS audio and return timing + caption data.
    Fallback chain (always whole-video, never mixes two voices):
      - clone -> clone_tts -> gemini_tts (if GEMINI_API_KEY) -> edge-tts
      - pro   -> gemini_tts -> edge-tts
      - edge  -> edge-tts
    Returns None if voice_tts is not enabled in cfg."""
    import clone_tts
    import gemini_tts

    requested_clone = clone_tts.is_clone_cfg(cfg)
    requested_pro = gemini_tts.is_pro_voice_cfg(cfg)

    if requested_clone:
        try:
            cloned = _run_clone_with_timeout(cfg, cache_root)
            problem = voice_file_problem(cloned.get("voice_path")) if cloned else "empty clone result"
            if cloned and not problem:
                cloned.setdefault("voice_engine", "demo_clone")
                return cloned
            _clone_fallback_warning(problem or "empty clone result", target="gemini_tts")
        except Exception as e:
            _clone_fallback_warning(e, target="gemini_tts")

        # Try natural Gemini Pro voice whole-video before falling back to Edge-TTS
        if (os.environ.get("GEMINI_API_KEY") or "").strip():
            try:
                gdata = gemini_tts.synthesize_scenes(cfg, cache_root, fallback_from_clone=True)
                if gdata and not voice_file_problem(gdata.get("voice_path")):
                    return gdata
                if gdata:
                    print("[WARN] Gemini Pro fallback returned no usable narration audio; falling back to edge-tts.")
            except Exception as ge:
                print(f"[WARN] Gemini Pro fallback failed ({ge}); falling back to edge-tts {DEFAULT_EDGE_VOICE}.")

        cfg = dict(cfg)
        rate, pitch = _resolve_edge_prosody(cfg)
        cfg["voice_tts"] = {"voice": DEFAULT_EDGE_VOICE, "rate": rate, "pitch": pitch}
        cfg["_requested_voice"] = "clone"

    elif requested_pro:
        try:
            gdata = gemini_tts.synthesize_scenes(cfg, cache_root, fallback_from_clone=False)
            if gdata and not voice_file_problem(gdata.get("voice_path")):
                return gdata
            if gdata:
                ge = "Gemini returned no usable narration audio"
                print(
                    f"تحذير: تعذّر استخدام صوت Gemini الاحترافي ({ge})؛ سيتم الرجوع لصوت {DEFAULT_EDGE_VOICE}. / "
                    f"WARNING: Gemini Pro voice failed ({ge}); falling back to edge-tts {DEFAULT_EDGE_VOICE}."
                )
        except Exception as ge:
            print(
                f"تحذير: تعذّر استخدام صوت Gemini الاحترافي ({ge})؛ سيتم الرجوع لصوت {DEFAULT_EDGE_VOICE}. / "
                f"WARNING: Gemini Pro voice failed ({ge}); falling back to edge-tts {DEFAULT_EDGE_VOICE}."
            )
        cfg = dict(cfg)
        rate, pitch = _resolve_edge_prosody(cfg)
        cfg["voice_tts"] = {"voice": DEFAULT_EDGE_VOICE, "rate": rate, "pitch": pitch}
        cfg["_requested_voice"] = "pro"

    tcfg = _parse_tts_cfg(cfg)
    if not tcfg:
        return None
    scenes = cfg.get("scenes") or []
    if not scenes:
        return None

    key_payload = {
        "v": 5,
        "tts": tcfg,
        "scenes": [
            {
                "narr": (s.get("narr") or "").strip(),
                "type": s.get("type", ""),
                "pause": s.get("pause"),
                "min_dur": s.get("min_dur"),
            }
            for s in scenes
        ],
    }
    h = hashlib.sha256(json.dumps(key_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
    cdir = Path(cache_root) / "tts" / h
    meta_file = cdir / "tts_meta.json"
    wav_file = cdir / "voice_tts.wav"

    if meta_file.exists() and wav_file.exists() and not voice_file_problem(wav_file):
        data = json.loads(meta_file.read_text(encoding="utf-8"))
        data["voice_path"] = str(wav_file)
        if str(cfg.get("_requested_voice") or "") in ("clone", "pro"):
            data["voice_engine"] = "edge_fallback"
        return data

    cdir.mkdir(parents=True, exist_ok=True)
    voice = tcfg["voice"]
    rate = tcfg["rate"]
    pitch = tcfg["pitch"]

    async def _run_all():
        # Synthesize all scenes concurrently (3-4x faster than sequential loop)
        async def _one(idx, sc):
            narr = (sc.get("narr") or "").strip()
            if not narr:
                return (None, [])
            mp3 = cdir / f"s{idx:02d}.mp3"
            words = await _synth_one(narr, voice, rate, pitch, mp3)
            return (mp3, words)

        return await asyncio.gather(*(_one(idx, sc) for idx, sc in enumerate(scenes)))

    raw_results = None
    last_err = None
    for attempt in range(1, EDGE_TTS_ATTEMPTS + 1):
        try:
            raw_results = asyncio.run(_run_all())
            missing = [
                idx for idx, (sc, (mp3, _w)) in enumerate(zip(scenes, raw_results))
                if (sc.get("narr") or "").strip() and (mp3 is None or not mp3.exists() or mp3.stat().st_size < 128)
            ]
            if missing:
                raise RuntimeError(f"edge-tts returned no audio for scene(s) {missing}")
            last_err = None
            break
        except Exception as e:
            last_err = e
            raw_results = None
            print(f"WARN: edge-tts attempt {attempt}/{EDGE_TTS_ATTEMPTS} failed ({e}).")
    if raw_results is None:
        # Never ship a video without narration: fail clearly instead of silent timing.
        raise NarrationError(
            "فشل توليد التعليق الصوتي: تعذّر استخدام كل أصوات السرد (المستنسخ / Gemini / edge-tts). "
            "لم يتم إنتاج فيديو بدون صوت. أعد المحاولة بعد قليل. / "
            f"Narration failed: every TTS path failed (last edge-tts error: {last_err}). "
            "No video without narration was produced."
        )

    chunks = []
    timings = []
    all_words = []
    t_cur = 0.0

    for idx, (sc, (mp3, words)) in enumerate(zip(scenes, raw_results)):
        is_cta = sc.get("type") == "cta"
        is_hook = idx == 0 or sc.get("type") == "hook"
        lead_s = 0.05 if is_hook else 0.08
        pause_s = float(sc.get("pause", 0.28 if is_cta else (0.14 if is_hook else 0.18)))
        min_dur = float(sc.get("min_dur", 1.65 if is_cta else 1.5))

        tempo_scale = 1.0
        if mp3 and mp3.exists():
            sig = _decode_mp3_to_float(mp3, sr=SR)
            sig, trim_off = _trim_silence(sig, sr=SR)
            speech_dur = len(sig) / SR
            if is_cta and (lead_s + speech_dur + pause_s) > CTA_MAX_DUR_S and speech_dur > 0.5:
                target_speech = max(1.6, CTA_MAX_DUR_S - lead_s - pause_s)
                tempo_scale = min(1.38, speech_dur / target_speech)
                if tempo_scale > 1.03:
                    fast_wav = cdir / f"s{idx:02d}_fast.wav"
                    _write_wav_mono(fast_wav, sig, sr=SR)
                    r_sp = subprocess.run(
                        [
                            "ffmpeg", "-y", "-v", "error", "-i", str(fast_wav),
                            "-af", f"atempo={tempo_scale:.4f}",
                            "-f", "f32le", "-ac", "1", "-ar", str(SR), "-",
                        ],
                        capture_output=True,
                    )
                    if r_sp.returncode == 0 and r_sp.stdout:
                        sig = np.frombuffer(r_sp.stdout, np.float32).copy()
                        speech_dur = len(sig) / SR
        else:
            sig = np.zeros(0, dtype=np.float32)
            trim_off = 0.0
            speech_dur = 0.0

        scene_dur = max(min_dur, lead_s + speech_dur + pause_s)
        total_samples = int(round(scene_dur * SR))
        buf = np.zeros(total_samples, dtype=np.float32)
        lead_n = int(round(lead_s * SR))
        end_n = min(total_samples, lead_n + len(sig))
        if end_n > lead_n:
            buf[lead_n:end_n] = sig[: end_n - lead_n]

        sc_words = []
        for w in words:
            ws = max(0.0, (w["start"] - trim_off) / tempo_scale) + lead_s + t_cur
            we = max(ws + 0.08, (w["end"] - trim_off) / tempo_scale + lead_s + t_cur)
            wobj = {"text": w["text"], "start": round(ws, 3), "end": round(we, 3)}
            sc_words.append(wobj)
            all_words.append(wobj)

        timing_source = "provider_boundaries" if sc_words else "proportional"
        if not sc_words and (sc.get("narr") or "").strip():
            rw = sc["narr"].strip().split()
            step = max(0.15, speech_dur / max(1, len(rw)))
            for j, tok in enumerate(rw):
                ws = round(t_cur + lead_s + j * step, 3)
                we = round(ws + step * 0.9, 3)
                wobj = {"text": tok, "start": ws, "end": we}
                sc_words.append(wobj)
                all_words.append(wobj)

        chunks.append(buf)
        timings.append({
            "index": idx,
            "start": round(t_cur, 3),
            "end": round(t_cur + scene_dur, 3),
            "dur": round(scene_dur, 3),
            "words": sc_words,
            "timing_source": timing_source,
        })
        t_cur += scene_dur

    full_audio = np.concatenate(chunks) if chunks else np.zeros(SR, dtype=np.float32)
    if any((sc.get("narr") or "").strip() for sc in scenes) and (
        len(full_audio) == 0 or float(np.sqrt(np.mean(full_audio.astype(np.float64) ** 2))) < 1e-4
    ):
        raise NarrationError(
            "فشل توليد التعليق الصوتي: ملف الصوت الناتج صامت. / Narration failed: edge-tts output is silent."
        )
    _write_wav_mono(wav_file, full_audio, sr=SR)

    req_v = str(cfg.get("_requested_voice") or "")
    data = {
        "voice_path": str(wav_file),
        "voice": voice,
        "voice_style": cfg.get("voice_style") or "",
        "scenes": timings,
        "captions": [ph for s in timings for ph in chunk_captions(s["words"])],
        "total_dur": round(len(full_audio) / SR, 3),
        "mode": "edge_tts",
        "voice_engine": "edge_fallback" if req_v in ("clone", "pro") else "edge_tts",
    }
    meta_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data
