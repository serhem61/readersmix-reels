"""A/B benchmark of the same V4 beat, with real Chromium screenshots and FFmpeg."""
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import time
import threading
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

from playwright.sync_api import sync_playwright
import director
import styles

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "experiment-output"
FPS = 30
DURATION = 4

def run(pg, base_url, enabled, label):
    cfg = {
        "template": "pro", "style": "cinematic_dark", "dur": DURATION,
        "_experiment_three": enabled,
        "scenes": [{"type": "hook", "narr": "القراءة توسع مدارك العقل",
                    "title": "القراءة توسع مدارك العقل", "start": 0, "end": DURATION}],
        "storyboard": [{"scene_index": 0, "metaphor": "book_open",
                        "headline": "القراءة توسع مدارك العقل", "text_span": "القراءة توسع مدارك العقل"}],
        "_tts": {"words": [
            {"text": word, "start": i, "end": i + 0.85}
            for i, word in enumerate("القراءة توسع مدارك العقل".split())
        ]},
    }
    styles.resolve_style_runtime(cfg, cache_root=ROOT / ".cache", root_dir=ROOT, download_fonts=False)
    director.plan_storyboard(cfg)
    pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
    pg.goto(base_url + "/templates/pro.html")
    pg.wait_for_function("window.READY===true", timeout=20000)
    pg.evaluate("setT(2)")
    expected = "three" if enabled else "v4"
    assert pg.locator("#v4-slot-curr").get_attribute("data-backend") == expected
    a = pg.screenshot()
    pg.evaluate("setT(1)")
    pg.evaluate("setT(2)")
    assert a == pg.screenshot(), "Frame seek is not deterministic"
    (OUT / (label + ".png")).write_bytes(a)
    assert pg.locator("html").get_attribute("dir") == "rtl"
    assert pg.locator("#v4-watermark img").evaluate("(e)=>e.complete && e.naturalWidth>0")
    for box in pg.evaluate("getTextSafetyBoxes()")["boxes"]:
        assert not box["clipped"], box
    cdp = pg.context.new_cdp_session(pg)
    command = ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-vcodec", "mjpeg",
               "-framerate", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
               "-preset", "fast", "-crf", "21", "-pix_fmt", "yuv420p", str(OUT / (label + ".mp4"))]
    started = time.perf_counter()
    cpu0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    with subprocess.Popen(command, stdin=subprocess.PIPE) as ff:
        for i in range(FPS * DURATION):
            pg.evaluate("(t)=>setT(t)", i / FPS)
            assert pg.locator("#v4-slot-curr").get_attribute("data-backend") == expected
            ff.stdin.write(base64.b64decode(cdp.send("Page.captureScreenshot", {"format":"jpeg","quality":92})["data"]))
        ff.stdin.close()
        assert ff.wait() == 0
    elapsed = time.perf_counter() - started
    cpu1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    probe = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(OUT / (label + ".mp4"))]))
    assert probe["streams"][0]["width"] == 1080 and probe["streams"][0]["height"] == 1920
    return {"backend":expected, "seconds":elapsed, "frames":FPS*DURATION,
            "ffmpeg_child_cpu_seconds":cpu1.ru_utime+cpu1.ru_stime-cpu0.ru_utime-cpu0.ru_stime,
            "bytes":(OUT / (label + ".mp4")).stat().st_size,
            "frame_sha256":hashlib.sha256(a).hexdigest()}

def main():
    OUT.mkdir(exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader-webgl","--enable-unsafe-swiftshader","--disable-dev-shm-usage"])
            try:
                results = {}
                for enabled,label in [(False,"v4"),(True,"three")]:
                    pg=browser.new_page(viewport={"width":1080,"height":1920})
                    results[label]=run(pg,url,enabled,label)
                    pg.close()
                assert results["v4"]["frame_sha256"] != results["three"]["frame_sha256"]
                pg=browser.new_page(viewport={"width":1080,"height":1920})
                pg.route("**/three/three.module.js",lambda route:route.abort())
                pg.add_init_script("window.CFG="+json.dumps({"_experiment_three":True,"scenes":[{"narr":"القراءة","dur":4}]}))
                pg.goto(url+"/templates/pro.html")
                pg.wait_for_function("window.READY===true",timeout=20000)
                assert pg.locator("#v4-slot-curr").get_attribute("data-backend")=="v4"
                pg.close()
                results["fallback_verified"]=True
                (OUT/"metrics.json").write_text(json.dumps(results,indent=2))
                print(json.dumps(results,indent=2))
            finally:
                browser.close()
    finally:
        server.shutdown()

if __name__ == "__main__":
    main()
