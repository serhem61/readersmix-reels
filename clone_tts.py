"""Readers Mix engine — cloned-voice narration (owner's own voice) via the public
OpenBMB VoxCPM2 demo on Hugging Face Spaces (openbmb-voxcpm-demo.hf.space).

Drop-in sibling of tts.synthesize_scenes(): same return shape (voice_path, scenes,
captions, total_dur, mode), so the rest of the engine needs no changes.

Reference sample comes ONLY from environment / GitHub Secrets, never from the repo:
  VOICE_REF_B64   base64 of the owner's 5-10 s clean sample (opus/mp3/wav/m4a)
  VOICE_REF_TEXT  exact words spoken in that sample
Privacy: the sample and the narration text are uploaded to the public OpenBMB demo.

Voice style ("voice_style" in the config, or "style" inside a voice_tts dict):
  excited  (default) energetic reels delivery. Uses VoxCPM2 "Controllable Cloning":
           the reference clip gives the timbre and a Control Instruction steers
           emotion / pace ("excited, energetic, fast-paced..."). The demo disables
           Control Instruction in Ultimate Cloning mode, so excited switches it off.
           Adds lively punctuation to the spoken text (meaning unchanged) and a
           light ffmpeg polish (slightly faster, tiny pitch lift, presence EQ,
           gentle compression).
  neutral  the original behaviour: Ultimate Cloning (reference + transcript), no
           instruction, no post-processing.
  calm     Controllable Cloning with a calm, warm, slower instruction.
  "voice_control" overrides the Control Instruction text; "voice_cfg" the CFG value.
"""
import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

import tts as _tts
import voxcpm_say as _vox

SR = _tts.SR

# Control Instructions are documented as Chinese/English descriptions.
STYLES = {
    "excited": {
        "ultimate": False,
        "control": ("Excited, energetic and enthusiastic male narrator, upbeat and lively, "
                    "fast-paced, bright and motivating tone, like a passionate social media reels host"),
        "cfg": 2.0,
        "shape": True,
        # tempo +8 %, pitch +0.6 semitone (2^(0.6/12) = 1.0353), presence boost, gentle compression
        "fx": ("rubberband=tempo=1.08:pitch=1.0353:transients=crisp,"
               "equalizer=f=3200:t=q:w=1.2:g=3,"
               "acompressor=threshold=-20dB:ratio=2.5:attack=5:release=90:makeup=2,"
               "alimiter=limit=0.89:level=disabled"),
        "lead": 0.8, "pause": 0.75,
    },
    "calm": {
        "ultimate": False,
        "control": "Calm, warm and gentle male voice, relaxed and slow-paced, soft reassuring tone",
        "cfg": 2.0,
        "shape": False,
        "fx": None,
        "lead": 1.0, "pause": 1.0,
    },
    "neutral": {
        "ultimate": True,
        "control": "",
        "cfg": 2.0,
        "shape": False,
        "fx": None,
        "lead": 1.0, "pause": 1.0,
    },
}
DEFAULT_STYLE = "excited"
_ALIASES = {"enthusiastic": "excited", "energetic": "excited", "upbeat": "excited",
            "متحمس": "excited", "default": "excited", "": "excited",
            "normal": "neutral", "original": "neutral", "هادئ": "calm"}


def is_clone_cfg(cfg):
    raw = cfg.get("voice_tts")
    if raw == "clone":
        return True
    return isinstance(raw, dict) and str(raw.get("voice", "")).lower() == "clone"


