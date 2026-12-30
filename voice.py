"""Readers Mix engine v2 — sync scenes to a recorded voice-over (no ASR needed).
Scene boundaries are placed on speech pauses matching each scene's share of the script,
with strict validation and clean fallback to proportional word-count timing."""
from pathlib import Path
import subprocess
import numpy as np


def decode(path, sr, ch=1):
    """Decode audio file to float32 numpy array; raises clear errors on missing, unreadable, or silent audio."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(
            f"ملف الصوت غير موجود: {p} / Audio file not found: {p}"
        )
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", str(ch), "-ar", str(sr), "-"],
        capture_output=True,
    )
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(
            f"فشل فك ترميز ملف الصوت '{p}': {err} / Failed to decode audio '{p}': {err}"
        )
    if not r.stdout:
        raise ValueError(
            f"ملف الصوت فارغ (0 بايت): {p} / Decoded audio is empty: {p}"
        )
    x = np.frombuffer(r.stdout, np.float32)
    if ch > 1:
        n = (len(x) // ch) * ch
        x = x[:n].reshape(-1, ch)
    if len(x) == 0:
        raise ValueError(
            f"ملف الصوت فارغ: {p} / Decoded audio has zero samples: {p}"
        )
    rms = float(np.sqrt(np.mean(x.astype(np.float64) ** 2)))
    if rms < 1e-5:
        raise ValueError(
            f"ملف الصوت صامت تمامًا (RMS={rms:.2e}): {p} / Audio file appears silent (RMS={rms:.2e}): {p}"
        )
    return x


def _proportional_durs(word_counts, total_dur):
    wc = [max(1, int(w)) for w in word_counts]
    tot = float(sum(wc))
    durs = [round(total_dur * (w / tot), 3) for w in wc]
    # Keep exact sum
    if durs:
        durs[-1] = round(max(0.4, total_dur - sum(durs[:-1])), 3)
    return durs


def scene_durs(path, word_counts, tail=0.5, min_gap=0.16, min_scene_dur=0.5):
    """Align scene boundaries to speech pauses; falls back to word-count timing if boundaries are invalid."""
    if not word_counts:
        raise ValueError("قائمة المشاهد فارغة / word_counts cannot be empty.")
    sr = 16000
    x = decode(path, sr, ch=1)
    hop = int(0.01 * sr)
    n = len(x) // hop
    if n < 10:
        raise ValueError(
            f"ملف الصوت قصير جدًا ({len(x)/sr:.2f}s): {path} / Voice file too short ({len(x)/sr:.2f}s): {path}"
        )
    rms = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(1))
    thr = max(0.015 * float(rms.max()), float(np.percentile(rms, 95)) * 0.08)
    sp = rms > thr
    k = np.ones(5) / 5
    sp = np.convolve(sp.astype(float), k, "same") > 0.5
    idx = np.where(sp)[0]
    if len(idx) == 0:
        raise ValueError(
            f"لم يتم العثور على كلام واضح في ملف الصوت: {path} / No speech detected in voice file: {path}"
        )
    t0, t1 = float(idx[0]) * 0.01, float(idx[-1] + 1) * 0.01
    total_dur = max(float(len(x) / sr), t1 + tail)

    if len(word_counts) == 1:
        return [round(total_dur, 3)], total_dur

    gaps = []
    i = int(idx[0])
    end_i = int(idx[-1])
    while i < end_i:
        if not sp[i]:
            j = i
            while j < end_i and not sp[j]:
                j += 1
            if (j - i) * 0.01 >= min_gap:
                gaps.append(((i + j) / 2.0 * 0.01, (j - i) * 0.01))
            i = j
        else:
            i += 1

    wc = [max(1, int(w)) for w in word_counts]
    tot = float(sum(wc))
    cum = np.cumsum(wc)[:-1] / tot
    cuts = []
    for c in cum:
        want = t0 + float(c) * (t1 - t0)
        lo = (cuts[-1] + min_scene_dur) if cuts else min_scene_dur
        hi = total_dur - min_scene_dur
        cand = [g for g in gaps if lo <= g[0] <= hi]
        if cand:
            best = min(cand, key=lambda g: abs(g[0] - want) - 1.2 * g[1])
            cuts.append(float(best[0]))
        else:
            cuts.append(float(np.clip(want, lo, hi)))

    edges = [0.0] + cuts + [total_dur]
    durs = [round(float(b - a), 3) for a, b in zip(edges[:-1], edges[1:])]

    # Strict monotonicity & positive-duration check -> fallback to word-count timing if violated
    if any(d < min_scene_dur for d in durs) or any(edges[m] >= edges[m + 1] for m in range(len(edges) - 1)):
        print(
            "[WARN] حدود المشاهد من الوقفات غير منتظمة؛ تم الرجوع للتوزيع النسبي حسب عدد الكلمات / "
            "Non-monotonic or too-short pause boundaries; falling back to proportional word-count timing."
        )
        durs = _proportional_durs(wc, total_dur)

    return durs, float(total_dur)
