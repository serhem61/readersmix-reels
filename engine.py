#!/usr/bin/env python3
"""Readers Mix reels engine v5 (fast parallel renderer + natural Arabic voice).
Usage:
  python engine.py configs/focus-pro.json
  python engine.py configs/*.json                 # batch mode
  python engine.py configs/focus-pro.json --preview
  python engine.py configs/focus-pro.json --keep-temp
  python engine.py configs/focus-pro.json --audio-only
  python engine.py configs/focus-pro.json --workers 4
"""
import argparse
import base64
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

import audio
import media
import scene_engine
import styles
import qc
import caption_pack
import tts
import validate

ROOT = Path(__file__).resolve().parent
FPS = 60


def default_render_workers():
    env_w = (os.environ.get("RMR_RENDER_WORKERS") or "").strip()
    if env_w.isdigit() and int(env_w) >= 1:
        return int(env_w)
    cpus = os.cpu_count() or 2
    return max(1, min(cpus, 6))


def compute_cache_hash(cfg, tmpl_name):
    """Hash visual config fields + template + shared brand files to detect stale cached renders."""
    visual_cfg = {
        k: v for k, v in cfg.items()
        if k not in ("_render_cues", "music", "sfx", "pack", "question", "hashtags", "emoji", "summary", "grain", "crf")
    }
    h = hashlib.sha256()
    h.update(json.dumps(visual_cfg, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    for rel in (
        f"templates/{tmpl_name}.html", "templates/brand.js", "templates/brand.css", "templates/anim_engine.js", "templates/v4_metaphors.js", "templates/v4_world.js", "templates/v4_world.css", "director.py", "templates/tabler_assets.js", "templates/scene_composer.js", "templates/collage.js", "assets/collage/motion/zoomIn.css", "assets/collage/motion/rotateInDownLeft.css", "collage.py", "assets/collage/catalog.json", "templates/geo_assets.js", "visual_preflight.py", "creative_brain.py", "smart_director.py", "timeline_audit.py", "assets/natural-earth/source.json", "creative_skills.py", "creative_skills.json", "assets/tabler/pack.json",
        "editorial_scene.py", "templates/editorial_scene.js", "templates/editorial_illustrations.js", "templates/editorial_scene.css",
        "lib/readersmix-logo.svg", "templates/mascot.js", "scene_engine.py", "styles.py", "tts.py", "gemini_tts.py", "media.py",
        "voxcpm_say.py", "clone_tts.py", "voxcpm_local.py",
    ):
        fp = ROOT / rel
        if fp.exists():
            h.update(fp.read_bytes())
    return h.hexdigest()[:16]


def prepare_config(cfg_path, run_voice=True):
    """Load and validate configuration, resolve audio assets, and synthesize narration."""
    cfg_file = Path(cfg_path).resolve()
    if not cfg_file.exists():
        raise FileNotFoundError(f"ملف الإعداد غير موجود: {cfg_file} / Config file not found: {cfg_file}")
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    validate.assert_valid_config(cfg, cfg_path=cfg_file, root_dir=ROOT)
    if cfg.get("template") == "pro":
        from writer import review_language
        review_language(cfg)
        st = styles.resolve_style_runtime(cfg, cache_root=ROOT / ".cache", root_dir=ROOT)
        if isinstance(cfg.get("music"), str) and cfg["music"].strip().lower() == "auto":
            cfg["music"] = st.get("suggested_music", "cinematic")

    cfg_dir = cfg_file.parent
    if cfg.get("voice"):
        vp = validate.resolve_asset(cfg["voice"], cfg_dir, ROOT)
        cfg["voice"] = str(vp)
        if run_voice and cfg.get("template") == "explainer":
            import voice
            cfg["sceneDurs"], _ = voice.scene_durs(vp, [len(s["narr"].split()) for s in cfg["scenes"]])

    mus = cfg.get("music", True)
    if isinstance(mus, str) and mus.lower() not in validate.MUSIC_MODES:
        mp = validate.resolve_asset(mus, cfg_dir, ROOT)
        cfg["music"] = str(mp)

    need_tts = bool(run_voice and cfg.get("voice_tts") and not cfg.get("voice"))
    # The pro storyboard selects verified local pieces after narration timing.
    if need_tts:
        tts_res = tts.synthesize_scenes(cfg, ROOT / ".cache")
        if tts_res:
            from timeline_audit import timeline_words
            cfg["_tts"] = {**tts_res, "words": timeline_words(tts_res)}
            cfg["captions"] = tts_res.get("captions") or []
            if tts_res.get("voice_path"):
                cfg["voice"] = tts_res["voice_path"]

    # Narration presence guard: a reel that asks for TTS must end up with real, audible narration.
    # (Legacy templates without voice_tts and without a voice file stay music-only by design.)
    if need_tts or (cfg.get("voice_tts") and cfg.get("voice")):
        problem = tts.voice_file_problem(cfg.get("voice"))
        if problem:
            raise tts.NarrationError(
                "فشل توليد التعليق الصوتي: لا يوجد سرد صوتي صالح لهذا الفيديو (" + problem + "). "
                "لم يتم نشر فيديو بدون صوت. / Narration missing: " + problem + ". "
                "Refusing to publish a reel without narration."
            )

    if cfg.get("template") == "pro":
        scene_engine.sync_scene_timings(cfg)
        cfg.setdefault("fps", 30)
        cfg.setdefault("crf", 23)
        if cfg.get("voice") and not cfg.get("_voice_env"):
            cfg["_voice_env"] = audio.compute_voice_envelope(cfg["voice"], fps=int(cfg.get("fps") or 30))
    else:
        cfg.setdefault("fps", 30)

    cfg.setdefault("pack", "mind")
    cfg.setdefault("sfx", "soft")
    cfg.setdefault("grain", 0)
    cfg.setdefault("crf", 23)
    return cfg


def _open_page(p, cfg, *, streaming=False):
    b = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
    pg = b.new_page(viewport={"width": 1080, "height": 1920})
    console_errors = []
    pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda err: console_errors.append(str(err)))
    import collage
    view = cfg
    if cfg["template"] == "pro":
        if streaming:
            # Names from the storyboard are resolved only by the verified catalog.
            pg.expose_function("loadPaperAssets", collage.payload_for_keys)
        view = {**cfg, "_pieces": {} if streaming else collage.payload(cfg)}
    pg.add_init_script("window.CFG=" + json.dumps(view, ensure_ascii=False))
    pg.goto((ROOT / "templates" / f"{cfg['template']}.html").as_uri())
    pg.wait_for_function("window.READY===true", timeout=20000)
    tm = pg.evaluate("window.TIMING||null")
    if tm:
        cfg["dur"], cfg["endT"] = float(tm["dur"]), float(tm["endT"])
    return b, pg, console_errors


def _probe_timing_and_events(cfg):
    """Quickly load template once to read exact window.TIMING and window.EVENTS before parallel split."""
    with sync_playwright() as p:
        b, pg, console_errors = _open_page(p, cfg, streaming=True)
        events = pg.evaluate("window.EVENTS || []")
        dur, end_t = float(cfg["dur"]), float(cfg["endT"])
        b.close()
    return dur, end_t, events, console_errors


# Bound pending 1080p frames per worker, including the final encode in post().
X264_LIMITS = ("-threads", "2", "-x264-params", "rc-lookahead=10:aq-strength=0.28:psy=0:qcomp=0.39")


def _ffmpeg_chunk_cmd(cap_fps, out_path, final_encode=False, crf=23):
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(cap_fps), "-i", "-",
    ]
    if final_encode:
        cmd.extend([
            "-vf", "scale=in_range=full:out_range=tv,eq=contrast=1.04:saturation=1.06,format=yuv420p",
            "-c:v", "libx264", "-profile:v", "high",
            "-pix_fmt", "yuv420p",
            "-color_range", "tv",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-crf", str(int(round(crf))), "-maxrate", "6M", "-bufsize", "12M",
            "-preset", "medium", *X264_LIMITS,
            "-g", str(cap_fps * 2),
        ])
    else:
        cmd.extend([
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-color_range", "tv",
            "-crf", "15", "-preset", "veryfast",
        ])
    cmd.append(str(out_path))
    return cmd