def resolve_style(cfg):
    """Return (style_name, style_dict) for this config."""
    raw = cfg.get("voice_style")
    vt = cfg.get("voice_tts")
    if raw is None and isinstance(vt, dict):
        raw = vt.get("style")
    name = DEFAULT_STYLE if raw is None else str(raw).strip().lower()
    name = _ALIASES.get(name, name)
    if name not in STYLES:
        print(f"WARN: unknown voice_style {raw!r}; using {DEFAULT_STYLE!r}. "
              f"Known: {', '.join(STYLES)}")
        name = DEFAULT_STYLE
    st = dict(STYLES[name])
    if cfg.get("voice_control") is not None:
        st["control"] = str(cfg.get("voice_control"))
        if st["control"].strip():
            st["ultimate"] = False
    if cfg.get("voice_cfg") is not None:
        try:
            st["cfg"] = min(3.0, max(1.0, float(cfg.get("voice_cfg"))))
        except (TypeError, ValueError):
            pass
    st["name"] = name
    return name, st


_SENT_SPLIT = re.compile(r"(?<=[؟!?.])\s+")


def shape_excited_text(text):
    """Make the spoken text livelier without changing its meaning.

    - statement sentences end with '!' instead of '.' or nothing
    - questions keep '؟'
    - inside a long sentence, a comma '،' becomes '!' (a short emphatic break)
    Only punctuation changes; words and captions stay the same.
    """
    text = (text or "").strip()
    if not text:
        return text
    out = []
    for sent in _SENT_SPLIT.split(text):
        s = sent.strip()
        if not s:
            continue
        if s.count("،") >= 1 and len(s.split()) >= 7:
            s = s.replace("،", "!", 1)
        if s[-1] in "؟?":
            pass
        elif s[-1] in ".。":
            s = s[:-1].rstrip() + "!"
        elif s[-1] not in "!":
            s = s + "!"
        out.append(s)
    return " ".join(out)


def _ref_from_env(workdir):
    b64 = (os.environ.get("VOICE_REF_B64") or "").strip()
    text = (os.environ.get("VOICE_REF_TEXT") or "").strip()
    if not b64 or not text:
        raise RuntimeError("VOICE_REF_B64 / VOICE_REF_TEXT secrets are missing")
    raw = base64.b64decode(b64)
    src = Path(workdir) / "ref_src.bin"
    dst = Path(workdir) / "ref.wav"
    src.write_bytes(raw)
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ac", "1",
                        "-ar", "44100", "-sample_fmt", "s16", "-t", "10", str(dst)],
                       capture_output=True)
    src.unlink(missing_ok=True)
    if r.returncode != 0:
        raise RuntimeError("could not decode VOICE_REF_B64: " + r.stderr.decode("utf-8", "replace"))
    return dst, text, hashlib.sha256(raw).hexdigest()[:12]


def _wav_bytes_to_float(data):
    fd, tmp = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        Path(tmp).write_bytes(data)
        return _tts._decode_mp3_to_float(tmp, sr=SR)  # ffmpeg decodes any format
    finally:
        os.unlink(tmp)


def _float_to_wav_bytes(x):
    fd, tmp = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        _tts._write_wav_mono(tmp, x, sr=SR)
        return Path(tmp).read_bytes()
    finally:
        os.unlink(tmp)


_RUBBERBAND_RE = re.compile(
    r"rubberband=tempo=(?P<tempo>[0-9.]+):pitch=(?P<pitch>[0-9.]+)(?::[^\s,]*)?"
)


def _run_ffmpeg_fx(sig, fx):
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "wav", "-i", "pipe:0", "-af", fx,
                        "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"],
                       input=_float_to_wav_bytes(sig), capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return None, r.stderr.decode("utf-8", "replace")
    return np.frombuffer(r.stdout, np.float32).copy(), ""


def _rubberband_fallback_chains(fx):
    """If rubberband is missing, keep tempo and optionally lift pitch another way."""
    m = _RUBBERBAND_RE.search(fx or "")
    if not m:
        return []
    tempo = float(m.group("tempo"))
    pitch = float(m.group("pitch"))
    rest = fx[m.end():]
    suffix = rest if rest.startswith(",") or not rest else ("," + rest)
    chains = []
    if pitch and abs(pitch - 1.0) > 1e-6:
        # asetrate raises pitch and speed; atempo restores the intended overall tempo.
        atempo = tempo / pitch
        chains.append(
            f"asetrate={SR * pitch:.4f},aresample={SR},atempo={atempo:.6f}{suffix}"
        )
    chains.append(f"atempo={tempo:.6f}{suffix}")
    return chains


