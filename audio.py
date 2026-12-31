"""Readers Mix engine v2 — audio: bright SFX, FluidSynth cinematic music option,
user-supplied music track support, and sidechain ducking."""
import os
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path
import numpy as np
from scipy import signal

SR = 44100
SF2_CANDIDATES = [
    "/usr/share/sounds/sf2/FluidR3_GM.sf2",
    "/usr/share/soundfonts/FluidR3_GM.sf2",
    "/usr/share/sounds/sf2/default-GM.sf2",
]

PACKS = {
    "money": dict(
        metal=[(1, 1), (2.4, .6), (3.9, .4), (5.7, .25)],
        base=1400, tau=.09, thud=(160, 70), final="kaching",
        sting=[1046.5, 1318.5, 1568, 2093], bpm=100, mode="major",
        gm_keys=4, gm_pad=48, gm_bass=33, gm_lead=11,
    ),
    "discipline": dict(
        metal=[(1, 1), (1.6, .5), (2.3, .3)],
        base=520, tau=.07, thud=(110, 48), final="gong",
        sting=[261.6, 329.6, 392, 523.3], bpm=94, mode="minor",
        gm_keys=0, gm_pad=49, gm_bass=38, gm_lead=46,
    ),
    "mind": dict(
        metal=[(1, 1), (2.0, .5), (3.0, .25), (4.2, .12)],
        base=880, tau=.35, thud=(190, 90), final="chime",
        sting=[659.3, 783.99, 987.8, 1318.5], bpm=86, mode="minor",
        gm_keys=4, gm_pad=89, gm_bass=32, gm_lead=10,
    ),
}

PROG = {
    "minor": [
        ([220.0, 261.63, 329.63], 110.0),
        ([174.61, 220.0, 261.63], 87.31),
        ([196.0, 261.63, 329.63], 130.81),
        ([196.0, 246.94, 293.66], 98.0),
    ],
    "major": [
        ([261.63, 329.63, 392.0], 130.81),
        ([220.0, 261.63, 329.63], 110.0),
        ([174.61, 220.0, 261.63], 87.31),
        ([196.0, 246.94, 293.66], 98.0),
    ],
}

MIDI_PROG = {
    # (chord_notes, bass_note, arp_notes)
    "minor": [
        ([57, 60, 64, 67], 45, [69, 72, 76, 72]),  # Am7
        ([53, 57, 60, 64], 41, [65, 69, 72, 69]),  # Fmaj7
        ([48, 55, 60, 64], 48, [67, 72, 76, 72]),  # C
        ([50, 55, 59, 62], 43, [67, 71, 74, 71]),  # G
    ],
    "major": [
        ([48, 55, 60, 64], 48, [72, 76, 79, 76]),  # C
        ([57, 60, 64, 67], 45, [69, 72, 76, 72]),  # Am7
        ([53, 57, 60, 65], 41, [69, 72, 77, 72]),  # F
        ([55, 59, 62, 67], 43, [71, 74, 79, 74]),  # G
    ],
}


def _find_soundfont():
    for cand in SF2_CANDIDATES:
        if os.path.exists(cand):
            return cand
    return None


class _MidiTrack:
    """Minimal single-track MIDI writer (120 BPM = 2000 ticks/sec)."""
    TPQ = 1000

    def __init__(self, channel=0, program=0, pan=64, vol=105):
        self.ch = channel
        self.ev = []
        if channel != 9:
            self.add(0.0, bytes([0xC0 | channel, program]))
        self.cc(0.0, 7, vol)
        self.cc(0.0, 10, pan)
        self.cc(0.0, 91, 32)  # light GM reverb

    def add(self, t, data):
        self.ev.append((max(0, int(round(t * 2000))), len(self.ev), data))

    def cc(self, t, c, v):
        self.add(t, bytes([0xB0 | self.ch, c, int(np.clip(round(v), 0, 127))]))

    def note(self, pitch, t, d, vel=84):
        self.add(t, bytes([0x90 | self.ch, int(pitch), int(np.clip(vel, 1, 127))]))
        self.add(t + max(0.02, d), bytes([0x80 | self.ch, int(pitch), 0]))

    def write_bytes(self, dur):
        evs = sorted(self.ev, key=lambda e: (e[0], 0 if (e[2][0] & 0xF0) == 0x80 else 1, e[1]))
        buf = bytearray(b"\x00\xff\x51\x03\x07\xa1\x20")  # 120 BPM
        def vlq(n):
            out = [n & 0x7F]
            n >>= 7
            while n:
                out.append(0x80 | (n & 0x7F))
                n >>= 7
            return bytes(reversed(out))
        prev = 0
        for tk, _, d in evs:
            buf += vlq(tk - prev) + d
            prev = tk
        end_tk = max(prev, int(dur * 2000) + 3000)
        buf += vlq(end_tk - prev) + b"\xff\x2f\x00"
        return buf


LAST_MIX_STATS = {}


def _rms_db(x, mask=None):
    """Return RMS level in dBFS for mono or stereo float array."""
    arr = np.asarray(x, dtype=np.float64)
    if arr.ndim == 2:
        arr = arr.mean(axis=1)
    if mask is not None:
        arr = arr[mask]
    if len(arr) == 0:
        return -90.0
    rms = float(np.sqrt(np.mean(arr * arr)))
    return round(20.0 * np.log10(max(rms, 1e-6)), 2)


def _write_wav_stereo_f32(path, stereo, sr=SR):
    arr = np.clip(np.asarray(stereo, dtype=np.float64), -1.0, 1.0)
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=1)
    pcm = (arr * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def _read_wav_stereo_f32(path, expected_n=None):
    with wave.open(str(path), "rb") as w:
        ch = w.getnchannels()
        raw = w.readframes(w.getnframes())
    data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    if ch == 1:
        stereo = np.stack([data, data], axis=1)
    else:
        stereo = data.reshape(-1, ch)[:, :2]
    if expected_n is not None:
        if len(stereo) < expected_n:
            pad = np.zeros((expected_n - len(stereo), 2), dtype=np.float64)
            stereo = np.vstack([stereo, pad])
        else:
            stereo = stereo[:expected_n]
    return stereo


def _biquad_peaking(stereo, freq_hz, gain_db, q=1.0, sr=SR):
    """Apply a gentle biquad peaking EQ filter to stereo audio."""
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * freq_hz / sr
    alpha = np.sin(w0) / (2.0 * q)
    cosw = np.cos(w0)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * cosw
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * cosw
    a2 = 1.0 - alpha / A
    b = np.array([b0 / a0, b1 / a0, b2 / a0], dtype=np.float64)
    a = np.array([1.0, a1 / a0, a2 / a0], dtype=np.float64)
    return signal.lfilter(b, a, stereo, axis=0)


def _warm_vocal_pocket_eq(stereo, sr=SR, lpf_hz=2400.0, fade_in_s=0.65, fade_out_s=1.25):
    """Shape any music bed to be warm, lush, free of harsh highs, with a vocal pocket around 2.2 kHz."""
    arr = np.asarray(stereo, dtype=np.float64)
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=1)
    n = len(arr)
    if n == 0:
        return arr
    # High-pass rumble at 45 Hz + warm low-pass removing harsh highs
    hpf = signal.butter(2, 45.0, "high", fs=sr, output="sos")
    lpf = signal.butter(3, min(lpf_hz, sr * 0.42), "low", fs=sr, output="sos")
    arr = signal.sosfilt(hpf, arr, axis=0)
    arr = signal.sosfilt(lpf, arr, axis=0)
    # Carve a gentle -4.5 dB vocal presence pocket at 2.2 kHz so narration sits effortlessly in front
    arr = _biquad_peaking(arr, 2200.0, -4.5, q=0.9, sr=sr)
    # Gentle warm low-mid body (+1.5 dB at 220 Hz)
    arr = _biquad_peaking(arr, 220.0, 1.5, q=0.8, sr=sr)
    # Normalize to a controlled base RMS (~0.10) before final voice-relative scaling
    rms = float(np.sqrt(np.mean(arr * arr))) + 1e-9
    arr = arr * (0.10 / rms)
    # Smooth fade-in and fade-out
    fi = min(n, int(fade_in_s * sr))
    fo = min(n, int(fade_out_s * sr))
    if fi > 1:
        arr[:fi] *= np.linspace(0.0, 1.0, fi)[:, None] ** 1.5
    if fo > 1:
        arr[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None] ** 1.5
    return arr