def _capture_frame(pg, cdp, ff, t, profile):
    """Measure serial wall times without changing the rendering or codec."""
    a = time.perf_counter()
    pg.evaluate("t => window.seekForCapture ? seekForCapture(t) : setT(t)", round(t, 6))
    b = time.perf_counter()
    shot = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 92})
    c = time.perf_counter()
    ff.stdin.write(base64.b64decode(shot["data"]))
    e = time.perf_counter()
    profile["seek_s"] += b-a
    profile["capture_s"] += c-b
    profile["pipe_s"] += e-c
    profile["frames"] += 1


def _new_capture_profile():
    return {"frames":0,"seek_s":0.0,"capture_s":0.0,"pipe_s":0.0}


def _render_chunk_worker(task):
    """Top-level worker: render [start_f, end_f) in its own Chromium via fast CDP capture -> ffmpeg."""
    cfg = task["cfg"]
    start_f = task["start_f"]
    end_f = task["end_f"]
    cap_fps = task["cap_fps"]
    sample_set = set(task["sample_frames"])
    chunk_path = Path(task["chunk_path"])
    final_encode = task["final_encode"]
    crf = task["crf"]

    ff = subprocess.Popen(
        _ffmpeg_chunk_cmd(cap_fps, chunk_path, final_encode=final_encode, crf=crf),
        stdin=subprocess.PIPE,
    )
    samples = []
    console_errors = []
    events = None
    profile = _new_capture_profile()
    try:
        with sync_playwright() as p:
            b, pg, console_errors = _open_page(p, cfg, streaming=True)
            cdp = pg.context.new_cdp_session(pg)
            for i in range(start_f, end_f):
                t = i / cap_fps
                _capture_frame(pg, cdp, ff, t, profile)
                if i in sample_set:
                    boxes = pg.evaluate("(window.getLayoutBoxes && window.getLayoutBoxes()) || window.__LAYOUT_BOXES__ || []")
                    cov = pg.evaluate("(window.getStageCoverage && window.getStageCoverage()) ?? null")
                    samples.append({"t": round(t, 2), "boxes": boxes, "stage_coverage": cov, "text_safety": (pg.evaluate("window.getTextSafetyBoxes ? window.getTextSafetyBoxes() : null"))})
            if task.get("collect_events"):
                events = pg.evaluate("window.EVENTS || []")
            b.close()
    finally:
        if ff.stdin:
            try:
                ff.stdin.close()
            except Exception:
                pass
        rc = ff.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg chunk worker failed for frames [{start_f}, {end_f}) (exit {rc})")
    return {
        "chunk_path": str(chunk_path),
        "samples": samples,
        "console_errors": console_errors,
        "events": events,
        "capture_profile": profile,
    }


