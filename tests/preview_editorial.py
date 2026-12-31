"""A/B on a reconstructed user failure and two unseen semantic scenarios."""
import json,sys,tempfile,subprocess,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw,ImageOps
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from test_editorial_scene import fixture
import director
OUT=ROOT/"editorial-evidence"
CASES={"productivity":fixture(),"technology":{"template":"pro","style":"auto","dur":9,"scenes":[{"type":"image","narr":"التشفير لا يحذف البيانات بل يجعل قراءتها أصعب على غير المصرح لهم","start":0,"end":3},{"type":"image","narr":"تشفير بيانات الهاتف","start":3,"end":6},{"type":"cta","narr":"تابعنا","start":6,"end":9}]},"education":{"template":"pro","style":"auto","dur":9,"scenes":[{"type":"image","narr":"اقرأ الفكرة ثم اشرحها بكلماتك","start":0,"end":3},{"type":"image","narr":"البندول يتأرجح","start":3,"end":6},{"type":"cta","narr":"تابعنا","start":6,"end":9}]}}
def run_case(name,cfg,mode):
    import copy
    cfg=copy.deepcopy(cfg)
    if mode=="before":cfg["style"]="cinematic_dark"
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
            pg.goto((ROOT/"templates/pro.html").as_uri())
            pg.wait_for_function("window.READY===true")
            for i,b in enumerate(beats):
                t=(b["start"]+b["end"])/2
                pg.evaluate("(t)=>setT(t)",t)
                pg.screenshot(path=str(folder/f"scene-{i}.png"))
                samples.append({"t":t,"boxes":pg.evaluate("getTextSafetyBoxes().boxes"),"coverage":pg.evaluate("getStageCoverage()")})
            start=time.monotonic()
            for i in range(round(cfg["dur"]*12)):
                pg.evaluate("(t)=>setT(t)",i/12)
                pg.screenshot(path=str(Path(tmp)/f"{i:04d}.jpg"),type="jpeg",quality=92)
            elapsed=time.monotonic()-start
        finally:browser.close()
        subprocess.run(["ffmpeg","-v","error","-y","-framerate","12","-i",str(Path(tmp)/"%04d.jpg"),"-c:v","libx264","-pix_fmt","yuv420p",str(folder/"preview.mp4")],check=True)
    report={"scope":"synthetic silent preview, 12fps; same text/timing; before disables new auto designs","topic":name,"mode":mode,"render_s":elapsed,"errors":errors,"samples":samples,"beats":[{"metaphor":b["metaphor"],"design":b.get("scene_design")} for b in beats]}
    (folder/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    if errors or any(x.get("clipped") for s in samples for x in s["boxes"]):
        raise AssertionError(report)
def main():
    for name,cfg in CASES.items():
        for mode in ("before","after"):run_case(name,cfg,mode)
    sheet=Image.new("RGB",(1200,1280),"#07140A");draw=ImageDraw.Draw(sheet)
    for row,mode in enumerate(("before","after")):
        draw.text((10,row*640+10),mode.upper(),fill="white")
        for i in range(6):
            im=ImageOps.contain(Image.open(OUT/"productivity"/mode/f"scene-{i}.png"),(195,590))
            sheet.paste(im,(i*200,row*640+35))
    sheet.save(OUT/"comparison.jpg",quality=92)
if __name__=="__main__":main()
