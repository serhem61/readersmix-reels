"""CPU-only fixed-input A/B evidence, synthetic captions; no LLM, TTS or network."""
import argparse
import json
import importlib.util
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright
from PIL import Image

CASES={
 "science":("أشكال الحركة",["البندول يتأرجح","المكعب يدور","تابعنا للمزيد"]),
 "education":("طرق التعلم",["الاسترجاع النشط بدلا من قراءة الكتاب","راجع على فترات متباعدة","تابعنا للمزيد"]),
 "story":("حركة الطيور",["الطائر يطير","الطائر يهبط بعد الطيران","تابعنا للمزيد"]),
 "technology":("حماية الهاتف",["تشفير بيانات الهاتف","حماية المعلومات الشخصية","تابعنا للمزيد"]),
}
FPS=24
SECONDS=2.5


def rss_mib():
    # Sample whole process tree; shared pages may be double-counted.
    entries={}
    for f in Path("/proc").glob("[0-9]*/status"):
        try:
            d=dict(l.split(":",1) for l in f.read_text().splitlines() if ":" in l)
            entries[int(f.parent.name)]=(int(d["PPid"]),int(d.get("VmRSS","0").split()[0]))
        except (OSError,KeyError,ValueError,IndexError):
            continue
    tree={os.getpid()}
    while True:
        new={pid for pid,(ppid,_) in entries.items() if ppid in tree}
        if new<=tree:
            break
        tree|=new
    return round(sum(entries.get(pid,(0,0))[1] for pid in tree)/1024,2)