def _can_direct_final_encode(cfg):
    grain_cfg = cfg.get("grain", 0)
    grain = 2 if grain_cfg is True else (0 if grain_cfg is False else float(grain_cfg))
    return cfg.get("template") == "pro" and grain == 0


def render(cfg, out, workers=None):
    cap_fps = int(cfg.get("fps", 30)) if cfg.get("template") == "pro" else FPS
    raw = out / "render60.mp4"
    direct_final = _can_direct_final_encode(cfg)
    crf = int(round(cfg.get("crf", 23)))
    n_workers = max(1, int(workers if workers is not None else default_render_workers()))
    profile = _new_capture_profile()
    capture_started = time.perf_counter()
    effective_workers = 1

    if n_workers == 1:
        # Single-process fast CDP path (no extra probe needed)
        samples = []
        ff = subprocess.Popen(
            _ffmpeg_chunk_cmd(cap_fps, raw, final_encode=direct_final, crf=crf),
            stdin=subprocess.PIPE,
        )
        with sync_playwright() as p:
            b, pg, console_errors = _open_page(p, cfg, streaming=True)
            cdp = pg.context.new_cdp_session(pg)
            total_frames = int(round(cfg["dur"] * cap_fps))
            sample_frames = {0, min(total_frames - 1, int(round((cfg["endT"] + 0.6) * cap_fps)))}
            step = max(1, int(round(0.5 * cap_fps)))
            for fi in range(0, int(round(cfg["endT"] * cap_fps)), step):
                sample_frames.add(fi)
            if cfg.get("template") == "pro":
                # Include the closing CTA and the final frame in the v3 safe-area checks.
                sample_frames.update(range(0, total_frames, step))
                sample_frames.add(total_frames - 1)

            for i in range(total_frames):
                t = i / cap_fps
                _capture_frame(pg, cdp, ff, t, profile)
                if i in sample_frames:
                    boxes = pg.evaluate("(window.getLayoutBoxes && window.getLayoutBoxes()) || window.__LAYOUT_BOXES__ || []")
                    cov = pg.evaluate("(window.getStageCoverage && window.getStageCoverage()) ?? null")
                    samples.append({"t": round(t, 2), "boxes": boxes, "stage_coverage": cov, "text_safety": (pg.evaluate("window.getTextSafetyBoxes ? window.getTextSafetyBoxes() : null"))})
            events = pg.evaluate("window.EVENTS || []")
            b.close()
        ff.stdin.close()
        rc = ff.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg failed during capture (exit {rc})")
    else:
        # Multi-process parallel frame capture across CPU cores
        dur, end_t, events, probe_errs = _probe_timing_and_events(cfg)
        cfg["dur"], cfg["endT"] = dur, end_t
        total_frames = max(1, int(round(dur * cap_fps)))
        eff_workers = min(n_workers, max(1, total_frames // 45))
        effective_workers = eff_workers

        sample_frames = {0, min(total_frames - 1, int(round((end_t + 0.6) * cap_fps)))}
        step = max(1, int(round(0.5 * cap_fps)))
        for fi in range(0, int(round(end_t * cap_fps)), step):
            sample_frames.add(fi)
        if cfg.get("template") == "pro":
            # Include the closing CTA and the final frame in the v3 safe-area checks.
            sample_frames.update(range(0, total_frames, step))
            sample_frames.add(total_frames - 1)

        tasks = []
        base_chunk = total_frames // eff_workers
        rem = total_frames % eff_workers
        cur = 0
        for w_idx in range(eff_workers):
            cnt = base_chunk + (1 if w_idx < rem else 0)
            s_f, e_f = cur, cur + cnt
            cur = e_f
            tasks.append({
                "cfg": cfg,
                "start_f": s_f,
                "end_f": e_f,
                "cap_fps": cap_fps,
                "sample_frames": sorted(f for f in sample_frames if s_f <= f < e_f),
                "chunk_path": str(out / f"_chunk_{w_idx:02d}.mp4"),
                "final_encode": direct_final,
                "crf": crf,
                "collect_events": False,
            })

        with ProcessPoolExecutor(max_workers=eff_workers) as pool:
            worker_results = list(pool.map(_render_chunk_worker, tasks))

        samples = []
        console_errors = list(probe_errs)
        chunk_paths = []
        for wr in worker_results:
            samples.extend(wr["samples"])
            console_errors.extend(wr["console_errors"])
            chunk_paths.append(Path(wr["chunk_path"]))
            for key,value in wr.get("capture_profile",{}).items():
                profile[key] += value
        samples.sort(key=lambda x: x["t"])

        if len(chunk_paths) == 1:
            chunk_paths[0].replace(raw)
        else:
            list_file = out / "_chunks.txt"
            list_file.write_text(
                "\n".join(f"file '{p.name}'" for p in chunk_paths) + "\n",
                encoding="utf-8",
            )
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-f", "concat", "-safe", "0", "-i", str(list_file),
                    "-c", "copy", str(raw),
                ],
                check=True,
            )
            list_file.unlink(missing_ok=True)
            for p in chunk_paths:
                p.unlink(missing_ok=True)

    # Worker sums are CPU/process wall time, not additive pipeline wall time.
    profile.update(wall_s=time.perf_counter()-capture_started,workers=effective_workers)
    layout_qc = {"console_errors": console_errors, "samples": samples, "capture_profile": profile}
    (out / "layout_qc.json").write_text(json.dumps(layout_qc, ensure_ascii=False, indent=2), encoding="utf-8")
    meta = {
        "cache_hash": compute_cache_hash(cfg, cfg["template"]),
        "compact_beats": [i for i, b in enumerate((cfg.get("_v4_storyboard") or {}).get("beats") or [])
                          if b.get("visual_fit") == "compact"],
        "focus_scenes": [i for i,s in enumerate(cfg.get("scenes") or []) if s.get("_canvas_fit")=="focus"],
        "dur": cfg["dur"],
        "endT": cfg["endT"],
        "template": cfg["template"],
        "final_encoded": bool(direct_final),
        "final_crf": crf,
        "final_vbv": "6M/12M",
        "final_fps": cap_fps,
        "final_grain": 0.0 if direct_final else float(cfg.get("grain", 0) or 0),
    }
    (out / "render_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    cfg["_render_cues"] = events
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
        seen = []
        for t in times:
            if not seen or abs(t - seen[-1]) > 0.05:
                seen.append(t)
        for idx, t in enumerate(seen):
            pg.evaluate(f"setT({t:.6f})")
            png = pdir / f"p{idx}_{t:.2f}s.png"
            pg.screenshot(path=str(png), type="png")
            boxes = pg.evaluate("(window.getLayoutBoxes && window.getLayoutBoxes()) || window.__LAYOUT_BOXES__ || []")
            samples.append({"t": t, "boxes": boxes, "stage_coverage": pg.evaluate("window.getStageCoverage ? window.getStageCoverage() : null"), "text_safety": pg.evaluate("window.getTextSafetyBoxes ? window.getTextSafetyBoxes() : null")})
            saved.append(png)
        b.close()

    layout_qc = {"console_errors": console_errors, "samples": samples}
    (out / "layout_qc.json").write_text(json.dumps(layout_qc, ensure_ascii=False, indent=2), encoding="utf-8")
    res = qc.evaluate_layout_qc(layout_qc)
    lines = [f"[{s}] {n}: {d}" for n, s, d in res]
    print("\n".join(lines))
    return saved, res


def _two_pass_loudnorm_filter(wav):
    """Run pass 1 of ffmpeg loudnorm targeting -14 LUFS / -1.5 dBTP, returning pass 2 filter string."""
    # Measure the same channel layout that the AAC encoder receives in pass two.
    pre = "aformat=channel_layouts=stereo,highpass=f=30"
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
    crf_int = int(round(cfg.get("crf", 23)))
    crf = str(crf_int)
    out_fps = int(cfg.get("fps", 30))

    # Leave headroom for intersample peaks introduced by the final AAC encode.
    af = _two_pass_loudnorm_filter(wav) + ",alimiter=limit=0.807:level=false:latency=true"

    # Fast path: skip video re-encode when render() already produced final BT.709 H.264 stream
    meta_path = Path(raw).parent / "render_meta.json"
    can_copy_video = False
    if meta_path.exists() and cfg.get("template") == "pro" and grain == 0:
        try:
            rmeta = json.loads(meta_path.read_text(encoding="utf-8"))
            can_copy_video = (
                bool(rmeta.get("final_encoded"))
                and rmeta.get("final_vbv") == "6M/12M"
                and int(rmeta.get("final_crf", -1)) == crf_int
                and int(rmeta.get("final_fps", -1)) == out_fps
            )
        except Exception:
            can_copy_video = False

    if can_copy_video:
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(raw), "-i", str(wav),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy",
                "-af", af,
                "-movflags", "+faststart",
                "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-shortest",
                str(final),
            ],
            check=True,
        )
        return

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

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(raw), "-i", str(wav),
            "-vf", vf, "-af", af,
            "-c:v", "libx264", "-profile:v", "high",
            "-pix_fmt", "yuv420p",
            "-color_range", "tv",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-crf", crf, "-maxrate", "6M", "-bufsize", "12M", "-preset", "medium", *X264_LIMITS,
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


