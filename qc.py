"""Readers Mix engine v2 — automated QC: format/color, loudness, first-frame, safe zones,
and browser layout/console checks."""
import json
import re
import subprocess
from pathlib import Path
import numpy as np


def probe(p):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(p)],
        capture_output=True, text=True, check=True,
    )
    d = json.loads(r.stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next(s for s in d["streams"] if s["codec_type"] == "audio")
    n, den = map(int, v["r_frame_rate"].split("/"))
    return dict(
        w=v["width"],
        h=v["height"],
        fps=n / den,
        vcodec=v["codec_name"],
        pix_fmt=v.get("pix_fmt", ""),
        color_range=v.get("color_range", ""),
        acodec=a["codec_name"],
        sr=int(a["sample_rate"]),
        dur=float(d["format"]["duration"]),
        size_mb=Path(p).stat().st_size / (1024 * 1024),
    )


def loudness(p):
    r = subprocess.run(
        ["ffmpeg", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    return (
        float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1)),
        float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1)),
    )


def frames(p, fps=5):
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(p), "-vf", f"fps={fps},scale=270:480,format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True,
    )
    # FFmpeg delivers exact byte-valued grayscale samples. Keep the compact
    # representation; widen only when doing signed subtraction.
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, 480, 270)


def evaluate_layout_qc(layout_data):
    """Evaluate browser console errors and sampled text bounding boxes."""
    res = []
    if not layout_data:
        res.append(("browser layout QC", "WARN", "no layout_qc.json available"))
        return res

    console_errs = layout_data.get("console_errors", [])
    res.append((
        "browser console clean",
        "PASS" if len(console_errs) == 0 else "FAIL",
        "0 errors" if not console_errs else f"{len(console_errs)} errors: {console_errs[0][:120]}",
    ))

    bad_strings = []
    out_of_canvas = []
    out_of_safe = []
    overlaps = []
    tiny_main_text = []
    missing_main_text = []
    empty_frames = []
    has_font_metrics = False
    has_coverage_metrics = False
    coverage_samples = []
    MAIN_TEXT_IDS = {"title", "headline", "hero_text", "stat", "cta"}

    for sample in layout_data.get("samples", []):
        t = sample.get("t", 0)
        boxes = sample.get("boxes", [])
        cov = sample.get("stage_coverage")
        if cov is not None:
            has_coverage_metrics = True
            try:
                coverage_samples.append((t, float(cov)))
                if float(cov) < 0.35:
                    empty_frames.append(f"t={t:.1f}s coverage={float(cov)*100:.1f}%")
            except (TypeError, ValueError):
                empty_frames.append(f"t={t:.1f}s invalid coverage")
        sample_has_main = False
        for b in boxes:
            txt = b.get("text", "")
            lbl = b.get("label") or b.get("id") or "?"
            if lbl in MAIN_TEXT_IDS:
                sample_has_main = True
                fs = b.get("fontSize")
                if fs is not None:
                    has_font_metrics = True
                    try:
                        if float(fs) < 48.0:
                            tiny_main_text.append(f"t={t:.1f}s {lbl}={float(fs):.0f}px")
                    except (TypeError, ValueError):
                        pass
            if not txt.strip() or "undefined" in txt or "NaN" in txt:
                bad_strings.append(f"t={t:.1f}s {lbl}={txt!r}")
            x, y, w, h = b["x"], b["y"], b["w"], b["h"]
            if x < -4 or y < -4 or x + w > 1084 or y + h > 1924:
                out_of_canvas.append(f"t={t:.1f}s {lbl} ({x:.0f},{y:.0f},{w:.0f}x{h:.0f})")
            # Safe zone: top >= 235, bottom <= 1565 (excluding end card which is centered)
            if y < 235 or y + h > 1565:
                out_of_safe.append(f"t={t:.1f}s {lbl} y={y:.0f}..{y+h:.0f}")
            # Right social icon zone check (only if intruding past x=1010 in y=950..1540)
            if x + w > 1015 and y < 1540 and y + h > 950:
                out_of_safe.append(f"t={t:.1f}s {lbl} right={x+w:.0f}")

        if (has_font_metrics or sample.get("stage_coverage") is not None) and not sample_has_main:
            missing_main_text.append(f"t={t:.1f}s no main text")
        # Pairwise overlap check on the same frame
        for i in range(len(boxes)):
            a = boxes[i]
            for j in range(i + 1, len(boxes)):
                b = boxes[j]
                ix0 = max(a["x"], b["x"])
                iy0 = max(a["y"], b["y"])
                ix1 = min(a["x"] + a["w"], b["x"] + b["w"])
                iy1 = min(a["y"] + a["h"], b["y"] + b["h"])
                if ix1 > ix0 and iy1 > iy0:
                    inter = (ix1 - ix0) * (iy1 - iy0)
                    min_area = max(1.0, min(a["w"] * a["h"], b["w"] * b["h"]))
                    if inter / min_area > 0.12:
                        overlaps.append(f"t={t:.1f}s {a.get('label') or a.get('id')}<->{b.get('label') or b.get('id')} ({inter/min_area*100:.0f}%)")

    res.append((
        "no undefined/NaN/empty text",
        "PASS" if not bad_strings else "FAIL",
        "clean" if not bad_strings else "; ".join(bad_strings[:3]),
    ))
    res.append((
        "text inside 1080x1920 canvas",
        "PASS" if not out_of_canvas else "FAIL",
        "all inside" if not out_of_canvas else "; ".join(out_of_canvas[:3]),
    ))
    res.append((
        "text inside safe area",
        "PASS" if not out_of_safe else "WARN",
        "all inside safe zone" if not out_of_safe else "; ".join(out_of_safe[:3]),
    ))
    res.append((
        "no overlapping text boxes",
        "PASS" if not overlaps else "FAIL",
        "0 overlaps" if not overlaps else "; ".join(overlaps[:3]),
    ))

    cap_bad = [s for s in out_of_safe if " caption " in s]
    if any((b.get("label") or b.get("id")) == "caption" for s in layout_data.get("samples", []) for b in s.get("boxes", [])):
        res.append((
            "captions inside safe area",
            "PASS" if not cap_bad else "FAIL",
            "all captions inside safe zone" if not cap_bad else "; ".join(cap_bad[:3]),
        ))

    strict_samples = [s for s in layout_data.get("samples", []) if isinstance(s.get("text_safety"), dict)]
    if strict_samples:
        violations = []
        for sample in strict_samples:
            safety = sample["text_safety"]
            top = float(safety.get("top", 312))
            for b in safety.get("boxes", []):
                x, y, w, h = b["x"], b["y"], b["w"], b["h"]
                if x < 60 or x + w > 1020 or y < top or y + h > 1565 or b.get("clipped"):
                    violations.append(
                        f"t={sample.get('t', 0):.1f}s {b.get('kind', 'text')} {b.get('text', '')!r} "
                        f"({x:.0f},{y:.0f})..({x+w:.0f},{y+h:.0f})" + (" clipped" if b.get("clipped") else "")
                    )
        res.append((
            "all text inside safe area",
            "FAIL" if violations else "PASS",
            f"{len(violations)} violation(s): " + "; ".join(violations[:4]) if violations
            else f"all visible text within x=60..1020, below top chrome, y<=1565 ({len(strict_samples)} samples)",
        ))

    # First-frame text check
    first = next((s for s in layout_data.get("samples", []) if s.get("t", 99) <= 0.05), None)
    has_f0_text = bool(first and first.get("boxes"))
    res.append((
        "first frame has visible hook text",
        "PASS" if has_f0_text else "FAIL",
        f"{len(first['boxes'])} text box(es) at t=0" if has_f0_text else "no text box at t=0",
    ))
    if has_font_metrics:
        res.append((
            "main text readable (>=48px)",
            "PASS" if not tiny_main_text else "FAIL",
            "all main text >= 48px" if not tiny_main_text else "; ".join(tiny_main_text[:3]),
        ))
    if has_font_metrics or has_coverage_metrics:
        res.append((
            "main text present on every scene",
            "PASS" if not missing_main_text else "FAIL",
            "all scenes have main text" if not missing_main_text else "; ".join(missing_main_text[:3]),
        ))
    if has_coverage_metrics:
        res.append((
            "frame visually filled",
            "PASS" if not empty_frames else "FAIL",
            ("stage coverage >= 35%%; minimum %.1f%%; first second %.1f%%" % (
                100*min((v for _,v in coverage_samples), default=0),
                100*min((v for t,v in coverage_samples if t<=1), default=0)))
            if not empty_frames else "; ".join(empty_frames[:3]),
        ))
    return res


