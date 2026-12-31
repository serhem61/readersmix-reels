"""Synthetic CPU-only preview; no TTS, LLM, secrets or network requests."""
import json
import os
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


def sampled_tree_rss():
    """Linux process-tree RSS sum; shared pages may be counted repeatedly."""
    entries = {}
    for path in Path("/proc").glob("[0-9]*/status"):
        try:
            fields = dict(line.split(":", 1) for line in path.read_text().splitlines() if ":" in line)
            entries[int(path.parent.name)] = (int(fields["PPid"]), int(fields.get("VmRSS", "0").split()[0]))
        except (OSError, KeyError, ValueError, IndexError):
            continue
    tree = {os.getpid()}
    while True:
        children = {pid for pid, (parent, _) in entries.items() if parent in tree}
        if children <= tree:
            break
        tree.update(children)
    return round(sum(entries.get(pid, (0, 0))[1] for pid in tree) / 1024, 2)


def gallery(browser):
    """Exercise all new rigs and mesh renderers, with offline screenshot evidence."""
    cases = [
        ("human", "man", "walk"), ("woman", "woman", "point"),
        ("cat", "cat", "run"), ("dog", "dog", "jump"),
        ("bird", "bird", "fly"), ("skeleton", "skeleton", "walk"),
        ("robot", "robot", "talk"),
    ]
    for name, kind, action in cases:
        cfg = dict(CONFIG, resolved_style="animated_characters")
        cfg["scenes"] = [dict(CONFIG["scenes"][0], animation={
            "bg": "room", "characters": [{"id":"c1","kind":kind,"x":0.5}],
            "actions": [{"char":"c1","action":action,"start":0,"end":1,
                         "from_x":0.35,"to_x":0.65}],
        })]
        page = browser.new_page(viewport={"width":1080,"height":1920})
        try:
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
            page.route("**/*", lambda route: route.abort() if route.request.url.startswith(("http:","https:")) else route.continue_())
            page.goto((ROOT/"templates"/"pro.html").as_uri())
            page.wait_for_function("window.READY===true")
            frames = []
            for i,t in enumerate((0.6,1.5,2.4,0.6)):
                page.evaluate("(t)=>setT(t)",t)
                assert page.locator("#anim-canvas").is_visible(), name
                frames.append(page.locator("#anim-canvas").evaluate("(el)=>el.toDataURL()"))
                if i<3:
                    page.screenshot(path=str(OUT/f"{name}-{i}.png"))
            assert frames[0]==frames[3] and len(set(frames[:3]))>1, name
            assert not errors, (name,errors)
        finally:
            page.close()
    page = browser.new_page(viewport={"width":640,"height":640})
    try:
        page.goto((ROOT/"templates"/"pro.html").as_uri())
        page.wait_for_function("typeof V4Metaphors !== 'undefined'")
        for name in ("weights_strength","vault_lock","map_pin","stat_callout"):
            for i,p in enumerate((0.15,0.5,0.85)):
                svg = page.evaluate("""([name,p])=>{
                    const m=V4Metaphors;
                    return '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="640" viewBox="0 0 640 640">'+m.sharedDefs()+m.renderMetaphor(name,p,p*3,{number:"40%"})+'</svg>';
                }""",[name,p])
                assert "NaN" not in svg and "Infinity" not in svg, name
                page.set_content('<body style="margin:0;background:#050805">'+svg+'</body>')
                page.screenshot(path=str(OUT/f"{name}-{i}.png"))
    finally:
        page.close()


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
    rss = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(FPS * DURATION):
            tick = time.perf_counter()
            page.evaluate("(t) => setT(t)", i / FPS)
            page.screenshot(path=str(Path(tmp) / f"{i:04d}.jpg"), type="jpeg", quality=92)
            samples.append(time.perf_counter() - tick)
            if i % 10 == 0:
                rss.append(sampled_tree_rss())
        tick = time.perf_counter()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
                        "-i", str(Path(tmp) / "%04d.jpg"), "-c:v", "libx264",
                        "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                        str(OUT / f"{mode}.mp4")], check=True)
        encode_s = time.perf_counter() - tick
    assert not errors, errors
    page.close()
    return {
        "frames": len(samples),
        "sampled_process_tree_rss_mib": max(rss, default=0), "capture_total_s": round(sum(samples), 3),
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
            gallery(browser)
        finally:
            browser.close()
    report["scope"] = "Synthetic silent preview; RSS is sampled process-tree sum, not exact peak or production throughput."
    data = json.dumps(report, indent=2)
    (OUT / "metrics.json").write_text(data, encoding="utf-8")
    print(data)