def _generate_warm_pad_bed(mood, pack_cfg, dur, bpm, n_samples):
    """Synthesize a warm, cinematic, velvety stereo ambient/lo-fi/pad bed with zero harsh highs."""
    t = np.arange(n_samples, dtype=np.float64) / SR
    mode_key = pack_cfg.get("mode", "minor")
    if mood in ("cinematic", "ambient", "pad", "tension"):
        mode_key = "minor"
    elif mood == "upbeat":
        mode_key = "major"
    prog = PROG[mode_key]
    eff_bpm = {
        "ambient": 72,
        "pad": 74,
        "lofi": 78,
        "cinematic": 80,
        "tension": 84,
        "upbeat": 94,
    }.get(mood, bpm or 80)
    beat = 60.0 / eff_bpm
    bar = beat * 4.0

    left = np.zeros(n_samples, dtype=np.float64)
    right = np.zeros(n_samples, dtype=np.float64)

    def put_st(sig_l, sig_r, t0, g):
        i = int(t0 * SR)
        k = min(len(sig_l), n_samples - i)
        if k > 0 and i >= 0:
            left[i:i + k] += sig_l[:k] * g
            right[i:i + k] += sig_r[:k] * g

    n_bars = int(dur / bar) + 2
    for bi in range(n_bars):
        chord, root = prog[bi % len(prog)]
        t0 = bi * bar
        seg_d = bar + 1.4
        nn = int(seg_d * SR)
        tt = np.arange(nn, dtype=np.float64) / SR
        # Ultra-smooth overlapping pad envelope
        env = (1.0 - np.exp(-tt / 0.85)) * np.exp(-np.maximum(tt - bar, 0.0) / 0.55)
        # Subtle slow stereo chorus detune for lush cinematic width
        pad_l = np.zeros(nn, dtype=np.float64)
        pad_r = np.zeros(nn, dtype=np.float64)
        for idx_f, f in enumerate(chord):
            # Octave down warmth + fundamental + soft 2nd harmonic
            f_warm = f * (0.5 if idx_f == 0 else 1.0)
            det = 1.0 + 0.0022 * (1 if idx_f % 2 == 0 else -1)
            pad_l += (
                0.70 * np.sin(2.0 * np.pi * f_warm * tt)
                + 0.22 * np.sin(2.0 * np.pi * f_warm * 2.0 * tt)
                + 0.35 * np.sin(2.0 * np.pi * f_warm * det * tt)
            )
            pad_r += (
                0.70 * np.sin(2.0 * np.pi * f_warm * det * tt)
                + 0.22 * np.sin(2.0 * np.pi * f_warm * 2.0 * tt)
                + 0.35 * np.sin(2.0 * np.pi * f_warm * tt)
            )
        # Slow breathing LFO
        lfo = 0.86 + 0.14 * np.sin(2.0 * np.pi * 0.18 * tt + bi * 0.9)
        put_st(pad_l * env * lfo, pad_r * env * lfo, t0, 0.11)

        # Warm deep sub-bass foundation (sine only, no buzz)
        sub_env = (1.0 - np.exp(-tt / 0.25)) * np.exp(-np.maximum(tt - bar * 0.92, 0.0) / 0.35)
        sub = np.sin(2.0 * np.pi * (root * 0.5 if root > 105 else root) * tt) * sub_env
        put_st(sub, sub, t0, 0.14)

        # Gentle mood-specific texture (soft Rhodes bell pulse for lofi/upbeat, deep pulse for tension/cinematic)
        if mood in ("lofi", "upbeat"):
            for b in (0, 2):
                tb = t0 + b * beat
                nb = int(min(beat * 1.8, seg_d) * SR)
                ttb = np.arange(nb, dtype=np.float64) / SR
                f_note = chord[(bi + b) % len(chord)]
                rhodes = (
                    np.sin(2.0 * np.pi * f_note * ttb)
                    + 0.18 * np.sin(2.0 * np.pi * f_note * 2.0 * ttb) * np.exp(-ttb / 0.18)
                ) * np.exp(-ttb / 0.65)
                pan_l = 0.85 if b == 0 else 1.15
                pan_r = 1.15 if b == 0 else 0.85
                put_st(rhodes * pan_l, rhodes * pan_r, tb, 0.065)
        elif mood == "tension":
            for b in range(4):
                tb = t0 + b * beat
                nb = int(beat * 0.75 * SR)
                ttb = np.arange(nb, dtype=np.float64) / SR
                pulse = np.sin(2.0 * np.pi * root * ttb) * np.exp(-ttb / 0.22)
                put_st(pulse, pulse, tb, 0.07 if b == 0 else 0.04)

    stereo = np.stack([left, right], axis=1)
    lpf_hz = {
        "ambient": 1800.0,
        "pad": 1900.0,
        "lofi": 2100.0,
        "cinematic": 2200.0,
        "tension": 2000.0,
        "upbeat": 2500.0,
    }.get(mood, 2200.0)
    return _warm_vocal_pocket_eq(stereo, sr=SR, lpf_hz=lpf_hz)


def _render_fluidsynth_bed(pack_cfg, dur, bpm, n_samples):
    """Render a warm FluidSynth pad + Rhodes bed, then apply vocal-pocket EQ."""
    return _render_fluidsynth_mood("cinematic", pack_cfg, dur, bpm, n_samples)