def requested_duration_sec(cfg):
    """Best-effort target duration in seconds from config or writer duration label."""
    for key in ("target_duration_sec", "duration_sec"):
        try:
            val = float(cfg.get(key))
            if val > 0:
                return val
        except (TypeError, ValueError):
            pass
    label = str(cfg.get("duration") or cfg.get("duration_label") or "").strip().lower()
    mapping = {
        "short": 25.0, "قصير": 25.0, "25": 25.0, "30": 30.0,
        "medium": 40.0, "متوسط": 40.0, "40": 40.0,
        "long": 60.0, "طويل": 60.0, "60": 60.0, "90": 90.0,
    }
    if label in mapping:
        return mapping[label]
    try:
        val = float(label)
        if val > 0:
            return val
    except (TypeError, ValueError):
        pass
    return 40.0


def max_allowed_duration(cfg):
    """Allow the longer of 95s and 1.35x the requested duration."""
    return max(requested_duration_sec(cfg) * 1.35, 95.0)


def mp4_is_playable(path):
    """Return (ok, detail). A finished reel must have video and audio streams."""
    p = Path(path)
    if not p.exists() or p.stat().st_size < 1024:
        return False, "MP4 missing or too small"
    try:
        info = probe(p)
    except Exception as e:
        return False, f"MP4 probe failed: {e}"
    if info["w"] <= 0 or info["h"] <= 0 or info["dur"] <= 0.4:
        return False, "MP4 has no usable video duration"
    if not info.get("vcodec") or not info.get("acodec"):
        return False, "MP4 missing video or audio stream"
    return True, f'{info["w"]}x{info["h"]} {info["dur"]:.1f}s'