def repair_audio_qc(final, wav, cfg, layout_qc, baseline):
    """One local audio-only repair; preserve the original unless QC improves.

    Never regenerate speech, change video frames, or weaken a QC threshold.
    Layout, content, duration and codec failures need different repair strategies.
    """
    report = {"attempted": False, "accepted": False, "reason": "not_applicable"}
    targets = {"loudness -15.5..-12.5 LUFS", "true peak <= -1.0 dBTP", "true peak <= -1.5 dBTP"}
    failed = {name for name, status, _ in baseline if status == "FAIL"}
    if not failed.intersection(targets) or not Path(wav).is_file():
        return baseline, report
    if failed.difference(targets):
        report["reason"] = "non_audio_failures_present"
        return baseline, report

    report["attempted"] = True
    candidate = Path(final).with_name(Path(final).stem + ".qc-repair.mp4")
    try:
        # Start from the original uncompressed mix, not the AAC output.
        af = "highpass=f=30,loudnorm=I=-14:TP=-2:LRA=7,aresample=48000,alimiter=limit=0.80:level=false:latency=true"
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", str(final), "-i", str(wav),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
            "-af", af, "-c:a", "aac", "-b:a", "192k", "-ac", "2",
            "-movflags", "+faststart", "-shortest", str(candidate),
        ], check=True, timeout=120)
        playable, _ = qc.mp4_is_playable(candidate)
        if not playable:
            report["reason"] = "candidate_unplayable"
            return baseline, report
        info, _, _, repaired = qc.check(candidate, cfg, layout_data=layout_qc)
        original_info = qc.probe(final)
        if abs(info["dur"] - original_info["dur"]) > 1 / float(cfg.get("fps", 30)) + 0.002:
            report["reason"] = "duration_changed"
            return baseline, report
        # Do not accept a missing check, new warning or new failure.
        rank = {"PASS": 0, "WARN": 1, "FAIL": 2}
        before = {n: rank[s] for n, s, _ in baseline}
        after = {n: rank[s] for n, s, _ in repaired}
        if (before.keys() != after.keys()
                or any(after[n] > before[n] for n in before)
                or not any(after[n] < before[n] for n in failed)):
            report["reason"] = "no_verified_improvement"
            return baseline, report
        os.replace(candidate, final)
        report.update(accepted=True, reason="verified_improvement")
        return repaired, report
    except Exception as exc:
        report["reason"] = "repair_error"
        print(f"[WARN] Audio QC repair failed: {type(exc).__name__}; preserving original.")
        return baseline, report
    finally:
        try:
            candidate.unlink(missing_ok=True)
        except OSError:
            pass


