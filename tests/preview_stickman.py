"""Synthetic CPU-only preview; no TTS, LLM, secrets or network requests."""
import json
import math
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "preview-output"
FPS = 30
DURATION = 3
CONFIG = {
    "template": "pro", "dur": DURATION,
    "scenes": [{
        "type": "image", "narr": "خطوة نحو المعرفة", "start": 0, "end": DURATION,
        "animation": {
            "bg": "room",
            "characters": [{"id": "c1", "kind": "stickman", "x": 0.5}],
            "actions": [{"char": "c1", "action": "walk", "start": 0, "end": 1,
                         "from_x": 0.3, "to_x": 0.7}],
        },
    }],
    "storyboard": [{"scene_index": 0, "metaphor": "road_fork", "text_span": "خطوة نحو المعرفة"}],
    "captions": [{"text": "خطوة نحو المعرفة", "start": 0, "end": DURATION}],
}


def preview(browser, mode):
    page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
    cfg = dict(CONFIG, resolved_style=mode)
    page.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
    page.route("**/*", lambda route: route.abort() if route.request.url.startswith(("http:", "https:")) else route.continue_())
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto((ROOT / "templates" / "pro.html").as_uri())
    page.wait_for_function("window.READY===true")
    page.evaluate("setT(0.5)")
    if mode == "animated_characters":
        assert page.locator("#anim-canvas").is_visible(), "Character scene did not render"
    for n, t in enumerate((0.5, 1.5, 2.5)):
        page.evaluate("(t) => setT(t)", t)
        page.screenshot(path=str(OUT / f"{mode}-{n}.png"), animations="disabled")
    samples = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(FPS * DURATION):
            tick = time.perf_counter()
            page.evaluate("(t) => setT(t)", i / FPS)
            page.screenshot(path=str(Path(tmp) / f"{i:04d}.jpg"), type="jpeg", quality=92)
            samples.append(time.perf_counter() - tick)
        tick = time.perf_counter()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
                        "-i", str(Path(tmp) / "%04d.jpg"), "-c:v", "libx264",
                        "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                        str(OUT / f"{mode}.mp4")], check=True)
        encode_s = time.perf_counter() - tick
    assert not errors, errors
    page.close()
    return {
        "frames": len(samples), "capture_total_s": round(sum(samples), 3),
        "capture_median_ms": round(statistics.median(samples) * 1000, 2),
        "capture_p95_ms": round(sorted(samples)[math.ceil(len(samples) * .95)-1] * 1000, 2),
        "encode_s": round(encode_s, 3),
        "mp4_bytes": (OUT / f"{mode}.mp4").stat().st_size,
    }


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
        try:
            report = {mode: preview(browser, mode) for mode in ("dark_cinematic", "animated_characters")}
        finally:
            browser.close()
    report["scope"] = "Synthetic silent preview; not production render throughput or peak memory."
    data = json.dumps(report, indent=2)
    (OUT / "metrics.json").write_text(data, encoding="utf-8")
    print(data)
