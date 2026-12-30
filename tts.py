"""Readers Mix engine v3 — Arabic neural TTS via edge-tts with WordBoundary timestamps.
Generates per-scene narration, concatenates into one WAV, and outputs exact word-level
timestamps + chunked karaoke caption phrases. Falls back cleanly offline."""
import asyncio
import hashlib
import json
import subprocess
import threading
import wave
from pathlib import Path
import numpy as np

SR = 44100
DEFAULT_EDGE_VOICE = "ar-SA-HamedNeural"
DEFAULT_EDGE_RATE = "+11%"
DEFAULT_EDGE_PITCH = "+2Hz"
CTA_MAX_DUR_S = 3.1
CLONE_TIMEOUT_S = 1800  # 30 minutes for patient demo retries, then edge-tts fallback

RECOMMENDED_VOICES = {
    "ar-SA-HamedNeural": "سعودي — رجالي عميق وواثق (ممتاز للمحتوى المعرفي والتحفيزي)",
    "ar-SA-ZariyahNeural": "سعودي — نسائي واضح وهادئ",
    "ar-EG-ShakirNeural": "مصري — رجالي حيوي وواضح",
    "ar-EG-SalmaNeural": "مصري — نسائي دافئ وسلس",
    "ar-DZ-IsmaelNeural": "جزائري — رجالي",
    "ar-DZ-AminaNeural": "جزائري — نسائي",
    "ar-AE-HamdanNeural": "إماراتي — رجالي فصيح",
    "ar-JO-TaimNeural": "أردني — رجالي متزن",
    "clone": "صوتي (مستنسخ) — صوت صاحب القناة عبر VoxCPM",
}


def _parse_tts_cfg(cfg):
    raw = cfg.get("voice_tts")
    if not raw:
        return None
    if raw is True:
        return {"voice": DEFAULT_EDGE_VOICE, "rate": DEFAULT_EDGE_RATE, "pitch": DEFAULT_EDGE_PITCH}
    if isinstance(raw, str):
        voice = raw.strip()
        if voice.lower() == "clone":
            return {"voice": "clone", "rate": DEFAULT_EDGE_RATE, "pitch": DEFAULT_EDGE_PITCH}
        return {"voice": voice, "rate": DEFAULT_EDGE_RATE, "pitch": DEFAULT_EDGE_PITCH}
    if isinstance(raw, dict):
        voice = str(raw.get("voice", DEFAULT_EDGE_VOICE)).strip()
        if voice.lower() == "clone":
            voice = "clone"
        return {
            "voice": voice or DEFAULT_EDGE_VOICE,
            "rate": str(raw.get("rate", DEFAULT_EDGE_RATE)),
            "pitch": str(raw.get("pitch", DEFAULT_EDGE_PITCH)),
        }
    return None


def _clone_fallback_warning(reason):
    print(
        "تحذير: تعذّر استخدام الصوت المستنسخ (%s)؛ سيتم الرجوع لصوت edge-tts الافتراضي %s حتى لا يفشل الفيديو. / "
        "WARNING: cloned voice failed (%s); falling back to default edge-tts voice %s so the video can finish."
        % (reason, DEFAULT_EDGE_VOICE, reason, DEFAULT_EDGE_VOICE)
    )


def _run_clone_with_timeout(cfg, cache_root, timeout_s=CLONE_TIMEOUT_S):
    """Run clone_tts in a daemon thread so a hung demo cannot stall the whole job."""
    import clone_tts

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
    comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch, boundary="WordBoundary")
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
        # Break on strong punctuation or length limits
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


def _offline_fallback(scenes):
    """Generate clean proportional word timings when offline or TTS unavailable."""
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
    """Synthesize per-scene Arabic TTS audio and return timing + caption data.
    Returns None if voice_tts is not enabled in cfg."""
    import clone_tts
    requested_clone = clone_tts.is_clone_cfg(cfg)
    if requested_clone:
        try:
            cloned = _run_clone_with_timeout(cfg, cache_root)
            if cloned:
                cloned.setdefault("voice_engine", "demo_clone")
                return cloned
            _clone_fallback_warning("empty clone result")
        except Exception as e:
            _clone_fallback_warning(e)
        cfg = dict(cfg)
        cfg["voice_tts"] = {"voice": DEFAULT_EDGE_VOICE, "rate": DEFAULT_EDGE_RATE, "pitch": DEFAULT_EDGE_PITCH}
        cfg["_requested_voice"] = "clone"

    tcfg = _parse_tts_cfg(cfg)
    if not tcfg:
        return None
    scenes = cfg.get("scenes") or []
    if not scenes:
        return None

    key_payload = {
        "v": 4,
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

    if meta_file.exists() and wav_file.exists():
        data = json.loads(meta_file.read_text(encoding="utf-8"))
        data["voice_path"] = str(wav_file)
        return data

    cdir.mkdir(parents=True, exist_ok=True)
    voice = tcfg["voice"]
    rate = tcfg["rate"]
    pitch = tcfg["pitch"]

    try:
        async def _run_all():
            results = []
            for idx, sc in enumerate(scenes):
                narr = (sc.get("narr") or "").strip()
                if not narr:
                    results.append((None, []))
                    continue
                mp3 = cdir / f"s{idx:02d}.mp3"
                words = await _synth_one(narr, voice, rate, pitch, mp3)
                results.append((mp3, words))
            return results

        raw_results = asyncio.run(_run_all())
    except Exception as e:
        print(f"WARN: edge-tts failed ({e}); falling back to offline timing without TTS voice.")
        return _offline_fallback(scenes)

    chunks = []
    timings = []
    all_words = []
    t_cur = 0.0

    for idx, (sc, (mp3, words)) in enumerate(zip(scenes, raw_results)):
        is_cta = sc.get("type") == "cta"
        is_hook = idx == 0 or sc.get("type") == "hook"
        lead_s = 0.05 if is_hook else 0.08
        pause_s = float(sc.get("pause", 0.28 if is_cta else (0.14 if is_hook else 0.18)))
        min_dur = float(sc.get("min_dur", 2.3 if is_cta else 1.5))

        tempo_scale = 1.0
        if mp3 and mp3.exists():
            sig = _decode_mp3_to_float(mp3, sr=SR)
            sig, trim_off = _trim_silence(sig, sr=SR)
            speech_dur = len(sig) / SR
            # Keep CTA outro punchy (~2.5-3.1 s): lightly speed up if CTA narration runs slightly long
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
            speech_dur = float(sc.get("dur", 2.2))

        scene_dur = max(min_dur, lead_s + speech_dur + pause_s)
        if is_cta and scene_dur > CTA_MAX_DUR_S + 0.25:
            scene_dur = min(scene_dur, CTA_MAX_DUR_S + 0.25)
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

        # Fallback word timings if WordBoundary returned empty for a scene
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
        })
        t_cur += scene_dur

    full_audio = np.concatenate(chunks) if chunks else np.zeros(SR, dtype=np.float32)
    _write_wav_mono(wav_file, full_audio, sr=SR)

    data = {
        "voice_path": str(wav_file),
        "voice": voice,
        "scenes": timings,
        "captions": [ph for s in timings for ph in chunk_captions(s["words"])],
        "total_dur": round(len(full_audio) / SR, 3),
        "mode": "edge_tts",
        "voice_engine": "edge_fallback" if str(cfg.get("_requested_voice") or "") == "clone" else "edge_tts",
    }
    meta_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data