def export_timeline(cfg, out):
    """Publish the final planning decisions without embedding source media paths."""
    import production_model
    public = dict(cfg)
    public["voice"] = (cfg.get("_tts") or {}).get("voice_engine") or (
        "local" if cfg.get("voice") else "")
    if isinstance(cfg.get("music"), str) and cfg["music"].lower() not in validate.MUSIC_MODES:
        public["music"] = "local"
    project = production_model.from_reel_config(public)
    errors = production_model.validate_project(project)
    if errors:
        raise ValueError("Invalid timeline: " + errors[0])
    path = project.save(out / "timeline_v2.json")
    # render.yml creates dist_out with exist_ok and uploads its entire contents.
    if os.getenv("GITHUB_ACTIONS") == "true" and os.getenv("JOB_ID") and os.getenv("REEL_NAME") == cfg.get("name"):
        project.save(ROOT / "dist_out" / path.name)
    return path


def run_one(cfg_path, audio_only=False, keep_temp=False, preview_mode=False, strict_qc=True, fps_override=None, workers=None):
    started = time.monotonic()
    cfg = prepare_config(cfg_path, run_voice=True)
    timings = {"prepare": round(time.monotonic() - started, 3)}
    phase = time.monotonic()
    if fps_override in (30, 60):
        cfg["fps"] = fps_override
    out = ROOT / "out" / cfg["name"]
    out.mkdir(parents=True, exist_ok=True)

    if cfg["template"] == "pro":
        media.plan_photographs(cfg, out / ".photos")
    if preview_mode:
        print(f"=== [PREVIEW] {cfg['name']} ({cfg['template']}) ===")
        from visual_preflight import preflight
        preflight(cfg, _open_page, sync_playwright)
        saved, res = preview(cfg, out)
        print(f"Saved {len(saved)} preview PNGs in {out / 'preview'}")
        if strict_qc and qc.has_failures(res):
            raise RuntimeError(f"Preview QC failed for {cfg['name']}")
        return out / "preview"

    print(f"=== [{cfg['name']}] ({cfg['template']}) ===")
    from visual_preflight import preflight
    experience_path = ROOT / ".cache" / "creative_experience.sqlite3"
    try:
        from creative_experience import summarize_experience
        experience = summarize_experience(experience_path)
    except Exception:
        experience = {}
    # Audio-only cache compatibility must not depend on changing experience.
    fit_report = []
    if audio_only:
        # Restore the verified render's exact visual variant rather than making
        # new decisions from a ledger that may have changed since rendering.
        cached_meta = out / "render_meta.json"
        if cached_meta.is_file():
            stored = json.loads(cached_meta.read_text(encoding="utf-8"))
            beats = (cfg.get("_v4_storyboard") or {}).get("beats") or []
            from visual_preflight import TARGETS
            for i in stored.get("compact_beats", []):
                if type(i) is int and 0 <= i < len(beats):
                    b = beats[i]
                    if not b.get("is_cta") and (b.get("composition_id") or b.get("metaphor")) in TARGETS:
                        b["visual_fit"] = "compact"
            from visual_preflight import eligible_canvas
            scenes=cfg.get("scenes") or []
            for i in stored.get("focus_scenes",[]):
                if type(i) is int and 0<=i<len(scenes) and eligible_canvas(scenes[i]):
                    scenes[i]["_canvas_fit"]="focus"
    else:
        fit_report = preflight(cfg, _open_page, sync_playwright, experience=experience)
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
        cfg["_render_cues"] = events
        cfg["dur"] = float(meta["dur"])
        cfg["endT"] = float(meta["endT"])
        layout_qc = json.loads(layout_path.read_text(encoding="utf-8")) if layout_path.exists() else None
    else:
        eff_w = workers if workers is not None else default_render_workers()
        print(f"1/5 render ({cfg.get('fps', 30)}fps, {eff_w} workers)...")
        raw, events, cfg, layout_qc = render(cfg, out, workers=eff_w)
        ev_path.write_text(json.dumps(events), encoding="utf-8")

    export_timeline(cfg, out)
    timings["render"] = round(time.monotonic() - phase, 3)
    phase = time.monotonic()
    print("2/5 sound...")
    wav = audio.build(events, cfg, out / "audio.wav")

    timings["audio"] = round(time.monotonic() - phase, 3)
    phase = time.monotonic()
    print("3/5 post + two-pass loudnorm (-14 LUFS)...")
    final = out / f"{cfg['name']}.mp4"
    post(raw, wav, final, cfg)

    timings["post"] = round(time.monotonic() - phase, 3)
    phase = time.monotonic()
    print("4/5 cover + caption...")
    cover_t = min(float(cfg.get("coverT", 2.5)), max(0.0, cfg["dur"] - 0.5))
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", str(cover_t), "-i", str(final), "-frames:v", "1", str(out / "cover.png")],
        check=True,
    )
    publish = caption_pack.write_pack_for_config(cfg, out / "caption.txt")
    print(f"   publishing pack: {publish.get('publish_source')} — {publish.get('publish_title')}")
    if cfg.get("_attributions"):
        media.write_attribution(cfg["_attributions"], out / "ATTRIBUTION.txt")

    timings["publish_pack_and_cover"] = round(time.monotonic() - phase, 3)
    phase = time.monotonic()
    print("5/5 QC...")
    playable, playable_detail = qc.mp4_is_playable(final)
    if not playable:
        raise RuntimeError(f"Rendered MP4 is missing or corrupt: {playable_detail}")

    try:
        info, lufs, tp, res = qc.check(final, cfg, layout_data=layout_qc)
    except Exception as qc_exc:
        res = [("qc runtime", "WARN", str(qc_exc))]
        print(f"[WARN] QC checks could not finish ({qc_exc}); keeping the rendered MP4.")
    res, repair_report = repair_audio_qc(final, wav, cfg, layout_qc, res)
    lines = [f"[{s}] {n}: {d}" for n, s, d in res]
    (out / "qc_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    timings["qc"] = round(time.monotonic() - phase, 3)
    timings["total"] = round(time.monotonic() - started, 3)
    print("Stage timings (seconds):", json.dumps(timings, sort_keys=True))
    tts_meta = cfg.get("_tts") or {}
    voice_engine = tts_meta.get("voice_engine") or tts_meta.get("mode") or ""
    # Experience is advisory. Storage failure cannot prevent a valid export.
    try:
        from creative_experience import record_experience
        record_experience(experience_path,
                          expected_hash + ":" + cfg["name"], fit_report)
    except Exception as exc:
        print(f"[WARN] Creative experience ledger unavailable: {type(exc).__name__}")
    from creative_brain import factual_topic
    blockers = qc.release_blockers(res, factual=factual_topic(cfg))
    result = {
        "visual_fit_report": fit_report,
        "name": cfg["name"],
        "audio_mix": getattr(audio, "LAST_MIX_STATS", None),
        "stage_timings_s": timings,
        "voice_engine": voice_engine,
        "voice_style": tts_meta.get("voice_style") or cfg.get("voice_style") or "",
        "qc_warnings": qc.warnings_from_results(res),
        "qc_advisory": not blockers,
        "visual_blockers": blockers,
        "qc_repair": repair_report,
    }
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    if blockers:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print("::error title=Visual release checks::" + ", ".join(blockers))
        # Retain the MP4 and evidence for inspection. Do not loop or upload it.
        raise RuntimeError("Visual release checks failed: " + ", ".join(blockers))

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
    ap = argparse.ArgumentParser(description="Readers Mix Reels Engine v5")
    ap.add_argument("configs", nargs="+", help="One or more JSON config files (supports batch rendering)")
    ap.add_argument("--preview", action="store_true", help="Fast preview: render key PNG frames + layout QC in seconds")
    ap.add_argument("--audio-only", action="store_true", help="Rebuild audio & final MP4 from verified cached render60.mp4")
    ap.add_argument("--keep-temp", action="store_true", help="Keep intermediate render60.mp4 and audio.wav")
    ap.add_argument("--no-strict-qc", action="store_true", help="Do not exit non-zero on QC failures")
    ap.add_argument("--fps", type=int, choices=[30, 60], default=None, help="Override export FPS (30 or 60)")
    ap.add_argument("--workers", type=int, default=None, help="Parallel Playwright render workers (default: auto up to 6)")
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
                workers=args.workers,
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