def apply_style_fx(sig, fx):
    """Run an ffmpeg filter chain on a mono float signal; returns float signal at SR."""
    if not fx or len(sig) == 0:
        return sig
    out, err = _run_ffmpeg_fx(sig, fx)
    if out is not None:
        return out
    if "rubberband" in (fx or ""):
        print("WARN: rubberband filter unavailable or failed; "
              "falling back to atempo + asetrate/aresample.")
        for alt in _rubberband_fallback_chains(fx):
            out, err_alt = _run_ffmpeg_fx(sig, alt)
            if out is not None:
                return out
            err = err_alt or err
    print("WARN: voice style post-processing failed, keeping raw clone audio: "
          + (err or "")[:300])
    return sig


def _speak(op, ref_remote, ref_text, text, style=None):
    """Generate one scene's narration; long text is split on Arabic/Latin punctuation."""
    style = style or STYLES["neutral"]
    wavs = []
    for chunk in _vox.split_text(text):
        if style.get("ultimate", True):
            data = _vox.generate(op, chunk, "", ref_remote, True, ref_text, style.get("cfg", 2.0))
        else:
            # Controllable Cloning: reference timbre + Control Instruction (no transcript)
            data = _vox.generate(op, chunk, style.get("control", ""), ref_remote, False, "",
                                 style.get("cfg", 2.0))
        w = _vox.to_wav(data)
        if w is None:
            raise RuntimeError("could not convert demo audio to wav (is ffmpeg installed?)")
        wavs.append(w)
    return _wav_bytes_to_float(_vox.join_wavs(wavs, gap_s=0.18))


def _proportional_words(narr, t0, speech_dur):
    """VoxCPM gives no word timestamps: spread words by character weight."""
    toks = [t for t in narr.split() if t]
    if not toks:
        return []
    weights = [max(2, len(t)) + 1 for t in toks]
    total = float(sum(weights))
    out, t = [], t0
    for tok, w in zip(toks, weights):
        d = speech_dur * w / total
        out.append({"text": tok, "start": round(t, 3), "end": round(t + max(0.1, d * 0.92), 3)})
        t += d
    return out


def _demo_generate_fn(ref_wav, ref_text, style):
    print("clone backend: public VoxCPM demo", flush=True)
    op = _vox.opener()
    ref_remote = _vox.upload_ref(op, str(ref_wav))
    return (lambda narr: _speak(op, ref_remote, ref_text, narr, style)), "demo_clone"


def _pick_generate_fn(ref_wav, ref_text, style):
    """Prefer local VoxCPM when installed; otherwise use the public demo."""
    try:
        import voxcpm_local
        if voxcpm_local.local_available():
            print("clone backend: local VoxCPM", flush=True)
            return voxcpm_local.make_generate_fn(ref_wav, ref_text, style), "local_clone"
    except Exception as e:
        print(f"WARN: local VoxCPM unavailable ({e}); trying public demo.", flush=True)

    return _demo_generate_fn(ref_wav, ref_text, style)