def _render_fluidsynth_mood(mood, pack_cfg, dur, bpm, n_samples):
    """Render a warm, non-intrusive music bed for the chosen mood.
    Uses warm analog pad synthesis for ambient/lofi/pad/cinematic (velvety, zero harsh percussion),
    and FluidSynth warm strings/pad + vocal-pocket EQ when requested for upbeat/tension."""
    # For ambient, pad, lofi, cinematic: our warm stereo pad synthesizer is cleaner, warmer,
    # and guaranteed free of harsh GM percussion/bright piano transients that fight speech.
    if mood in ("ambient", "pad", "lofi", "cinematic"):
        return _generate_warm_pad_bed(mood, pack_cfg, dur, bpm, n_samples)

    fs = shutil.which("fluidsynth")
    sf2 = _find_soundfont()
    if not fs or not sf2:
        return _generate_warm_pad_bed(mood, pack_cfg, dur, bpm, n_samples)

    m = (mood or "cinematic").lower()
    if m == "upbeat":
        mode_key, bpm_eff = "major", 96
        tr_pad = _MidiTrack(0, program=89, pan=64, vol=82)    # Warm Pad
        tr_keys = _MidiTrack(1, program=4, pan=56, vol=72)    # Electric Piano 1 (Rhodes)
        tr_bass = _MidiTrack(2, program=32, pan=64, vol=78)   # Acoustic Bass
        tracks = [tr_pad, tr_keys, tr_bass]
    elif m == "tension":
        mode_key, bpm_eff = "minor", 86
        tr_pad = _MidiTrack(0, program=49, pan=64, vol=86)    # Slow Strings
        tr_keys = _MidiTrack(1, program=89, pan=60, vol=68)   # Warm Pad layer
        tr_bass = _MidiTrack(2, program=42, pan=64, vol=80)   # Cello bass
        tracks = [tr_pad, tr_keys, tr_bass]
    else:
        return _generate_warm_pad_bed(m, pack_cfg, dur, bpm, n_samples)

    prog = MIDI_PROG[mode_key]
    beat = 60.0 / bpm_eff
    bar = beat * 4.0
    n_bars = int(dur / bar) + 2

    for bi in range(n_bars):
        chord, bass, _arp = prog[bi % len(prog)]
        t0 = bi * bar
        for p in chord:
            tr_pad.note(p, t0, bar * 0.99, vel=52)
        tr_bass.note(bass, t0, bar * 0.95, vel=64)
        for b in (0, 2):
            tr_keys.note(chord[b % len(chord)], t0 + b * beat, beat * 1.6, vel=46)

    chunks = [tr.write_bytes(dur + 2.0) for tr in tracks]
    hdr = b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), _MidiTrack.TPQ)
    mid = hdr + b"".join(b"MTrk" + struct.pack(">I", len(c)) + c for c in chunks)

    with tempfile.TemporaryDirectory() as td:
        mp, wp = Path(td) / "b.mid", Path(td) / "b.wav"
        mp.write_bytes(mid)
        r = subprocess.run(
            [fs, "-ni", "-g", "0.65", "-F", str(wp), "-r", str(SR), sf2, str(mp)],
            capture_output=True, text=True,
        )
        if r.returncode != 0 or not wp.exists():
            return _generate_warm_pad_bed(m, pack_cfg, dur, bpm, n_samples)
        data = _read_wav_stereo_f32(wp, expected_n=n_samples)

    lpf_hz = 2500.0 if m == "upbeat" else 2100.0
    return _warm_vocal_pocket_eq(data, sr=SR, lpf_hz=lpf_hz)


def _load_user_music(music_path, n_samples):
    """Decode any user-supplied MP3/WAV/M4A via ffmpeg, loop/trim to n_samples, and apply vocal-pocket EQ."""
    with tempfile.TemporaryDirectory() as td:
        wp = Path(td) / "u.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(music_path), "-ar", str(SR), "-ac", "2", "-f", "wav", str(wp)],
            check=True,
        )
        data = _read_wav_stereo_f32(wp)
    if len(data) == 0:
        return np.zeros((n_samples, 2))
    if len(data) < n_samples:
        reps = int(np.ceil(n_samples / len(data)))
        data = np.tile(data, (reps, 1))
    data = data[:n_samples]
    return _warm_vocal_pocket_eq(data, sr=SR, lpf_hz=2800.0)


def _process_voice_stem(voice, sr=SR):
    """Clean vocal stem: HPF 80 Hz, light warmth + clarity EQ, gentle de-ess, light vocal compression."""
    n = len(voice)
    if n == 0 or float(np.abs(voice).max()) < 1e-6:
        return voice
    ff = shutil.which("ffmpeg")
    if ff:
        try:
            with tempfile.TemporaryDirectory() as td:
                vin = Path(td) / "vin.wav"
                vout = Path(td) / "vout.wav"
                _write_wav_stereo_f32(vin, voice, sr=sr)
                # Warmth (+1.5dB @ 180Hz), presence clarity (+2.5dB @ 3.2kHz), de-ess (-2dB @ 7kHz), light compression
                af = (
                    "highpass=f=80,"
                    "equalizer=f=180:t=q:w=1.0:g=1.5,"
                    "equalizer=f=3200:t=q:w=1.2:g=2.5,"
                    "equalizer=f=7000:t=q:w=1.5:g=-2.0,"
                    "acompressor=threshold=-18dB:ratio=2.4:attack=6:release=85:makeup=1.5"
                )
                r = subprocess.run(
                    [ff, "-y", "-v", "error", "-i", str(vin), "-af", af, "-ar", str(sr), "-ac", "2", str(vout)],
                    capture_output=True, text=True,
                )
                if r.returncode == 0 and vout.exists():
                    out = _read_wav_stereo_f32(vout, expected_n=n)
                    # Normalize voice stem cleanly to active-speech RMS ~0.20 (-14 dBFS) with peak ceiling <= 0.85
                    mono = np.abs(out.mean(axis=1))
                    active = mono > 0.015
                    if np.any(active):
                        cur_rms = float(np.sqrt(np.mean(out[active] ** 2))) + 1e-9
                        gain = min(0.20 / cur_rms, 0.85 / (float(np.abs(out).max()) + 1e-9))
                        out = out * gain
                    return out
        except Exception:
            pass
    # Pure scipy fallback
    hpf = signal.butter(2, 80.0, "high", fs=sr, output="sos")
    out = signal.sosfilt(hpf, voice, axis=0)
    out = _biquad_peaking(out, 3200.0, 2.2, q=1.2, sr=sr)
    out = _biquad_peaking(out, 7000.0, -2.0, q=1.5, sr=sr)
    peak = float(np.abs(out).max()) + 1e-9
    return out * (0.82 / peak)