def warnings_from_results(res):
    return [{"check": n, "status": s, "detail": d} for n, s, d in res if s in ("FAIL", "WARN")]


def production_checks(frames_gray, cfg, layout_data=None, fps=5):
    """Concrete release blockers. Low detail alone is still advisory."""
    from director import quantities_supported
    from itertools import pairwise
    beats = (cfg.get("_v4_storyboard") or {}).get("beats", [])
    body = frames_gray[:max(1, int(cfg.get("endT", len(frames_gray)/fps)*fps))]
    blank, frozen = [], []
    still = 0
    for i, frame in enumerate(body):
        if frame.std() < 3:
            blank.append(i)
        if i:
            delta = np.abs(frame.astype(np.int16) - body[i-1].astype(np.int16)).mean()
            still = still + 1 if delta < .08 else 0
            if still == fps:
                frozen.append(i-fps)
    repeated = []
    for i, (a, b) in enumerate(pairwise(beats)):
        left, right = a.get("art_direction") or {}, b.get("art_direction") or {}
        for key in ("polarity", "layout", "transition", "camera_move"):
            if left.get(key) and left[key] == right.get(key):
                repeated.append((i, key))

    statements = [i for i,b in enumerate(beats) if (b.get("scene_design") or {}).get("kind") == "statement"]
    unsupported = []
    narration = " ".join(str(s.get("narr", "")) for s in cfg.get("scenes", []))
    if narration.strip():
        texts = [b.get("headline") for b in beats]
        texts.extend(c.get("text") for c in cfg.get("captions") or [])
        for sample in (layout_data or {}).get("samples", []):
            texts.extend(box.get("text") for box in sample.get("boxes", []))
        unsupported = [i for i, text in enumerate(texts)
                       if text and not quantities_supported(text, narration)]

    return [(name, "FAIL" if problems else "PASS", str(problems[:5]) if problems else "clear")
            for name, problems in (("blank frame samples", blank), ("frozen intervals", frozen),
                                   ("adjacent direction repeats", repeated),
                                   ("repeated statement walls", statements[1:]),
                                   ("unsupported on-screen quantities", unsupported))]


def photo_checks(cfg):
    owners, repeats = {}, []
    for index, beat in enumerate(cfg.get("_v4_storyboard", {}).get("beats", [])):
        scene = beat.get("scene_index", index)
        shots = set(beat.get("art_direction", {}).get("shot_assets", []))
        digests = {}
        for field in ("photo", "alternate_photo"):
            photo = beat.get(field) or {}
            if photo.get("id"):
                digests[photo["id"]] = photo.get("credit", {}).get("sha256") or photo["id"]
        for shot in shots or digests:
            digest = digests.get(shot, shot)
            previous = owners.setdefault(digest, scene)
            if previous != scene:
                repeats.append(f"{digest[:12]} in scenes {previous} and {scene}")
    checks = [("photo reuse across scenes", "FAIL" if repeats else "PASS",
               ", ".join(repeats) or "clear")] if owners else []
    if cfg.get("place_query") and cfg.get("_photo_requests", 0) >= 3:
        count = len(owners.keys() & cfg.get("_job_photos", {}).keys())
        checks.append(("distinct geographic photographs", "PASS" if count >= 3 else "FAIL",
                       f"{count} unique photos, minimum 3"))
    return checks


