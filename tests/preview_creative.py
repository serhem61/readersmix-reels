"""Offline visual acceptance sample, not production voice or retention evidence."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import director
import qc
from engine import _open_page
from visual_preflight import preflight
from visual_critic import inspect_visual_frames

OUT = ROOT / "creative-preview"
FPS = 24
LINES = (
    "تحفظ ثم تنسى كل شيء",
    "الهاتف يشتت قراءة الكتاب",
    "الاسترجاع النشط بدلا من قراءة الكتاب",
    "الاسترجاع النشط يثبت المعلومات",
    "راجع على فترات متباعدة",
    "تابعنا للمزيد",
)

def render_sample(output, lines, expected=None):
    output.mkdir(parents=True,exist_ok=True)
    cfg = {"template":"pro", "resolved_style":"cinematic_dark",
           "dur":len(lines)*3,
           "scenes":[{"type":"cta" if i==len(lines)-1 else "image",
                      "narr":text,"start":i*3,"end":(i+1)*3}
                     for i,text in enumerate(lines)],
           "captions":[{"text":text,"start":i*3,"end":(i+1)*3}
                       for i,text in enumerate(lines)]}
    sb = director.plan_storyboard(cfg)
    if expected is not None:
        assert any(b.get("composition_id")==expected for b in sb["beats"]), expected
    fit_report = preflight(cfg, _open_page, sync_playwright)
    start = time.monotonic()
    errors = []
    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        browser = p.chromium.launch(args=["--allow-file-access-from-files","--disable-dev-shm-usage","--disable-gpu"])
        try:
            page = browser.new_page(viewport={"width":1080,"height":1920},device_scale_factor=1)
            page.on("pageerror",lambda e: errors.append(str(e)))
            page.route("**/*",lambda route: route.abort() if route.request.url.startswith(("http:","https:")) else route.continue_())
            page.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
            page.goto((ROOT/"templates"/"pro.html").as_uri())
            page.wait_for_function("window.READY===true")
            page.evaluate("document.fonts.ready")
            for i in range(len(lines)):
                for label,offset in (("early",.5),("late",2.4)):
                    page.evaluate("(t)=>setT(t)",i*3+offset)
                    page.screenshot(path=str(output/f"scene-{i+1}-{label}.png"))
            for frame in range(FPS*cfg["dur"]):
                page.evaluate("(t)=>setT(t)",frame/FPS)
                page.screenshot(path=str(Path(tmp)/f"{frame:04d}.jpg"),type="jpeg",quality=90)
            if errors:
                raise RuntimeError(errors)
        finally:
            browser.close()
        subprocess.run(["ffmpeg","-v","error","-y","-framerate",str(FPS),
                        "-i",str(Path(tmp)/"%04d.jpg"),"-c:v","libx264","-preset","fast",
                        "-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",
                        str(output/"silent-creative-preview.mp4")],check=True)
    report = {"scope":"Synthetic silent visual preview, no TTS or production quality claim",
              "fps":FPS,"frames":FPS*cfg["dur"],"elapsed_s":round(time.monotonic()-start,2),
              "beats":[{k:b.get(k) for k in ("text_span","metaphor","composition_id","start","end")} for b in sb["beats"]]}
    report["visual_fit_report"] = fit_report
    report["visual_diagnostics"] = inspect_visual_frames(
        qc.frames(output/"silent-creative-preview.mp4", fps=5), sb["beats"], fps=5)
    (output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"sample":output.name,**report},ensure_ascii=False))
    return report

def main():
    # Five distinct editorial topics. Synthetic silent samples, not production reels.
    render_sample(OUT, LINES)
    cases = (
        ("psychology",("الهاتف يشتت قراءة الكتاب","التركيز على مهمة واحدة","تابعنا للمزيد"),"attention_conflict"),
        ("technology",("تشفير بيانات الهاتف","حماية المعلومات الشخصية","تابعنا للمزيد"),"device_security"),
        ("history",("الوثائق توثق تاريخ المجتمع","قراءة المصادر التاريخية","تابعنا للمزيد"),"historical_records"),
        ("economy",("الادخار يعني حفظ جزء من المال","خطط لنفقاتك","تابعنا للمزيد"),"saving_wallet"),
    )
    for name, lines, expected in cases:
        render_sample(OUT/name,lines,expected)


if __name__=="__main__":
    main()
