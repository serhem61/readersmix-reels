"""A/B on a reconstructed user failure and two unseen semantic scenarios."""
import argparse,base64,json,sys,tempfile,subprocess,time,os
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw,ImageOps
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
# Load fixtures from the candidate but import the engine from the requested
# checkout. Fixture definitions are data, not a substitute for the old engine.
OUT=ROOT/"editorial-evidence"
def fixture():
    lines=["تعمل ليل نهار، فلماذا لا تنتج؟","الفرق ليس في عدد ساعات العمل بل في مدى تركيزك","20% من أعمالك هي التي تحقق 80% من نتائجك","تشتت طاقتك ثم تعود إلى مهمة واحدة","ركز على الأثر الأكبر لتحقق ما تريد","تابع ريدرز ميكس"]
    return {"template":"pro","style":"auto","dur":18,"scenes":[{"type":"cta" if i==5 else "image","narr":t,"start":i*3,"end":i*3+3} for i,t in enumerate(lines)],"storyboard":[{"scene_index":i,"text_span":t,"metaphor":m} for i,(t,m) in enumerate(zip(lines,["clock_hourglass","scale_balance","trophy","water_ripples","lightbulb","cta_arcs"]))]}
CASES={"productivity":fixture(),"technology":{"template":"pro","style":"auto","dur":9,"scenes":[{"type":"image","narr":"التشفير لا يحذف البيانات بل يجعل قراءتها أصعب على غير المصرح لهم","start":0,"end":3},{"type":"image","narr":"تشفير بيانات الهاتف","start":3,"end":6},{"type":"cta","narr":"تابعنا","start":6,"end":9}]},"education":{"template":"pro","style":"auto","dur":9,"scenes":[{"type":"image","narr":"اقرأ الفكرة ثم اشرحها بكلماتك","start":0,"end":3},{"type":"image","narr":"البندول يتأرجح","start":3,"end":6},{"type":"cta","narr":"تابعنا","start":6,"end":9}]}}
def run_case(name,cfg,mode,root):
    import copy
    import director,styles
    cfg=copy.deepcopy(cfg)
    cfg["style_seed"]="editorial-regression-fixed"
    cfg["requested_style"]="auto"
    cfg["captions"]=[{"text":s["narr"],"start":s["start"],"end":s["end"]} for s in cfg["scenes"]]
    styles.resolve_style_runtime(cfg,download_fonts=False,root_dir=root)
    director.plan_storyboard(cfg)
    beats=cfg["_v4_storyboard"]["beats"]
    folder=OUT/name/mode;folder.mkdir(parents=True,exist_ok=True)
    errors=[];samples=[]
    with sync_playwright() as p,tempfile.TemporaryDirectory() as tmp:
        browser=p.chromium.launch(args=["--allow-file-access-from-files","--disable-dev-shm-usage","--disable-gpu"])
        try:
            pg=browser.new_page(viewport={"width":1080,"height":1920},device_scale_factor=1)
            pg.on("pageerror",lambda e:errors.append(str(e)))
            pg.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
            pg.goto((root/"templates/pro.html").as_uri())
            pg.wait_for_function("window.READY===true")
            pg.evaluate("document.fonts.ready")
            cdp=pg.context.new_cdp_session(pg)
            for i,b in enumerate(beats):
                for j,q in enumerate((.02,.5,.95)):
                    t=b["start"]+(b["end"]-b["start"])*q
                    pg.evaluate("(t)=>setT(t)",t)
                    if j==1:pg.screenshot(path=str(folder/f"scene-{i}.png"))
                    samples.append({"t":t,"beat":i,"boxes":pg.evaluate("getTextSafetyBoxes().boxes"),"coverage":pg.evaluate("getStageCoverage()"),"composition":pg.locator("#v4-stage").get_attribute("data-composition")})
            start=time.monotonic()
            # Actual full-resolution preview. Sample 8 fps to bound CI;
            # use the production screenshot API, not a different renderer.
            for i in range(round(cfg["dur"]*8)):
                pg.evaluate("(t)=>setT(t)",i/8)
                shot=cdp.send("Page.captureScreenshot",{"format":"jpeg","quality":92})
                (Path(tmp)/f"{i:04d}.jpg").write_bytes(base64.b64decode(shot["data"]))
            elapsed=time.monotonic()-start
        finally:browser.close()
        subprocess.run(["ffmpeg","-v","error","-y","-framerate","8","-i",str(Path(tmp)/"%04d.jpg"),"-c:v","libx264","-pix_fmt","yuv420p",str(folder/"preview.mp4")],check=True)
    report={"scope":"synthetic silent preview, 8fps; same input/style/timing; baseline and candidate checkouts","topic":name,"mode":mode,"render_s":elapsed,"errors":errors,"samples":samples,"beats":[{"metaphor":b["metaphor"],"design":b.get("scene_design")} for b in beats]}
    (folder/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({"topic":name,"mode":mode,"capture_s":elapsed,"beats":len(beats),"errors":errors,"clipped":sum(bool(x.get("clipped")) for s in samples for x in s["boxes"]),"families":[s["composition"] for s in samples[1::3]]},ensure_ascii=False))
    if errors:
        raise AssertionError(errors)
    # Baseline failures are evidence, not grounds to prevent the candidate
    # from rendering. Candidate editorial layouts must be fully safe.
    if mode=="after":
        editorial=[s for s in samples if str(s["composition"]).startswith("editorial:")]
        if any(x.get("clipped") for s in editorial for x in s["boxes"]):
            raise AssertionError("Editorial text clipping")
        if any(s["coverage"]<.35 for s in editorial):
            raise AssertionError("Editorial stage occupancy below existing QC threshold")
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",type=Path,required=True)
    ap.add_argument("--mode",choices=("before","after","summary"),required=True)
    a=ap.parse_args()
    if a.mode!="summary":
        sys.path.insert(0,str(a.root.resolve()))
        for name,cfg in CASES.items():run_case(name,cfg,a.mode,a.root.resolve())
        return
    for name in CASES:
        count=max(len(list((OUT/name/m).glob("scene-*.png"))) for m in ("before","after"))
        sheet=Image.new("RGB",(count*200,2*390),"#07140A");draw=ImageDraw.Draw(sheet)
        for row,mode in enumerate(("before","after")):
            draw.text((10,row*390+10),mode.upper(),fill="white")
            for i,path in enumerate(sorted((OUT/name/mode).glob("scene-*.png"))):
                im=ImageOps.contain(Image.open(path),(195,350))
                sheet.paste(im,(i*200,row*390+35))
        sheet.save(OUT/(name+"-comparison.jpg"),quality=92)
if __name__=="__main__":main()
