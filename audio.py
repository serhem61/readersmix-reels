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


def _render_fluidsynth_bed(pack_cfg, dur, bpm, n_samples):
    """Render a rich multi-instrument GM music bed via FluidSynth + FluidR3_GM.sf2."""
    sf2 = _find_soundfont()
    if not sf2 or not shutil.which("fluidsynth"):
        return None
    beat = 60.0 / bpm
    bar = beat * 4.0
    prog = MIDI_PROG[pack_cfg["mode"]]

    tr_keys = _MidiTrack(0, pack_cfg["gm_keys"], pan=58, vol=96)
    tr_pad = _MidiTrack(1, pack_cfg["gm_pad"], pan=70, vol=82)
    tr_bass = _MidiTrack(2, pack_cfg["gm_bass"], pan=64, vol=104)
    tr_lead = _MidiTrack(3, pack_cfg["gm_lead"], pan=76, vol=74)
    tr_drum = _MidiTrack(9, 0, pan=64, vol=88)

    n_bars = int(dur / bar) + 2
    for bi in range(n_bars):
        chord, bass_n, arp = prog[bi % len(prog)]
        t0 = bi * bar
        if t0 > dur + 0.5:
            break
        # Warm string pad
        for p in chord:
            tr_pad.note(p, t0, bar * 0.98, vel=64)
        # Electric/acoustic piano chords on beats 1 and 3
        for b_off, vel in ((0.0, 78), (2.0, 68)):
            for idx, p in enumerate(chord):
                tr_keys.note(p, t0 + b_off * beat + idx * 0.018, beat * 1.85, vel=vel)
        # Driving bass on beats 1, 2.5, 3
        tr_bass.note(bass_n, t0, beat * 1.3, vel=92)
        tr_bass.note(bass_n, t0 + 1.5 * beat, beat * 0.45, vel=76)
        tr_bass.note(bass_n, t0 + 2.0 * beat, beat * 1.3, vel=88)
        tr_bass.note(bass_n + 7, t0 + 3.5 * beat, beat * 0.45, vel=72)
        # Subtle melodic pluck/arp
        for step in range(4):
            tr_lead.note(arp[step % len(arp)], t0 + (step + 0.5) * beat, beat * 0.65, vel=58 + (step % 2) * 8)
        # Clean modern percussion (kick 36, soft rim/snare 37/38, closed hi-hat 42)
        for step in range(8):
            ts = t0 + step * (beat / 2.0)
            if step in (0, 4):
                tr_drum.note(36, ts, 0.15, vel=82)
            if step in (2, 6):
                tr_drum.note(37, ts, 0.12, vel=58)
            tr_drum.note(42, ts, 0.08, vel=44 if step % 2 == 0 else 30)

    tracks = [tr_keys, tr_pad, tr_bass, tr_lead, tr_drum]
    with tempfile.TemporaryDirectory() as tmp:
        mid = os.path.join(tmp, "bed.mid")
        wav = os.path.join(tmp, "bed.wav")
        with open(mid, "wb") as f:
            f.write(b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), _MidiTrack.TPQ))
            for tr in tracks:
                tb = tr.write_bytes(dur)
                f.write(b"MTrk" + struct.pack(">I", len(tb)) + tb)
        r = subprocess.run(
            ["fluidsynth", "-ni", "-q", "-R", "1", "-C", "0", "-g", "0.65",
             "-r", str(SR), "-O", "float", "-T", "wav", "-F", wav, sf2, mid],
            capture_output=True,
        )
        if r.returncode != 0 or not os.path.exists(wav):
            return None
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", wav, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
            check=True, capture_output=True,
        ).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
    out = np.zeros((n_samples, 2), dtype=np.float64)
    k = min(n_samples, len(x))
    out[:k] = x[:k]
    # Normalize gently to bed level (~0.24 RMS) with smooth fade-in
    rms = float(np.sqrt(np.mean(out ** 2))) + 1e-9
    out = out * (0.20 / rms)
    fi = min(n_samples, int(0.35 * SR))
    out[:fi] *= np.linspace(0, 1, fi)[:, None]
    return out



def _render_fluidsynth_mood(mood, pack_cfg, dur, bpm, n_samples):
    """Render mood-specific FluidSynth bed: cinematic, upbeat (lo-fi/plucky), or tension."""
    if mood == "upbeat":
        cfg = dict(pack_cfg, mode="major", gm_keys=4, gm_pad=89, gm_bass=33, gm_lead=11)
        return _render_fluidsynth_bed(cfg, dur, max(98, bpm), n_samples)
    if mood == "tension":
        cfg = dict(pack_cfg, mode="minor", gm_keys=0, gm_pad=48, gm_bass=38, gm_lead=46)
        return _render_fluidsynth_bed(cfg, dur, min(84, bpm), n_samples)
    return _render_fluidsynth_bed(pack_cfg, dur, bpm, n_samples)