def _sidechain_duck_music(mus, voice, sr=SR):
    """Duck music bed cleanly 18-22 dB below speech using FFmpeg sidechaincompress (scipy fallback).
    Returns (ducked_music, stats_dict)."""
    n = len(mus)
    v_mono = np.abs(voice.mean(axis=1))
    # Smooth speech activity mask for exact RMS calibration & reporting
    b_m, a_m = signal.butter(1, 5.0, "low", fs=sr)
    v_env = signal.lfilter(b_m, a_m, v_mono)
    speech_mask = v_env > 0.014
    if not np.any(speech_mask):
        speech_mask = np.ones(n, dtype=bool)

    voice_rms = float(np.sqrt(np.mean(voice[speech_mask] ** 2))) + 1e-9
    voice_rms_db = round(20.0 * np.log10(max(voice_rms, 1e-6)), 2)

    # Set unducked music bed ~16.5 dB below speech RMS (warm & subtle in pauses)
    target_unducked_rms = voice_rms * (10.0 ** (-16.5 / 20.0))
    cur_mus_rms = float(np.sqrt(np.mean(mus ** 2))) + 1e-9
    mus_scaled = mus * (target_unducked_rms / cur_mus_rms)
    unducked_db = _rms_db(mus_scaled)

    ff = shutil.which("ffmpeg")
    method = "scipy_envelope"
    ducked = None

    if ff:
        try:
            with tempfile.TemporaryDirectory() as td:
                mp = Path(td) / "mus.wav"
                vp = Path(td) / "vox.wav"
                op = Path(td) / "duck.wav"
                _write_wav_stereo_f32(mp, mus_scaled, sr=sr)
                _write_wav_stereo_f32(vp, voice, sr=sr)
                # Real FFmpeg sidechaincompress: fast 25ms attack, smooth 380ms release, ~4-5dB duck during speech
                fc = "[0:a][1:a]sidechaincompress=threshold=0.05:ratio=2.4:attack=25:release=380:knee=4:makeup=1[out]"
                r = subprocess.run(
                    [
                        ff, "-y", "-v", "error",
                        "-i", str(mp), "-i", str(vp),
                        "-filter_complex", fc, "-map", "[out]",
                        "-ar", str(sr), "-ac", "2", str(op),
                    ],
                    capture_output=True, text=True,
                )
                if r.returncode == 0 and op.exists():
                    ducked = _read_wav_stereo_f32(op, expected_n=n)
                    method = "ffmpeg_sidechaincompress"
        except Exception:
            ducked = None

    if ducked is None:
        # Smooth attack/release envelope fallback
        b_s, a_s = signal.butter(1, 3.5, "low", fs=sr)
        venv = np.clip(signal.lfilter(b_s, a_s, v_mono) / 0.045, 0.0, 1.0)
        duck_gain = 1.0 - 0.45 * venv
        ducked = mus_scaled * duck_gain[:, None]

    # Verify music-during-speech sits comfortably 18-22 dB below speech (cap if needed)
    mus_speech_rms = float(np.sqrt(np.mean(ducked[speech_mask] ** 2))) + 1e-9
    gap_db = 20.0 * np.log10(max(voice_rms, 1e-6) / max(mus_speech_rms, 1e-6))
    if gap_db < 18.5 or gap_db > 22.5:
        # Calibrate cleanly into the 18.5-22.5 dB sweet spot under active speech (target ~20.5 dB)
        trim = 10.0 ** ((gap_db - 20.5) / 20.0)
        ducked = ducked * trim
        mus_speech_rms = float(np.sqrt(np.mean(ducked[speech_mask] ** 2))) + 1e-9
        gap_db = 20.0 * np.log10(max(voice_rms, 1e-6) / max(mus_speech_rms, 1e-6))

    stats = {
        "voice_active_rms_db": voice_rms_db,
        "music_unducked_rms_db": unducked_db,
        "music_ducked_rms_db": _rms_db(ducked),
        "music_during_speech_rms_db": round(20.0 * np.log10(max(mus_speech_rms, 1e-6)), 2),
        "voice_to_music_gap_db": round(gap_db, 2),
        "sidechain_method": method,
    }
    return ducked, stats


