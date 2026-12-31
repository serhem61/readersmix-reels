"""Real 9:16 comparison in the production page with software WebGL only."""
import json,os,subprocess,sys,tempfile,time
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import styles,director
from visual_assets import select_trial_assets
from visual_preflight import geometry_risk
from benchmark_creative import rss_mib
OUT=ROOT/"visual-asset-evidence"
FPS=30
CASES={"story":["الطائر يطير","الطائر يهبط بعد الطيران","تابعنا للمزيد"],
       "education":["الطائر يطير","الطائر يهبط","تابعنا للمزيد"]}

def sample(topic,lines,variant):
    output=OUT/topic/variant
    output.mkdir(parents=True,exist_ok=True)
    cfg={"name":"asset-"+topic,"title":"حركة الطيور","template":"pro","style":"auto","requested_style":"auto",
         "style_seed":"asset-v1","fps":FPS,"dur":7.5,
         "scenes":[{"type":"cta" if i==2 else "image","title":line,"narr":line,"start":i*2.5,"end":(i+1)*2.5,"dur":2.5} for i,line in enumerate(lines)],
         "captions":[{"text":line,"start":i*2.5,"end":(i+1)*2.5} for i,line in enumerate(lines)]}
    styles.resolve_style_runtime(cfg,download_fonts=False,root_dir=ROOT)
    selected=select_trial_assets(cfg,enabled=variant=="asset")
    if variant=="asset" and len(selected)!=2:
        raise AssertionError("Missing selected bird actions")
    director.plan_storyboard(cfg)
    started=time.monotonic()
    errors=[];samples=[];memory=[];capture_s=0
    with sync_playwright() as p,tempfile.TemporaryDirectory() as tmp:
        browser=p.chromium.launch(args=["--allow-file-access-from-files","--disable-dev-shm-usage","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
        try:
            page=browser.new_page(viewport={"width":1080,"height":1920},device_scale_factor=1)
            page.route("**/*",lambda r:r.abort() if r.request.url.startswith(("http:","https:")) else r.continue_())
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
            page.goto((ROOT/"templates/pro.html").as_uri())
            page.wait_for_function("window.READY===true",timeout=20000)
            status=page.evaluate("window.RMVisualAssetStatus||'not requested'")
            for i in range(2):
                for j,q in enumerate((.04,.25,.55,.85,.96)):
                    t=(i+q)*2.5
                    page.evaluate("(t)=>setT(t)",t)
                    g=page.evaluate("window.getCanvasGeometry()")
                    samples.append({"t":t,"coverage":g["coverage"] if g else None,"risk":geometry_risk(g)})
                    if j in (0,2,4):
                        page.screenshot(path=str(output/f"scene-{i}-{j}.png"))
            page.evaluate("setT(1.375)")
            a=page.locator("#anim-canvas").evaluate("e=>e.toDataURL()")
            page.evaluate("setT(4.2)")
            page.evaluate("setT(1.375)")
            deterministic=a==page.locator("#anim-canvas").evaluate("e=>e.toDataURL()")
            begin=time.monotonic()
            for i in range(225):
                page.evaluate("(t)=>setT(t)",i/FPS)
                page.screenshot(path=str(Path(tmp)/f"{i:04d}.jpg"),type="jpeg",quality=92)
                if i%30==0:memory.append(rss_mib())
            capture_s=time.monotonic()-begin
            stats=page.evaluate("window.RMVisualBird?window.RMVisualBird.stats():null")
        finally:
            browser.close()
        subprocess.run(["ffmpeg","-v","error","-y","-framerate",str(FPS),"-i",str(Path(tmp)/"%04d.jpg"),
                        "-c:v","libx264","-preset","fast","-crf","21","-pix_fmt","yuv420p",str(output/"preview.mp4")],check=True)
    report={"topic":topic,"variant":variant,"scope":"synthetic silent A/B; CPU software WebGL; not production admission",
            "selected":selected,"status":status,"stats":stats,"samples":samples,"errors":errors,
            "deterministic_seek":deterministic,"capture_s":round(capture_s,3),"elapsed_s":round(time.monotonic()-started,3),
            "sampled_tree_rss_mib":max(memory,default=0)}
    (output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))
    return report

def main():
    OUT.mkdir(exist_ok=True)
    summary={}
    for topic,lines in CASES.items():
        a=sample(topic,lines,"original")
        b=sample(topic,lines,"asset")
        coverage=[s["coverage"] for s in b["samples"]]
        risks=[s["risk"] for s in b["samples"]]
        safe=all(x is not None and x<=.04 for x in risks)
        improved=all(x is not None and x>=.35 for x in coverage)
        loaded=b["status"]=="loaded" and b["stats"] and b["stats"]["draws"]>0 and b["stats"]["failures"]==0
        summary[topic]={"loaded":bool(loaded),"safe":safe,"coverage_pass":improved,
                        "seek_pass":b["deterministic_seek"],"capture_ratio":b["capture_s"]/max(.001,a["capture_s"]),
                        "memory_ratio":b["sampled_tree_rss_mib"]/max(1,a["sampled_tree_rss_mib"]),
                        "screen_pass":bool(loaded and safe and improved and b["deterministic_seek"] and not b["errors"]
                                           and b["capture_s"]<=1.25*a["capture_s"] and b["sampled_tree_rss_mib"]<=1.25*a["sampled_tree_rss_mib"])}
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2))
    # No admission or production setting changes, even if this small screen passes.
    print(json.dumps(summary))
if __name__=="__main__":main()