def sample(root,output,name,frames_only=False):
    import director, styles, qc
    title,lines=CASES[name]
    output.mkdir(parents=True,exist_ok=True)
    cfg={"name":"benchmark-"+name,"title":title,"style":"auto","requested_style":"auto",
         "style_seed":"fixed-creative-benchmark-v1","template":"pro","dur":len(lines)*SECONDS,"fps":FPS,
         "scenes":[{"type":"cta" if i==len(lines)-1 else "image","title":t,"narr":t,
                    "start":i*SECONDS,"end":(i+1)*SECONDS,"dur":SECONDS}
                   for i,t in enumerate(lines)],
         "captions":[{"text":t,"start":i*SECONDS,"end":(i+1)*SECONDS}
                     for i,t in enumerate(lines)]}
    start=time.monotonic()
    styles.resolve_style_runtime(cfg,download_fonts=False,root_dir=root)
    sb=director.plan_storyboard(cfg)
    preflight=[]
    if (root/"visual_preflight.py").is_file():
        from engine import _open_page
        from visual_preflight import preflight as fit
        preflight=fit(cfg,_open_page,sync_playwright)
    plan_s=time.monotonic()-start
    errors=[]; timings=[]; memory=[]; layouts=[]; render_s=0
    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        b=p.chromium.launch(args=["--allow-file-access-from-files","--disable-dev-shm-usage","--disable-gpu"])
        try:
            pg=b.new_page(viewport={"width":1080,"height":1920},device_scale_factor=1)
            pg.on("pageerror",lambda e:errors.append(str(e)))
            pg.route("**/*",lambda r:r.abort() if r.request.url.startswith(("http:","https:")) else r.continue_())
            pg.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
            pg.goto((root/"templates"/"pro.html").as_uri())
            pg.wait_for_function("window.READY===true")
            pg.evaluate("document.fonts.ready")
            pg.evaluate("setT(0)")
            layouts.append({"t":0,"boxes":pg.evaluate("window.getLayoutBoxes()"),
                            "text_safety":pg.evaluate("window.getTextSafetyBoxes?window.getTextSafetyBoxes():null"),
                            "stage_coverage":pg.evaluate("window.getStageCoverage?window.getStageCoverage():null")})
            for i in range(len(lines)):
                t=i*SECONDS+SECONDS*.55
                pg.evaluate("(t)=>setT(t)",t)
                pg.screenshot(path=str(output/f"scene-{i+1}.png"))
                layouts.append({"t":t,"boxes":pg.evaluate("window.getLayoutBoxes()"),
                                "text_safety":pg.evaluate("window.getTextSafetyBoxes?window.getTextSafetyBoxes():null"),
                                "stage_coverage":pg.evaluate("window.getStageCoverage?window.getStageCoverage():null")})
            pg.evaluate("setT(1.35)")
            pg.evaluate("""()=>{for(const id of ['v4-kinetic-wrap','v4-caption-wrap','v4-watermark']) {
                const e=document.getElementById(id);if(e)e.style.visibility='hidden';}}""")
            pg.screenshot(path=str(output/"hero.png"),clip={"x":40,"y":390,"width":1000,"height":1050})
            with Image.open(output/"hero.png") as img:
                img.thumbnail((448,512))
                img.convert("RGB").save(output/"hero.jpg",quality=90)
            pg.evaluate("""()=>{for(const id of ['v4-kinetic-wrap','v4-caption-wrap','v4-watermark']) {
                const e=document.getElementById(id);if(e)e.style.visibility='';}}""")
            if not frames_only:
                render_start=time.monotonic()
                for i in range(round(cfg["dur"]*FPS)):
                    tick=time.monotonic()
                    pg.evaluate("(t)=>setT(t)",i/FPS)
                    pg.screenshot(path=str(Path(tmp)/f"{i:04d}.jpg"),type="jpeg",quality=90)
                    timings.append(time.monotonic()-tick)
                    if i%24==0:
                        memory.append(rss_mib())
                render_s=time.monotonic()-render_start
        finally:
            b.close()
        encode_start=time.monotonic()
        if not frames_only:
            subprocess.run(["ffmpeg","-v","error","-y","-framerate",str(FPS),
                            "-i",str(Path(tmp)/"%04d.jpg"),"-c:v","libx264","-preset","fast",
                            "-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",
                            str(output/"preview.mp4")],check=True,timeout=90)
        encode_s=time.monotonic()-encode_start
    if errors:
        raise RuntimeError(errors)
    checks=qc.evaluate_layout_qc({"samples":layouts,"console_errors":errors})
    report={"topic":name,"scope":"fixed synthetic silent render; no measured speech sync",
            "resolved_style":cfg.get("resolved_style"),"plan_s":round(plan_s,3),
            "capture_s":round(render_s,3),"encode_s":round(encode_s,3),
            "median_capture_ms":round(1000*statistics.median(timings),2) if timings else None,
            "sampled_tree_rss_mib":max(memory,default=0),"frames":len(timings),
            "duration":cfg["dur"],"fps":FPS,"layout_qc":checks,"fit_report":preflight,
            "beats":[{**{k:b.get(k) for k in ("metaphor","composition_id","start","end","teaching_intent")},
                      "canvas":bool(cfg["scenes"][b["scene_index"]].get("_use_animation")),
                      "canvas_fit":cfg["scenes"][b["scene_index"]].get("_canvas_fit")} for b in sb["beats"]]}
    if not frames_only:
        report["mp4_bytes"]=(output/"preview.mp4").stat().st_size
        # Use exactly the same evaluator for both revisions.
        spec=importlib.util.spec_from_file_location("common_critic",Path(__file__).resolve().parents[1]/"visual_critic.py")
        critic=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(critic)
        beats=[]
        for b in sb["beats"]:
            scene=cfg["scenes"][b["scene_index"]]
            visual=dict(b)
            if scene.get("_use_animation"):
                visual["composition_id"]="canvas:"+"+".join(str(c.get("kind","character")) for c in scene.get("animation",{}).get("characters",[]))
            beats.append(visual)
        report["pixel_diagnostics"]=critic.inspect_visual_frames(qc.frames(output/"preview.mp4",fps=5),beats)
    (output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",required=True,type=Path)
    ap.add_argument("--output",required=True,type=Path)
    ap.add_argument("--frames-only",action="store_true")
    args=ap.parse_args()
    root=args.root.resolve()
    sys.path.insert(0,str(root))
    for name in CASES:
        sample(root,args.output.resolve()/name,name,args.frames_only)

if __name__=="__main__":
    main()
