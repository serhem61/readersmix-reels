"""Readers Mix engine — cloned-voice narration (owner's own voice) via the public
OpenBMB VoxCPM2 demo on Hugging Face Spaces (openbmb-voxcpm-demo.hf.space).

Drop-in sibling of tts.synthesize_scenes(): same return shape (voice_path, scenes,
captions, total_dur, mode), so the rest of the engine needs no changes.

Reference sample comes ONLY from environment / GitHub Secrets, never from the repo:
  VOICE_REF_B64   base64 of the owner's 5-10 s clean sample (opus/mp3/wav/m4a)
  VOICE_REF_TEXT  exact words spoken in that sample
Privacy: the sample and the narration text are uploaded to the public OpenBMB demo.
"""
import base64
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

import tts as _tts
import voxcpm_say as _vox

SR = _tts.SR


def is_clone_cfg(cfg):
    raw = cfg.get("voice_tts")
    if raw == "clone":
        return True
    return isinstance(raw, dict) and str(raw.get("voice", "")).lower() == "clone"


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


def _speak(op, ref_remote, ref_text, text):
    """Generate one scene's narration; long text is split on Arabic/Latin punctuation."""
    wavs = []
    for chunk in _vox.split_text(text):
        data = _vox.generate(op, chunk, "", ref_remote, True, ref_text)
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


def synthesize_scenes_clone(cfg, cache_root, generate_fn=None):
    scenes = cfg.get("scenes") or []
    if not scenes:
        return None
    work = Path(tempfile.mkdtemp(prefix="vox_"))
    ref_wav, ref_text, ref_hash = _ref_from_env(work)

    key = {"v": 1, "mode": "clone", "ref": ref_hash, "ref_text": ref_text,
           "scenes": [{"narr": (s.get("narr") or "").strip(), "type": s.get("type", ""),
                       "pause": s.get("pause"), "min_dur": s.get("min_dur")} for s in scenes]}
    h = hashlib.sha256(json.dumps(key, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    cdir = Path(cache_root) / "tts" / ("clone-" + h)
    meta_file, wav_file = cdir / "tts_meta.json", cdir / "voice_tts.wav"
    if meta_file.exists() and wav_file.exists():
        ref_wav.unlink(missing_ok=True)
        data = json.loads(meta_file.read_text(encoding="utf-8"))
        data["voice_path"] = str(wav_file)
        return data
    cdir.mkdir(parents=True, exist_ok=True)

    if generate_fn is None:
        op = _vox.opener()
        ref_remote = _vox.upload_ref(op, str(ref_wav))
        generate_fn = lambda narr: _speak(op, ref_remote, ref_text, narr)
    try:
        chunks, timings, t_cur = [], [], 0.0
        for idx, sc in enumerate(scenes):
            narr = (sc.get("narr") or "").strip()
            is_cta = sc.get("type") == "cta"
            is_hook = idx == 0 or sc.get("type") == "hook"
            lead_s = 0.06 if is_hook else 0.10
            pause_s = float(sc.get("pause", 0.55 if is_cta else 0.22))
            min_dur = float(sc.get("min_dur", 2.6 if is_cta else 1.6))
            if narr:
                sig, _ = _tts._trim_silence(generate_fn(narr), sr=SR)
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
                            "dur": round(scene_dur, 3), "words": words})
            t_cur += scene_dur
    finally:
        ref_wav.unlink(missing_ok=True)

    full = np.concatenate(chunks) if chunks else np.zeros(SR, dtype=np.float32)
    _tts._write_wav_mono(wav_file, full, sr=SR)
    data = {"voice_path": str(wav_file), "voice": "clone", "scenes": timings,
            "captions": [ph for s in timings for ph in _tts.chunk_captions(s["words"])],
            "total_dur": round(len(full) / SR, 3), "mode": "voxcpm_clone"}
    meta_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data