def release_blockers(results, factual=False):
    checks = {"photo reuse across scenes", "repeated statement walls", "blank frame samples", "frozen intervals", "adjacent direction repeats",
              "unsupported on-screen quantities", "all text inside safe area",
              "text inside 1080x1920 canvas", "captions inside safe area"}
    if factual:
        if not any(name == "frame visually filled" for name, _, _ in results):
            return ["missing frame coverage"]
        checks.update({"frame visually filled", "distinct geographic photographs"})
    return [name for name, status, _ in results if status == "FAIL" and name in checks]


def check(p, cfg, layout_data=None):
    info = probe(p)
    lufs, tp = loudness(p)
    fr = frames(p)
    res = []
    ok = lambda n, c, d: res.append((n, "PASS" if c else "FAIL", d))
    wn = lambda n, c, d: res.append((n, "PASS" if c else "WARN", d))

    res.extend(photo_checks(cfg))

    ok(
        "format",
        info["w"] == 1080 and info["h"] == 1920 and abs(info["fps"] - float(cfg.get("fps", 30))) < 0.2
        and info["vcodec"] == "h264" and info["acodec"] == "aac",
        f'{info["w"]}x{info["h"]} {info["fps"]:.0f}fps {info["vcodec"]}/{info["acodec"]} {info["sr"]}Hz {info["size_mb"]:.2f}MB',
    )
    ok(
        "color range (limited yuv420p)",
        info["pix_fmt"] == "yuv420p" and info["color_range"] != "pc",
        f'{info["pix_fmt"]} range={info["color_range"] or "tv"}',
    )
    max_dur = max_allowed_duration(cfg)
    ok(
        f"duration 5-{max_dur:.0f}s",
        5 <= info["dur"] <= max_dur,
        f'{info["dur"]:.1f}s (limit {max_dur:.1f}s)',
    )
    ok("loudness -15.5..-12.5 LUFS", -15.5 <= lufs <= -12.5, f"{lufs} LUFS")
    ok("true peak <= -1.5 dBTP", tp <= -1.5, f"{tp} dBTP")

    f0 = fr[0]
    ok("first frame has content", f0.std() > 8, f"frame0 std {f0.std():.1f}")
    # uint8 subtraction wraps (e.g. 0 - 255); signed int16 is exact for
    # decoded bytes. Preserve floating input for callers/tests that supply it.
    motion_frames = fr[:6].astype(np.int16) if fr.dtype == np.uint8 else fr[:6]
    mot = float(np.abs(np.diff(motion_frames, axis=0)).mean())
    ok("motion in first second", mot > 0.35, f"{mot:.2f}")

    body = fr[: max(1, int(cfg["endT"] * 5))]
    top = (body[:, :60, :] > 200).mean() * 100
    bot = (body[:, 388:, :] > 200).mean() * 100
    right = (body[:, 250:385, 245:] > 200).mean() * 100
    wn("top safe zone clear", top < 1.0, f"{top:.2f}% bright pixels")
    wn("bottom safe zone clear", bot < 1.5, f"{bot:.2f}% bright pixels")
    wn("right icon zone clear", right < 1.2, f"{right:.2f}% bright pixels")

    if layout_data is not None:
        res.extend(evaluate_layout_qc(layout_data))

    if cfg.get("template") == "pro":
        res.extend(production_checks(fr, cfg, layout_data))

    # Pixel-based advice supplements geometric browser checks, never blocks export.
    from visual_critic import inspect_visual_frames, advisory_checks
    beats = (cfg.get("_v4_storyboard") or {}).get("beats") or []
    res.extend(advisory_checks(inspect_visual_frames(fr, beats, fps=5)))

    from timeline_audit import check_timeline
    res.extend(check_timeline(cfg, info["dur"]))
    return info, lufs, tp, res


def has_failures(res):
    return any(status == "FAIL" for _, status, _ in res)