def synthesize_scenes_clone(cfg, cache_root, generate_fn=None):
    scenes = cfg.get("scenes") or []
    if not scenes:
        return None
    style_name, style = resolve_style(cfg)
    work = Path(tempfile.mkdtemp(prefix="vox_"))
    ref_wav, ref_text, ref_hash = _ref_from_env(work)

    key = {"v": 1, "mode": "clone", "ref": ref_hash, "ref_text": ref_text,
           "scenes": [{"narr": (s.get("narr") or "").strip(), "type": s.get("type", ""),
                       "pause": s.get("pause"), "min_dur": s.get("min_dur")} for s in scenes]}
    if style_name != "neutral" or style["control"] or style["cfg"] != 2.0:
        # neutral keeps the old key, so previously cached neutral audio is still reused
        key["style"] = {"name": style_name, "ultimate": style["ultimate"], "control": style["control"],
                        "cfg": style["cfg"], "fx": style["fx"], "shape": style["shape"]}
    h = hashlib.sha256(json.dumps(key, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    cdir = Path(cache_root) / "tts" / ("clone-" + h)
    meta_file, wav_file = cdir / "tts_meta.json", cdir / "voice_tts.wav"
    if meta_file.exists() and wav_file.exists():
        ref_wav.unlink(missing_ok=True)
        data = json.loads(meta_file.read_text(encoding="utf-8"))
        data["voice_path"] = str(wav_file)
        data.setdefault("voice_engine", "demo_clone")
        return data
    cdir.mkdir(parents=True, exist_ok=True)
    print(f"clone voice style: {style_name} "
          f"({'ultimate cloning' if style['ultimate'] else 'controllable cloning'})", flush=True)

    voice_engine = "demo_clone"
    if generate_fn is None:
        generate_fn, voice_engine = _pick_generate_fn(ref_wav, ref_text, style)
    try:
        chunks, timings, t_cur = [], [], 0.0
        for idx, sc in enumerate(scenes):
            narr = (sc.get("narr") or "").strip()
            is_cta = sc.get("type") == "cta"
            is_hook = idx == 0 or sc.get("type") == "hook"
            lead_s = (0.06 if is_hook else 0.10) * style.get("lead", 1.0)
            pause_s = float(sc.get("pause", 0.55 if is_cta else 0.22)) * style.get("pause", 1.0)
            min_dur = float(sc.get("min_dur", 2.6 if is_cta else 1.6))
            if narr:
                spoken = shape_excited_text(narr) if style.get("shape") else narr
                try:
                    raw_sig = generate_fn(spoken)
                except Exception as gen_err:
                    if voice_engine != "local_clone":
                        raise
                    print(f"WARN: local VoxCPM failed ({gen_err}); falling back to public demo.", flush=True)
                    generate_fn, voice_engine = _demo_generate_fn(ref_wav, ref_text, style)
                    raw_sig = generate_fn(spoken)
                sig, _ = _tts._trim_silence(raw_sig, sr=SR)
                sig = apply_style_fx(sig, style.get("fx"))
                sig, _ = _tts._trim_silence(sig, sr=SR)
            else:
                sig = np.zeros(0, dtype=np.float32)
            speech_dur = len(sig) / SR
            scene_dur = max(min_dur, lead_s + speech_dur + pause_s)
            buf = np.zeros(int(round(scene_dur * SR)), dtype=np.float32)
            a = int(round(lead_s * SR))
            b = min(len(buf), a + len(sig))
            if b > a:
                buf[a:b] = sig[: b - a]
            words = _proportional_words(narr, t_cur + lead_s, speech_dur)
            chunks.append(buf)
            timings.append({"index": idx, "start": round(t_cur, 3), "end": round(t_cur + scene_dur, 3),
                            "dur": round(scene_dur, 3), "words": words, "timing_source": "proportional"})
            t_cur += scene_dur
    finally:
        ref_wav.unlink(missing_ok=True)

    full = np.concatenate(chunks) if chunks else np.zeros(SR, dtype=np.float32)
    _tts._write_wav_mono(wav_file, full, sr=SR)
    data = {"voice_path": str(wav_file), "voice": "clone", "scenes": timings,
            "captions": [ph for s in timings for ph in _tts.chunk_captions(s["words"])],
            "total_dur": round(len(full) / SR, 3), "mode": "voxcpm_clone",
            "voice_style": style_name, "voice_engine": voice_engine}
    meta_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data
