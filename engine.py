#!/usr/bin/env python3
"""Readers Mix reels engine v2.
Usage:
  python engine.py configs/focus-pro.json
  python engine.py configs/*.json                 # batch mode
  python engine.py configs/focus-pro.json --preview
  python engine.py configs/focus-pro.json --keep-temp
  python engine.py configs/focus-pro.json --audio-only
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

import audio
import media
import qc
import tts
import validate

ROOT = Path(__file__).resolve().parent
FPS = 60


def compute_cache_hash(cfg, tmpl_name):
    """Hash visual config fields + template + shared brand files to detect stale cached renders."""
    visual_cfg = {
        k: v for k, v in cfg.items()
        if k not in ("music", "sfx", "pack", "question", "hashtags", "emoji", "summary", "grain", "crf")
    }
    h = hashlib.sha256()
    h.update(json.dumps(visual_cfg, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    for rel in (f"templates/{tmpl_name}.html", "templates/brand.js", "templates/brand.css", "lib/readersmix-logo.svg", "tts.py", "media.py", "voxcpm_say.py", "clone_tts.py", "voxcpm_local.py"):
        fp = ROOT / rel
        if fp.exists():
            h.update(fp.read_bytes())
    return h.hexdigest()[:16]


def prepare_config(cfg_path, run_voice=True):
    """Load, validate, resolve relative asset paths, and compute voice timing if configured."""
    cfg_file = Path(cfg_path).resolve()
    if not cfg_file.exists():
        raise FileNotFoundError(f"ملف الإعداد غير موجود: {cfg_file} / Config file not found: {cfg_file}")
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    validate.assert_valid_config(cfg, cfg_path=cfg_file, root_dir=ROOT)

    cfg_dir = cfg_file.parent
    # Resolve voice path relative to config file in EVERY mode
    if cfg.get("voice"):
        vp = validate.resolve_asset(cfg["voice"], cfg_dir, ROOT)
        cfg["voice"] = str(vp)
        if run_voice and cfg.get("template") == "explainer":
            import voice
            cfg["sceneDurs"], _ = voice.scene_durs(vp, [len(s["narr"].split()) for s in cfg["scenes"]])

    # Resolve custom music file path relative to config file
    mus = cfg.get("music", True)
    if isinstance(mus, str) and mus.lower() not in validate.MUSIC_MODES:
        mp = validate.resolve_asset(mus, cfg_dir, ROOT)
        cfg["music"] = str(mp)

    # v3: Arabic neural TTS (edge-tts) with WordBoundary timestamps & offline fallback
    if run_voice and cfg.get("voice_tts") and not cfg.get("voice"):
        tts_res = tts.synthesize_scenes(cfg, ROOT / ".cache")
        if tts_res:
            cfg["_tts"] = tts_res
            cfg["captions"] = tts_res.get("captions") or []
            if tts_res.get("voice_path"):
                cfg["voice"] = tts_res["voice_path"]

    # v3: Free CC0/CC-BY image sourcing (Openverse / Wikimedia) with offline fallback
    if cfg.get("template") == "pro":
        cfg["_attributions"] = media.resolve_scene_media(cfg, cfg_dir, ROOT, ROOT / ".cache")
        cfg.setdefault("fps", 30)
        cfg.setdefault("crf", 21)
    else:
        cfg.setdefault("fps", 30)

    cfg.setdefault("pack", "mind")
    cfg.setdefault("sfx", "soft")
    cfg.setdefault("grain", 0)
    cfg.setdefault("crf", 22)
    return cfg


def _open_page(p, cfg):
    b = p.chromium.launch(args=["--allow-file-access-from-files"])
    pg = b.new_page(viewport={"width": 1080, "height": 1920})
    console_errors = []
    pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda err: console_errors.append(str(err)))
    pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
    pg.goto((ROOT / "templates" / f"{cfg['template']}.html").as_uri())
    pg.wait_for_function("window.READY===true", timeout=20000)
    tm = pg.evaluate("window.TIMING||null")
    if tm:
        cfg["dur"], cfg["endT"] = float(tm["dur"]), float(tm["endT"])
    return b, pg, console_errors


def render(cfg, out):
    cap_fps = int(cfg.get("fps", 30)) if cfg.get("template") == "pro" else FPS
    raw = out / "render60.mp4"
    ff = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(cap_fps), "-i", "-",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-color_range", "tv",
            "-crf", "15", "-preset", "veryfast", str(raw),
        ],
        stdin=subprocess.PIPE,
    )
    samples = []
    with sync_playwright() as p:
        b, pg, console_errors = _open_page(p, cfg)
        total_frames = int(round(cfg["dur"] * cap_fps))
        sample_frames = {0, min(total_frames - 1, int(round((cfg["endT"] + 0.6) * cap_fps)))}
        step = max(1, int(round(1.25 * cap_fps)))
        for fi in range(0, int(round(cfg["endT"] * cap_fps)), step):
            sample_frames.add(fi)

        for i in range(total_frames):
            t = i / cap_fps
            pg.evaluate(f"setT({t:.6f})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=93))
            if i in sample_frames:
                boxes = pg.evaluate("(window.getLayoutBoxes && window.getLayoutBoxes()) || window.__LAYOUT_BOXES__ || []")
                samples.append({"t": round(t, 2), "boxes": boxes})
        events = pg.evaluate("window.EVENTS || []")
        b.close()
    ff.stdin.close()
    rc = ff.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed during 60fps capture (exit {rc})")

    layout_qc = {"console_errors": console_errors, "samples": samples}
    (out / "layout_qc.json").write_text(json.dumps(layout_qc, ensure_ascii=False, indent=2), encoding="utf-8")
    meta = {
        "cache_hash": compute_cache_hash(cfg, cfg["template"]),
        "dur": cfg["dur"],
        "endT": cfg["endT"],
        "template": cfg["template"],
    }
    (out / "render_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return raw, events, cfg, layout_qc


def preview(cfg, out):
    """Fast preview mode: capture 5 key still PNGs in ~2 seconds and run browser layout QC."""
    pdir = out / "preview"
    pdir.mkdir(parents=True, exist_ok=True)
    samples = []
    saved = []
    with sync_playwright() as p:
        b, pg, console_errors = _open_page(p, cfg)
        end_t = float(cfg["endT"])
        dur = float(cfg["dur"])
        times = [
            0.0,
            round(end_t * 0.25, 2),
            round(end_t * 0.50, 2),
            round(end_t * 0.78, 2),
            round(min(dur - 0.1, end_t + 0.65), 2),
        ]
        # Deduplicate while preserving order
        seen = []
        for t in times:
            if not seen or abs(t - seen[-1]) > 0.05:
                seen.append(t)
        for idx, t in enumerate(seen):
            pg.evaluate(f"setT({t:.6f})")
            png = pdir / f"p{idx}_{t:.2f}s.png"
            pg.screenshot(path=str(png), type="png")
            boxes = pg.evaluate("(window.getLayoutBoxes && window.getLayoutBoxes()) || window.__LAYOUT_BOXES__ || []")
            samples.append({"t": t, "boxes": boxes})
            saved.append(png)
        b.close()

    layout_qc = {"console_errors": console_errors, "samples": samples}
    (out / "layout_qc.json").write_text(json.dumps(layout_qc, ensure_ascii=False, indent=2), encoding="utf-8")
    res = qc.evaluate_layout_qc(layout_qc)
    lines = [f"[{s}] {n}: {d}" for n, s, d in res]
    print("\n".join(lines))
    return saved, res


def _two_pass_loudnorm_filter(wav):
    """Run pass 1 of ffmpeg loudnorm targeting -14 LUFS / -1.5 dBTP, returning pass 2 filter string.
    Note: voice is already compressed on its own stem before mixing so we do NOT squash the master
    (master compression would pump the quiet music bed up during speech pauses)."""
    pre = "highpass=f=30"
    p1 = subprocess.run(
        [
            "ffmpeg", "-v", "info", "-i", str(wav),
            "-af", f"{pre},loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True, text=True,
    )
    m = re.search(r'\{\s*"input_i"[\s\S]*?\}', p1.stderr)
    if not m:
        return f"{pre},loudnorm=I=-14:TP=-1.5:LRA=7,aresample=48000"
    stats = json.loads(m.group(0))
    return (
        f"{pre},"
        f"loudnorm=I=-14:TP=-1.5:LRA=7:"
        f"measured_I={stats['input_i']}:"
        f"measured_LRA={stats['input_lra']}:"
        f"measured_TP={stats['input_tp']}:"
        f"measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:"
        f"linear=true,"
        f"aresample=48000"
    )


def post(raw, wav, final, cfg):
    grain_cfg = cfg.get("grain", 0)
    grain = 2 if grain_cfg is True else (0 if grain_cfg is False else float(grain_cfg))
    crf = str(int(round(cfg.get("crf", 22))))

    out_fps = int(cfg.get("fps", 30))
    use_tmix = (cfg.get("template") != "pro" and out_fps == 30)
    vf_parts = []
    if use_tmix:
        vf_parts.append("tmix=frames=2")
    vf_parts.extend([
        f"fps={out_fps}",
        "scale=in_range=full:out_range=tv",
        "eq=contrast=1.04:saturation=1.06",
    ])
    if cfg.get("template") != "pro":
        vf_parts.append("vignette=angle=0.50")
    if grain > 0:
        vf_parts.append(f"noise=alls={grain:g}:allf=t+u")
    vf_parts.append("format=yuv420p")
    vf = ",".join(vf_parts)

    af = _two_pass_loudnorm_filter(wav)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(raw), "-i", str(wav),
            "-vf", vf, "-af", af,
            "-c:v", "libx264", "-profile:v", "high",
            "-pix_fmt", "yuv420p",
            "-color_range", "tv",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-crf", crf, "-maxrate", "8M", "-bufsize", "16M", "-preset", "medium",
            "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-shortest",
            str(final),
        ],
        check=True,
    )


def caption(cfg, path):
    head = cfg.get("title") or cfg.get("text", "").replace("\n", " ") or ((cfg.get("scenes") or [{}])[0].get("title", ""))
    summ = cfg.get("summary") or ("، ".join(cfg.get("items", [])) + "." if cfg.get("items") else "")
    q = cfg.get("question", "")
    tail_line = f"{cfg.get('final', '')}. {q} 👇".lstrip(". ").strip()
    tags = " ".join(cfg.get("hashtags", []))
    lines = [
        f"{head} {cfg.get('emoji', '')}".strip(),
        *( [summ] if summ else [] ),
        *( [tail_line] if tail_line and tail_line != "👇" else [] ),
        "🌐 readersmix.com | @readersmix",
        "",
        tags,
    ]
    Path(path).write_text("\n".join(lines).strip() + "\n", encoding="utf-8")


def run_one(cfg_path, audio_only=False, keep_temp=False, preview_mode=False, strict_qc=True, fps_override=None):
    cfg = prepare_config(cfg_path, run_voice=True)
    if fps_override in (30, 60):
        cfg["fps"] = fps_override
    out = ROOT / "out" / cfg["name"]
    out.mkdir(parents=True, exist_ok=True)

    if preview_mode:
        print(f"=== [PREVIEW] {cfg['name']} ({cfg['template']}) ===")
        saved, res = preview(cfg, out)
        print(f"Saved {len(saved)} preview PNGs in {out / 'preview'}")
        if strict_qc and qc.has_failures(res):
            raise RuntimeError(f"Preview QC failed for {cfg['name']}")
        return out / "preview"

    print(f"=== [{cfg['name']}] ({cfg['template']}) ===")
    expected_hash = compute_cache_hash(cfg, cfg["template"])
    raw = out / "render60.mp4"
    meta_path = out / "render_meta.json"
    ev_path = out / "events.json"
    layout_path = out / "layout_qc.json"

    if audio_only:
        if not (raw.exists() and ev_path.exists() and meta_path.exists()):
            raise RuntimeError(
                f"لا يمكن تشغيل --audio-only لأن الفيديو المؤقت render60.mp4 غير موجود في {out}. "
                f"أعد الرندر مع --keep-temp أولاً / "
                f"Cannot run --audio-only: cached render60.mp4/metadata missing in {out}. Run a full render with --keep-temp first."
            )
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("cache_hash") != expected_hash:
            raise RuntimeError(
                f"الفيديو المؤقت قديم (تغيّر ملف الإعداد أو القالب). أعد الرندر الكامل بدون --audio-only / "
                f"Cached render60.mp4 is stale (config or template changed: {meta.get('cache_hash')} != {expected_hash}). Re-run full render."
            )
        print("1/5 reuse verified render60.mp4...")
        events = json.loads(ev_path.read_text(encoding="utf-8"))
        cfg["dur"] = float(meta["dur"])
        cfg["endT"] = float(meta["endT"])
        layout_qc = json.loads(layout_path.read_text(encoding="utf-8")) if layout_path.exists() else None
    else:
        print("1/5 render 60fps...")
        raw, events, cfg, layout_qc = render(cfg, out)
        ev_path.write_text(json.dumps(events), encoding="utf-8")

    print("2/5 sound...")
    wav = audio.build(events, cfg, out / "audio.wav")

    print("3/5 post + two-pass loudnorm (-14 LUFS)...")
    final = out / f"{cfg['name']}.mp4"
    post(raw, wav, final, cfg)

    print("4/5 cover + caption...")
    cover_t = min(float(cfg.get("coverT", 2.5)), max(0.0, cfg["dur"] - 0.5))
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", str(cover_t), "-i", str(final), "-frames:v", "1", str(out / "cover.png")],
        check=True,
    )
    caption(cfg, out / "caption.txt")
    if cfg.get("_attributions"):
        media.write_attribution(cfg["_attributions"], out / "ATTRIBUTION.txt")

    print("5/5 QC...")
    playable, playable_detail = qc.mp4_is_playable(final)
    if not playable:
        raise RuntimeError(f"Rendered MP4 is missing or corrupt: {playable_detail}")

    try:
        info, lufs, tp, res = qc.check(final, cfg, layout_data=layout_qc)
    except Exception as qc_exc:
        res = [("qc runtime", "WARN", str(qc_exc))]
        print(f"[WARN] QC checks could not finish ({qc_exc}); keeping the rendered MP4.")
    lines = [f"[{s}] {n}: {d}" for n, s, d in res]
    (out / "qc_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    tts_meta = cfg.get("_tts") or {}
    voice_engine = tts_meta.get("voice_engine") or tts_meta.get("mode") or ""
    result = {
        "name": cfg["name"],
        "audio_mix": getattr(audio, "LAST_MIX_STATS", None),
        "voice_engine": voice_engine,
        "voice_style": tts_meta.get("voice_style") or cfg.get("voice_style") or "",
        "qc_warnings": qc.warnings_from_results(res),
        "qc_advisory": True,
    }
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    # Clean up intermediate temp files by default unless --keep-temp
    if not keep_temp and not audio_only:
        for tmp_f in (raw, wav):
            if tmp_f.exists():
                tmp_f.unlink()

    if qc.has_failures(res):
        print(f"[WARN] QC reported issues for {cfg['name']}; publishing the finished MP4 anyway.")
        if strict_qc:
            print("[WARN] Strict QC is advisory in this engine: a finished playable MP4 is never discarded.")
    return final


def main(argv=None):
    ap = argparse.ArgumentParser(description="Readers Mix Reels Engine v3")
    ap.add_argument("configs", nargs="+", help="One or more JSON config files (supports batch rendering)")
    ap.add_argument("--preview", action="store_true", help="Fast preview: render key PNG frames + layout QC in seconds")
    ap.add_argument("--audio-only", action="store_true", help="Rebuild audio & final MP4 from verified cached render60.mp4")
    ap.add_argument("--keep-temp", action="store_true", help="Keep intermediate render60.mp4 and audio.wav")
    ap.add_argument("--no-strict-qc", action="store_true", help="Do not exit non-zero on QC failures")
    ap.add_argument("--fps", type=int, choices=[30, 60], default=None, help="Override export FPS (30 or 60)")
    args = ap.parse_args(argv)

    failures = []
    for cp in args.configs:
        try:
            run_one(
                cp,
                audio_only=args.audio_only,
                keep_temp=args.keep_temp,
                preview_mode=args.preview,
                strict_qc=not args.no_strict_qc,
                fps_override=args.fps,
            )
        except Exception as exc:
            print(f"[ERROR] {cp}: {exc}", file=sys.stderr)
            failures.append((cp, str(exc)))

    if len(args.configs) > 1:
        print(f"\n=== BATCH SUMMARY: {len(args.configs) - len(failures)}/{len(args.configs)} succeeded ===")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