def _load_user_music(music_path, n_samples):
    """Decode a user-supplied music file, loop or trim to n_samples, normalize to bed level."""
    import voice as V
    x = V.decode(music_path, SR, ch=2).astype(np.float64)
    if len(x) < n_samples:
        reps = (n_samples // len(x)) + 1
        x = np.tile(x, (reps, 1))[:n_samples]
    else:
        x = x[:n_samples]
    rms = float(np.sqrt(np.mean(x ** 2))) + 1e-9
    x = x * (0.21 / rms)
    fi = min(n_samples, int(0.35 * SR))
    x[:fi] *= np.linspace(0, 1, fi)[:, None]
    return x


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
        """High-retention short-form sound design: bass hits, whooshes, risers, impacts, pops, ticks."""
        for e in ev:
            k, t = e["k"], float(e["t"])
            if k == "bass_hit":
                self.add(self.thud(115, 36, 0.72, 0.24), t, 0, 1.05)
                n = int(0.16 * SR)
                sub = self.lp(self.noise(0.16), 1800) * np.exp(-self.tt(n) / 0.045)
                self.add(self.nrm(sub), t, 0, 0.42)
            elif k == "whoosh":
                d = float(e.get("dir", 1))
                w, pn = self.whoosh(0.32, 340, 3400, -0.65 * d, 0.65 * d)
                self.add(w, t, pn, 0.46)
            elif k == "riser":
                dur_r = 0.72
                n = int(dur_r * SR)
                tt = self.tt(n)
                env = (tt / dur_r) ** 2.2
                sweep = self.bp(self.noise(dur_r), 600, 4800) * env
                tone = np.sin(2 * np.pi * (220 + 660 * (tt / dur_r) ** 2) * tt) * env * 0.35
                self.add(self.nrm(sweep + tone), t, 0, 0.38)
            elif k == "impact":
                self.add(self.thud(135, 44, 0.42, 0.12), t, 0, 0.85)
                n = int(0.08 * SR)
                cr = self.bp(self.noise(0.08), 900, 4200) * np.exp(-self.tt(n) / 0.018)
                self.add(self.nrm(cr), t, 0, 0.42)
            elif k == "pop":
                n = int(0.045 * SR)
                tt = self.tt(n)
                p = np.sin(2 * np.pi * (520 * np.exp(-tt / 0.016)) * tt) * np.exp(-tt / 0.012)
                self.add(self.nrm(p), t, 0, 0.22)
            elif k == "tick":
                n = int(0.055 * SR)
                tt = self.tt(n)
                tk = np.sin(2 * np.pi * 1380 * tt) * np.exp(-tt / 0.012) + 0.5 * np.sin(2 * np.pi * 2070 * tt) * np.exp(-tt / 0.010)
                self.add(self.nrm(tk), t, 0.15, 0.34)
            elif k == "glitch":
                n = int(0.11 * SR)
                tt = self.tt(n)
                gl = self.bp(self.noise(0.11), 1600, 7500) * (np.sin(2 * np.pi * 65 * tt) > 0) * np.exp(-tt / 0.045)
                self.add(self.nrm(gl), t, 0, 0.34)
            elif k == "flash":
                w, pn = self.whoosh(0.24, 1400, 5600, -0.2, 0.2)
                self.add(w, t, pn, 0.30)
            elif k == "cta":
                self.add(self.thud(95, 38, 0.65, 0.22), t, 0, 0.72)
                self.add(self.bell(523.25, 1.3, 0.45, [(1, 1), (2, 0.35), (3, 0.15)]), t + 0.04, 0, 0.36)
                self.add(self.bell(659.25, 1.4, 0.5, [(1, 1), (2, 0.3)]), t + 0.16, 0, 0.34)
        self.sting(endT + 0.05)

    def build_music(self, music_opt, bpm):
        n = self.out.shape[0]
        if music_opt is False or (isinstance(music_opt, str) and music_opt.lower() == "off"):
            return None
        if isinstance(music_opt, str) and music_opt.lower() not in ("cinematic", "upbeat", "tension", "synth"):
            return _load_user_music(music_opt, n)
        if music_opt is True or (isinstance(music_opt, str) and music_opt.lower() in ("cinematic", "upbeat", "tension")):
            mood = "cinematic" if music_opt is True else music_opt.lower()
            bed = _render_fluidsynth_mood(mood, self.P, self.dur, bpm, n)
            if bed is not None:
                return bed
        return self.music_synth(bpm)

    def finish(self, music=True, bpm=None, sfx="soft", voice=None):
        g = {"soft": .46, "minimal": .32, "off": 0.0}[sfx]
        # Brighter SFX bus: raised low-pass from 3.8 kHz -> 12 kHz!
        lpf = signal.butter(3, 12000, "low", fs=SR, output="sos")
        hpf = signal.butter(2, 65, "high", fs=SR, output="sos")
        self.out = signal.sosfilt(hpf, signal.sosfilt(lpf, self.out, axis=0), axis=0) * g
        venv = None
        if voice is not None:
            voice = voice / (np.abs(voice).max() + 1e-9) * .88
            b, a = signal.butter(1, 6, "low", fs=SR)
            venv = np.clip(signal.lfilter(b, a, np.abs(voice.mean(1))) / .05, 0, 1)
            self.out = self.out * .65
        mus = self.build_music(music, bpm or self.P["bpm"])
        if mus is not None:
            sfxe = np.abs(self.out.mean(1))
            b, a = signal.butter(1, 7, "low", fs=SR)
            env = np.clip(signal.lfilter(b, a, sfxe) / .22, 0, 1)
            duck = 1.0 - 0.48 * env
            if venv is not None:
                duck = duck * (1.0 - 0.72 * venv)
            self.out = self.out + mus * duck[:, None] * 1.0
        if voice is not None:
            self.out = self.out + voice
        peak = float(np.abs(self.out).max())
        if peak > 1e-9:
            self.out = np.tanh(self.out * 1.08) / np.tanh(1.08)
            self.out *= 0.89 / (float(np.abs(self.out).max()) + 1e-9)
        k = min(len(self.out), int(.25 * SR))
        fade = np.ones(len(self.out)); fade[-k:] = np.linspace(1, 0, k)
        self.out *= fade[:, None]

    def save(self, path):
        with wave.open(str(path), "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((np.clip(self.out, -1.0, 1.0) * 32767).astype("<i2").tobytes())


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