class Mixer:
    def __init__(self, pack, dur, seed=7):
        self.P, self.dur = PACKS[pack], dur
        self.rng = np.random.default_rng(seed)
        self.out = np.zeros((int(SR * dur), 2))

    # ---- primitives ------------------------------------------------------
    def tt(self, n): return np.arange(n) / SR
    def noise(self, d): return self.rng.standard_normal(int(d * SR))
    def _f(self, kind, fc): return signal.butter(2, fc, kind, fs=SR, output="sos")
    def lp(self, x, fc): return signal.sosfilt(self._f("low", fc), x)
    def hp(self, x, fc): return signal.sosfilt(self._f("high", fc), x)
    def bp(self, x, lo, hi): return signal.sosfilt(signal.butter(2, [lo, hi], "band", fs=SR, output="sos"), x)
    def nrm(self, x): return x / (np.abs(x).max() + 1e-9)

    def add(self, sig, t, pan=0.0, gain=1.0):
        i = int(t * SR); n = min(len(sig), self.out.shape[0] - i)
        if n <= 0 or i < 0: return
        sig = np.array(sig[:n], float); fi = min(len(sig), int(.008 * SR)); fo = min(len(sig), int(.02 * SR))
        sig[:fi] *= np.linspace(0, 1, fi); sig[-fo:] *= np.linspace(1, 0, fo)
        pan = np.broadcast_to(np.asarray(pan, float), (len(sig),))[:n]
        self.out[i:i + n, 0] += sig * gain * np.cos((pan + 1) * np.pi / 4)
        self.out[i:i + n, 1] += sig * gain * np.sin((pan + 1) * np.pi / 4)

    def thud(self, f0, f1, d, tau):
        f0, f1 = max(f0, 110), max(f1, 75)
        n = int(d * SR); t = self.tt(n); f = f1 + (f0 - f1) * np.exp(-t / .03)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / tau)

    def bell(self, f, d, tau, partials=None):
        n = int(d * SR); t = self.tt(n); x = np.zeros(n)
        for r, a in (partials or self.P["metal"]):
            x += a * np.sin(2 * np.pi * f * r * t + self.rng.uniform(0, 6.28)) * np.exp(-t / (tau / (0.6 + 0.4 * r)))
        return x * (1 - np.exp(-t / .002))

    def whoosh(self, d, f0, f1, pan0, pan1, peak=.5):
        n = int(d * SR); x = self.noise(d); y = np.zeros(n); blk = 512; zi = None
        for s in range(0, n, blk):
            fc = f0 * (f1 / f0) ** (s / n)
            sos = signal.butter(2, [max(60, fc * .6), min(SR / 2 - 100, fc * 1.5)], "band", fs=SR, output="sos")
            if zi is None: zi = signal.sosfilt_zi(sos) * 0
            seg, zi = signal.sosfilt(sos, x[s:s + blk], zi=zi); y[s:s + blk] = seg
        env = np.sin(np.pi * np.linspace(0, 1, n)) ** 2
        return self.nrm(y) * env * peak, np.linspace(pan0, pan1, n)

    def riser(self, d, f0=300, f1=7500, peak=.5):
        n = int(d * SR); y = np.zeros(n); x = self.noise(d); blk = 512; zi = None
        for s in range(0, n, blk):
            fc = f0 * (f1 / f0) ** (s / n)
            sos = signal.butter(2, [fc * .6, min(SR / 2 - 100, fc * 1.6)], "band", fs=SR, output="sos")
            if zi is None: zi = signal.sosfilt_zi(sos) * 0
            seg, zi = signal.sosfilt(sos, x[s:s + blk], zi=zi); y[s:s + blk] = seg
        return self.nrm(y) * np.linspace(0, 1, n) ** 2 * peak

    def reverb(self, x, tail=1.1):
        ir = self.noise(tail) * np.exp(-self.tt(int(tail * SR)) / .32); ir = self.lp(ir, 8500); ir /= np.abs(ir).sum() ** .5 * 8
        return signal.fftconvolve(x, ir)[:len(x)]

    def clink(self, t, k, idx):
        P = self.P; f = P["base"] * (1 + .11 * ((idx * 7) % 5))
        self.add(self.thud(*P["thud"], .16, .05), t, 0, .8 * k); self.add(self.bell(f, .45, P["tau"] * 3), t, 0, .33 * k)
        self.add(self.hp(self.noise(.02), 2500) * np.exp(-self.tt(int(.02 * SR)) / .004), t, 0, .5 * k)

    def stone(self, t, k, f0=110, f1=48):
        self.add(self.thud(f0, f1, .28, .09), t, 0, .95 * k)
        n = int(.12 * SR); b = self.lp(self.noise(.12), 1800) * np.exp(-self.tt(n) / .03); self.add(self.nrm(b), t, 0, .55 * k)
        self.add(self.bell(self.P["base"], .3, self.P["tau"] * 2), t, 0, .18 * k)

    def drip(self, t, g=.2):
        n = int(.14 * SR); tm = self.tt(n); f = 900 + 900 * np.minimum(tm / .05, 1)
        self.add(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tm / .035), t, .3, g)

    def sting(self, t0):
        P = self.P; self.add(self.thud(120, 50, .8, .3), t0, 0, .7)
        dry = np.zeros(self.out.shape[0])
        for i, f in enumerate(P["sting"]):
            b = self.bell(f, 1.6, .7, [(1, 1), (2, .35), (3, .12)]); j = int((t0 + .04 + i * .11) * SR)
            if j < len(dry): dry[j:j + len(b)] += b[:len(dry) - j] * .35
        pn = int(1.9 * SR); pad = sum(np.sin(2 * np.pi * f * self.tt(pn)) for f in (P["sting"][0] / 2, P["sting"][1] / 2, P["sting"][2] / 2))
        pad = pad * (1 - np.exp(-self.tt(pn) / .35)) * np.exp(-self.tt(pn) / 1.1); j = int(t0 * SR)
        if j < len(dry): dry[j:j + pn] += pad[:len(dry) - j] * .06
        self.add(dry + self.reverb(dry) * 1.4, 0, 0, 1.0)

    # ---- template handlers -------------------------------------------------
    def physics(self, ev, endT):
        P = self.P; last = {}; idx = 0
        for t0 in (0.12, 0.8):
            n = int(.4 * SR); t = self.tt(n); f = 130 + 25 * np.sin(2 * np.pi * 7 * t)
            saw = signal.sawtooth(2 * np.pi * np.cumsum(f) / SR) * .5 + self.noise(.4) * .15
            self.add(self.bp(saw, 300, 2200) * np.sin(np.pi * t / .4) ** 2, t0, 0, .10)
        for e in ev:
            if "hook" in e:
                h, t = e["hook"], e["t"]
                if h in ("throwL", "throwR"):
                    w, pn = self.whoosh(.9, 350, 2800, -.9 if h == "throwL" else .9, 0); self.add(w, t + .1, pn, .45)
                elif h == "ball":
                    self.add(self.riser(.9, 300, 7500), t - .9, 0, .4)
                    w, pn = self.whoosh(.8, 200, 1600, -.9, .5); self.add(w, t, pn, .5)
                    n = int(.9 * SR); r = self.lp(self.noise(.9), 340) * np.sin(np.pi * self.tt(n) / .9) ** 1.5; self.add(self.nrm(r), t, 0, .45)
                elif h == "floor":
                    w, pn = self.whoosh(1.0, 2400, 180, 0, 0, .5); self.add(w, t, pn, .4)
                    n = int(1.0 * SR); r = self.lp(self.noise(1.0), 260) * np.exp(-self.tt(n) / .4); self.add(self.nrm(r), t, 0, .4)
                elif h == "finalthrow":
                    w, pn = self.whoosh(.9, 300, 2800, -.9, 0); self.add(w, t + .1, pn, .45)
                continue
            kinds = {e["a"], e["b"]}; v, t = e["v"], e["t"]
            if "title" in kinds or ("shelf" in kinds and "final" not in kinds): continue
            if "final" in kinds:
                if v < 6 or last.get("final", -9) > t - .3: continue
                last["final"] = t; self.add(self.thud(150, 60, .2, .07), t, 0, .9)
                if P["final"] == "kaching":
                    self.add(self.hp(self.noise(.03), 2400) * np.exp(-self.tt(int(.03 * SR)) / .006), t, 0, .6)
                    for dt, f, g in ((.07, 2637, .55), (.09, 3951, .4), (.12, 5274, .22)): self.add(self.bell(f, 1.3, .55, [(1, 1), (2.76, .4), (5.4, .2)]), t + dt, 0, g)
                elif P["final"] == "gong": self.add(self.bell(196, 2.2, 1.2, [(1, 1), (1.5, .6), (2.1, .45), (2.7, .3)]), t, 0, .8)
                else:
                    for dt, f in ((0, 880), (.12, 1318.5), (.24, 1760)): self.add(self.bell(f, 1.2, .5, [(1, 1), (2, .3), (3, .12)]), t + dt, 0, .45)
                continue
            if "ball" in kinds:
                if "tile" in kinds:
                    if v < 18:
                        if v < 3 or last.get("bt", -9) > t - .09: continue
                        last["bt"] = t; self.clink(t, min(.5, v / 14), idx); idx += 1; continue
                    if last.get("boom", -9) > t - .5: continue
                    last["boom"] = t; self.add(self.thud(70, 32, 1.1, .35), t, 0, 1.0)
                    n = int(.45 * SR); b = self.lp(self.noise(.45), 2400) * np.exp(-self.tt(n) / .09); self.add(self.nrm(b), t, 0, .7)
                    for j in range(11): self.clink(t + .03 + j * .045 + self.rng.uniform(0, .02), .75 * (1 - j / 14), idx + j)
                    idx += 11
                elif v > 8 and last.get("bf", -9) < t - .25:
                    last["bf"] = t; self.add(self.thud(90, 45, .35, .12), t, 0, min(.8, v / 25))
                continue
            if last.get("land", -9) > t - .05 or v < 4: continue
            last["land"] = t; self.clink(t, float(np.clip((v - 3) / 22, .15, 1)), idx); idx += 1
        self.sting(endT + .02)

    def stick(self, ev, endT):
        P = self.P
        for e in ev:
            k, t = e["k"], e["t"]
            if k == "title":
                s = e.get("s", 1.0); self.add(self.thud(100, 45, .6, .2), t, 0, .9 * s); self.add(self.bell(300, .7, .16, [(1, 1), (2.3, .5), (3.7, .25)]), t, 0, .35 * s)
            elif k == "plaque":
                self.add(self.thud(130, 60, .28, .08), t, -.4, .8); self.add(self.hp(self.noise(.03), 1800) * np.exp(-self.tt(int(.03 * SR)) / .006), t, -.4, .45)
                self.add(self.bell(P["base"] * .8, .6, .14), t, -.4, .45)
            elif k == "crouch":
                n = int(.35 * SR); r = self.bp(self.noise(.35), 1500, 5500) * np.sin(np.pi * self.tt(n) / .35) ** 2; self.add(self.nrm(r), t, 0, .2)
                if e.get("heavy"):
                    m = int(.6 * SR); l = self.lp(self.noise(.6), 600) * np.sin(np.pi * self.tt(m) / .6) ** 2; self.add(self.nrm(l), t, 0, .18)
            elif k == "jump":
                w, pn = self.whoosh(.4, 300, 2200, -.2, .5); self.add(w, t, pn, .4)
                n = int(.14 * SR); h = self.bp(self.noise(.14), 1200, 3800) * np.sin(np.pi * self.tt(n) / .14); self.add(self.nrm(h), t, 0, .25)
            elif k == "land":
                if e["fail"]:
                    self.stone(t, .85, 85, 38)
                else:
                    self.stone(t, 1.0 if e["n"] < 4 else 1.15)
            elif k == "sweat": self.drip(t)
            elif k == "heart":
                g = .25 + .5 * e["g"]; self.add(self.thud(70, 45, .2, .07), t, 0, g); self.add(self.thud(62, 40, .22, .08), t + .17, 0, g * .8)
            elif k == "fade":
                w, pn = self.whoosh(.6, 400, 2800, 0, 0); self.add(w, t, pn, .3)
            elif k == "logo":
                self.add(self.bell(196, 2.6, 1.1, [(1, 1), (1.5, .6), (2.1, .45), (2.7, .3)]), t, 0, .8); self.add(self.thud(80, 35, 1.0, .3), t, 0, .8)
                w, pn = self.whoosh(1.0, 1500, 6500, -.3, .3); self.add(w, t - .1, pn, .3)
            elif k == "confetti":
                for j in range(3):
                    n = int(.1 * SR); b = self.lp(self.noise(.1), 5000) * np.exp(-self.tt(n) / .02); self.add(self.nrm(b), t + j * .06, (j - 1) * .5, .55)
                    self.add(self.thud(220, 110, .12, .04), t + j * .06, 0, .35)
                for j in range(46):
                    tj = t + .12 + self.rng.uniform(0, 1.5) ** 1.2
                    self.add(self.hp(self.noise(.012), 4000) * np.exp(-self.tt(int(.012 * SR)) / .003), tj, self.rng.uniform(-.8, .8), .22 * max(0, 1 - (tj - t) / 2.2))
            elif k == "final":
                self.add(self.thud(130, 55, .3, .09), t, 0, .8); self.add(self.hp(self.noise(.03), 1800) * np.exp(-self.tt(int(.03 * SR)) / .006), t, 0, .4)
                self.add(self.bell(392, 1.4, .55, [(1, 1), (2, .3), (3, .12)]), t + .02, 0, .45); self.add(self.bell(523.3, 1.6, .6, [(1, 1), (2, .3), (3, .12)]), t + .12, 0, .45)
        for tj in (11.95, 12.5): self.stone(tj, .45)
        self.sting(endT + .02)

    def formats(self, ev, endT):
        P = self.P; semis = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21]
        for e in ev:
            k, t = e["k"], e["t"]
            if k == "title":
                w, pn = self.whoosh(.6, 300, 2600, -.5, 0); self.add(w, t, pn, .4); self.add(self.thud(100, 50, .5, .16), t + .05, 0, .6)
            elif k == "whoosh":
                w, pn = self.whoosh(.45, 400, 3200, e.get("p0", .8), e.get("p1", -.8)); self.add(w, t, pn, .38)
            elif k == "slam":
                self.add(self.thud(120, 38, .5, .14), t, 0, .95)
                n = int(.15 * SR); b = self.lp(self.noise(.15), 2400) * np.exp(-self.tt(n) / .04); self.add(self.nrm(b), t, 0, .55)
                self.add(self.bell(P["base"] * (1 + .06 * e.get("i", 0)), .5, .12), t, 0, .3)
            elif k == "card":
                n = int(.09 * SR); b = self.bp(self.noise(.09), 700, 4500) * np.exp(-self.tt(n) / .02); self.add(self.nrm(b), t, .3, .55); self.add(self.thud(150, 70, .2, .06), t, 0, .55)
            elif k == "crack":
                n = int(.12 * SR); b = self.hp(self.noise(.12), 2800) * np.exp(-self.tt(n) / .015); self.add(self.nrm(b), t, 0, .6)
                self.add(self.bell(3200, .35, .1, [(1, 1), (2.3, .4)]), t, 0, .3)
            elif k == "shatter":
                self.add(self.thud(80, 40, .5, .15), t, 0, .65)
                for j in range(34):
                    tj = t + self.rng.uniform(0, .55); self.add(self.bell(self.rng.uniform(2200, 6800), .25, .07, [(1, 1), (1.7, .4)]), tj, self.rng.uniform(-.7, .7), .14 * (1 - (tj - t) / .8))
            elif k == "reveal":
                for dt, f in ((0, 523.3), (.08, 659.3), (.16, 784), (.26, 1046.5)): self.add(self.bell(f, 1.4, .5, [(1, 1), (2, .3), (3, .1)]), t + dt, 0, .4)
            elif k == "word":
                f = 440 * 2 ** (semis[e["i"] % len(semis)] / 12); self.add(self.bell(f, .5, .14, [(1, 1), (2, .25), (3, .08)]), t, 0, .22)
                n = int(.02 * SR); self.add(self.hp(self.noise(.02), 3500) * np.exp(-self.tt(n) / .004), t, 0, .12)
            elif k == "emph":
                self.add(self.thud(90, 40, .8, .25), t, 0, .85); self.add(self.bell(196, 1.6, .6, [(1, 1), (1.5, .5), (2.1, .3)]), t, 0, .45)
                w, pn = self.whoosh(.5, 500, 3600, -.3, .3); self.add(w, t - .05, pn, .3)
            elif k == "riser":
                self.add(self.riser(e.get("d", .9)), t, 0, .22)
        self.sting(endT + .02)

    def pluck(self, f, d=.16, g=.25, t=0, pan=0):
        n = int(d * SR); tm = self.tt(n); x = (np.sin(2 * np.pi * f * tm) + .3 * np.sin(2 * np.pi * 2 * f * tm) + .12 * np.sin(2 * np.pi * 3 * f * tm)) * np.exp(-tm / (d / 4))
        self.add(x, t, pan, g)

    def explainer(self, ev, endT):
        alt = 0
        for e in ev:
            k, t = e["k"], e["t"]
            if k == "cut":
                alt = 1 - alt; w, pn = self.whoosh(.4, 280, 1900, -.3 if alt else .3, .3 if alt else -.3, .5); self.add(w, t - .05, pn, .28)
            elif k == "bubble": self.pluck(520 * (1 + .12 * (e.get("i", 0) % 4)), .2, .32, t)
            elif k == "xout":
                self.add(self.thud(150, 80, .35, .1), t + .2, 0, .5)
                n = int(.3 * SR); tm = self.tt(n); f = 330 - 130 * tm / .3; self.add(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tm / .1), t + .05, 0, .22)
            elif k == "hearts":
                self.add(self.bell(880, .8, .3, [(1, 1), (2, .2)]), t, .2, .24); self.add(self.bell(1175, .8, .3, [(1, 1), (2, .2)]), t + .12, .2, .24)
            elif k == "glow":
                for f in (392, 523.3, 659.3): self.add(self.bell(f, 1.6, .55, [(1, 1), (2, .22), (3, .08)]), t, 0, .2)
            elif k == "cta":
                for dt, f in ((0, 784), (.1, 988), (.2, 1318.5)): self.add(self.bell(f, 1.2, .4, [(1, 1), (2, .22), (3, .08)]), t + dt, 0, .3)
            elif k == "word": self.pluck(320, .3, .22, t)
        self.sting(endT + .02)

    # ---- brighter synth music bed (fallback or explicit "synth") ----------
    def music_synth(self, bpm):
        P = self.P; n = self.out.shape[0]; beat = 60 / bpm; bar = beat * 4; m = np.zeros(n)
        prog = PROG[P["mode"]]
        def put(sig, t, g):
            i = int(t * SR); k = min(len(sig), n - i)
            if k > 0 and i >= 0: m[i:i + k] += sig[:k] * g
        for bi in range(int(self.dur / bar) + 1):
            chord, root = prog[bi % 4]; t0 = bi * bar; d = bar + .6; nn = int(d * SR); tm = self.tt(nn)
            env = (1 - np.exp(-tm / .45)) * np.exp(-np.maximum(tm - bar, 0) / .25)
            pad = sum(
                np.sin(2 * np.pi * f * tm)
                + .40 * np.sin(2 * np.pi * f * 2.002 * tm)
                + .20 * np.sin(2 * np.pi * f * 3.001 * tm)
                + .55 * np.sin(2 * np.pi * f * 1.004 * tm)
                for f in chord
            )
            put(pad * env, t0, .085)
            for b in range(4):
                tb = t0 + b * beat; nb = int(beat * 1.15 * SR); ttb = self.tt(nb)
                put((np.sin(2 * np.pi * root * ttb) + .25 * np.sin(2 * np.pi * root * 2 * ttb)) * np.exp(-ttb / .28), tb, .13)
                if b in (0, 2): put(self.thud(115, 78, .18, .065), tb, .085)
                # Crisp soft hi-hat on 8th notes
                for sub in (0.0, 0.5):
                    nh = int(0.03 * SR)
                    hh = self.hp(self.noise(0.03), 6000) * np.exp(-self.tt(nh) / 0.008)
                    put(self.nrm(hh), tb + sub * beat, .028 if sub == 0 else .018)
        m = self.lp(m, 7500)
        m *= np.minimum(1, np.arange(n) / SR / .3)
        return np.stack([m, m], 1)


    def pro(self, ev, endT):
        """Tasteful, subtle short-form sound design: warm risers, silky whooshes, soft pops, low stat booms."""
        for e in ev:
            k, t = e["k"], float(e["t"])
            if k in ("bass_hit", "stat_boom"):
                # Warm cinematic low sub-boom (88 Hz -> 36 Hz)
                self.add(self.thud(88, 36, 0.55, 0.19), t, 0, 0.72)
                n = int(0.12 * SR)
                sub = self.lp(self.noise(0.12), 900) * np.exp(-self.tt(n) / 0.035)
                self.add(self.nrm(sub), t, 0, 0.20)
            elif k == "whoosh":
                # Silky filtered air whoosh on transitions (never harsh)
                d = float(e.get("dir", 1))
                w, pn = self.whoosh(0.28, 240, 2200, -0.55 * d, 0.55 * d)
                self.add(w, t, pn, 0.30)
            elif k in ("riser", "hook_riser"):
                dur_r = float(e.get("d", 0.55))
                n = int(dur_r * SR)
                tt = self.tt(n)
                env = (tt / dur_r) ** 2.0 * np.exp(-np.maximum(tt - dur_r * 0.9, 0.0) / 0.03)
                sweep = self.bp(self.noise(dur_r), 380, 2800) * env
                tone = np.sin(2 * np.pi * (160 + 380 * (tt / dur_r) ** 2) * tt) * env * 0.25
                self.add(self.nrm(sweep + tone), t, 0, 0.24)
            elif k == "impact":
                self.add(self.thud(110, 42, 0.34, 0.10), t, 0, 0.60)
                n = int(0.06 * SR)
                cr = self.bp(self.noise(0.06), 600, 2400) * np.exp(-self.tt(n) / 0.015)
                self.add(self.nrm(cr), t, 0, 0.22)
            elif k == "hit":
                # Tight, punchy K.O. / stamp slam (sub-punch + crisp transient)
                self.add(self.thud(135, 38, 0.36, 0.085), t, 0, 0.78)
                n = int(0.055 * SR)
                tt = self.tt(n)
                snap = self.bp(self.noise(0.055), 900, 3800) * np.exp(-tt / 0.012)
                self.add(self.nrm(snap), t, 0, 0.32)
            elif k == "thud":
                # Deep tactile sub-thud for vaults, weights, and heavy locks
                self.add(self.thud(108, 38, 0.34, 0.09), t, float(e.get("pan", 0.0)), 0.66)
            elif k == "sparkle":
                # Shimmering harmonic cluster for neurons firing, lightbulb ignition & reveals
                for dt_s, f_s, pan_s in ((0.0, 1318.5, -0.25), (0.045, 1760.0, 0.0), (0.095, 2093.0, 0.25)):
                    self.add(self.bell(f_s, 0.32, 0.10, [(1, 1.0), (2, 0.22)]), t + dt_s, pan_s, 0.20)
            elif k == "morph":
                # Smooth resonant filter sweep for continuous shape morph & line draw-on
                w, pn = self.whoosh(0.36, 320, 1950, -0.35, 0.35)
                self.add(w, t, pn, 0.24)
                n_m = int(0.28 * SR)
                tm = self.tt(n_m)
                sw = np.sin(2 * np.pi * (240 + 300 * (tm / 0.28)) * tm) * np.sin(np.pi * tm / 0.28)
                self.add(self.nrm(sw), t, 0.0, 0.12)
            elif k == "click":
                # Crisp tactile UI / mouse cursor click
                n = int(0.028 * SR)
                tt = self.tt(n)
                clk = (
                    np.sin(2 * np.pi * 2400 * tt) * np.exp(-tt / 0.0045)
                    + 0.45 * np.sin(2 * np.pi * 4600 * tt) * np.exp(-tt / 0.003)
                )
                self.add(self.nrm(clk), t, float(e.get("pan", 0.0)), 0.28)
            elif k == "pop":
                # Soft organic bubble/wood pop for sequential reveals
                n = int(0.042 * SR)
                tt = self.tt(n)
                p = np.sin(2 * np.pi * (460 * np.exp(-tt / 0.018)) * tt) * np.exp(-tt / 0.011)
                self.add(self.nrm(p), t, float(e.get("pan", 0.0)), 0.18)
            elif k == "tick":
                n = int(0.045 * SR)
                tt = self.tt(n)
                tk = np.sin(2 * np.pi * 1120 * tt) * np.exp(-tt / 0.011) + 0.35 * np.sin(2 * np.pi * 1680 * tt) * np.exp(-tt / 0.009)
                self.add(self.nrm(tk), t, 0.10, 0.22)
            elif k == "glitch":
                n = int(0.09 * SR)
                tt = self.tt(n)
                gl = self.bp(self.noise(0.09), 1100, 4200) * (np.sin(2 * np.pi * 55 * tt) > 0) * np.exp(-tt / 0.035)
                self.add(self.nrm(gl), t, 0, 0.20)
            elif k == "flash":
                w, pn = self.whoosh(0.22, 900, 3200, -0.2, 0.2)
                self.add(w, t, pn, 0.22)
            elif k == "sonic_logo":
                # Warm, modern 3-note Readers Mix broadcast chime (D5 -> F#5 -> A5 + gentle D4 bloom)
                notes = [(0.00, 587.33, 0.34, -0.18), (0.14, 739.99, 0.36, 0.0), (0.28, 880.00, 0.52, 0.18)]
                for dt_n, freq, dur_n, pan_n in notes:
                    n_s = int(dur_n * SR)
                    tm = self.tt(n_s)
                    atk = np.minimum(tm / 0.014, 1.0)
                    dec = np.exp(-tm / (dur_n * 0.42))
                    tone = (
                        np.sin(2 * np.pi * freq * tm)
                        + 0.24 * np.sin(2 * np.pi * (freq * 2.0) * tm) * np.exp(-tm / 0.09)
                        + 0.10 * np.sin(2 * np.pi * (freq * 0.5) * tm)
                    ) * atk * dec
                    self.add(self.nrm(tone), t + dt_n, pan_n, 0.24)
                # Subtle warm low broadcast pad underneath
                n_b = int(0.65 * SR)
                tb = self.tt(n_b)
                bloom = np.sin(2 * np.pi * 293.66 * tb) * np.minimum(tb / 0.04, 1.0) * np.exp(-tb / 0.28)
                self.add(self.nrm(bloom), t + 0.02, 0.0, 0.14)
            elif k == "cta":
                # Subtle warm resolving chime on end card
                self.add(self.thud(82, 36, 0.48, 0.18), t, 0, 0.50)
                self.add(self.bell(440.0, 1.1, 0.38, [(1, 1), (2, 0.22)]), t + 0.03, 0, 0.22)
                self.add(self.bell(554.37, 1.2, 0.42, [(1, 1), (2, 0.18)]), t + 0.13, 0, 0.20)

    def build_music(self, music_opt, bpm):
        n = self.out.shape[0]
        if music_opt is False or (isinstance(music_opt, str) and music_opt.lower() == "off"):
            return None
        known_moods = ("cinematic", "upbeat", "tension", "ambient", "lofi", "pad")
        if isinstance(music_opt, str) and music_opt.lower() not in (*known_moods, "synth"):
            return _load_user_music(music_opt, n)
        if music_opt is True or (isinstance(music_opt, str) and music_opt.lower() in known_moods):
            mood = "cinematic" if music_opt is True else music_opt.lower()
            bed = _render_fluidsynth_mood(mood, self.P, self.dur, bpm, n)
            if bed is not None:
                return bed
        return _warm_vocal_pocket_eq(self.music_synth(bpm), sr=SR, lpf_hz=2400.0)

    def finish(self, music=True, bpm=None, sfx="soft", voice=None):
        global LAST_MIX_STATS
        LAST_MIX_STATS = {}
        g = {"soft": .30, "minimal": .20, "off": 0.0}[sfx]
        # Warm, non-harsh SFX bus (6.5 kHz LPF so SFX accent without piercing)
        lpf = signal.butter(3, 6500, "low", fs=SR, output="sos")
        hpf = signal.butter(2, 55, "high", fs=SR, output="sos")
        self.out = signal.sosfilt(hpf, signal.sosfilt(lpf, self.out, axis=0), axis=0) * g

        proc_voice = None
        if voice is not None:
            proc_voice = _process_voice_stem(voice, sr=SR)
            # Keep SFX subtle underneath speech
            self.out = self.out * 0.62

        mus = self.build_music(music, bpm or self.P["bpm"])
        if mus is not None:
            if proc_voice is not None:
                ducked_mus, stats = _sidechain_duck_music(mus, proc_voice, sr=SR)
                LAST_MIX_STATS = stats
                self.out = self.out + ducked_mus
            else:
                sfxe = np.abs(self.out.mean(1))
                b, a = signal.butter(1, 7, "low", fs=SR)
                env = np.clip(signal.lfilter(b, a, sfxe) / .22, 0, 1)
                duck = 1.0 - 0.35 * env
                self.out = self.out + mus * duck[:, None] * 0.85

        if proc_voice is not None:
            self.out = self.out + proc_voice

        peak = float(np.abs(self.out).max())
        if peak > 0.92:
            self.out = np.tanh(self.out * 1.02) / np.tanh(1.02)
            self.out *= 0.89 / (float(np.abs(self.out).max()) + 1e-9)

        # Gentle fade-out at very end
        k = min(len(self.out), int(.30 * SR))
        if k > 1:
            fade = np.ones(len(self.out))
            fade[-k:] = np.linspace(1, 0, k)
            self.out *= fade[:, None]

    def save(self, path):
        with wave.open(str(path), "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((np.clip(self.out, -1.0, 1.0) * 32767).astype("<i2").tobytes())



def compute_voice_envelope(voice_path, fps=30):
    """Precompute a compact per-frame normalized voice amplitude envelope (0..1) for visual waves."""
    try:
        import voice as V
        v = V.decode(str(voice_path), 16000, 1)
        if v is None or len(v) == 0:
            return []
        mono = np.abs(v.reshape(-1).astype(np.float32))
        hop = max(1, int(round(16000 / max(1, int(fps)))))
        n_frames = max(1, int(np.ceil(len(mono) / hop)))
        pad = n_frames * hop - len(mono)
        if pad > 0:
            mono = np.pad(mono, (0, pad))
        rms = np.sqrt(np.mean(mono.reshape(n_frames, hop) ** 2, axis=1))
        peak = float(np.percentile(rms, 96)) if len(rms) > 4 else float(rms.max())
        if peak < 1e-5:
            return [0.0] * n_frames
        norm = np.clip(rms / (peak * 1.05), 0.0, 1.0)
        # Gentle attack/release smoothing so waves feel fluid and organic
        out = np.zeros_like(norm)
        prev = 0.0
        for i, val in enumerate(norm):
            alpha = 0.55 if val > prev else 0.28
            prev = prev + alpha * (float(val) - prev)
            out[i] = prev
        return [round(float(x), 2) for x in out]
    except Exception:
        return []


def build(events, cfg, wav_path):
    m = Mixer(cfg.get("pack", "mind"), cfg["dur"])
    getattr(m, cfg["template"])(events, cfg["endT"])
    voice = None
    if cfg.get("voice"):
        import voice as V
        v = V.decode(cfg["voice"], SR, 2)
        n = int(cfg["dur"] * SR)
        voice = np.zeros((n, 2))
        voice[: min(n, len(v))] = v[:n]
    m.finish(cfg.get("music", True), cfg.get("bpm"), cfg.get("sfx", "soft"), voice)
    m.save(wav_path)
    return wav_path
