"""Build a portable, silent review page for a local pro reel."""
import argparse
import base64
import html
import json
import math
import re
from pathlib import Path

import collage
import director
import styles

ROOT = Path(__file__).resolve().parent
TEMPLATES = ROOT / "templates"


def asset(path, mime):
    data = base64.b64encode((ROOT / path).read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def preview_config(cfg):
    scenes = cfg.get("scenes")
    if cfg.get("template", "pro") != "pro" or not isinstance(scenes, list) or not scenes:
        raise ValueError("اختر ملف pro يحتوي على مشاهد.")
    cursor = 0
    estimated = False
    for scene in scenes:
        start = float(scene.get("start", cursor))
        if "end" in scene:
            end = float(scene["end"])
        else:
            estimated |= not scene.get("dur")
            end = start + float(scene.get("dur") or 4.5)
        if not (cursor <= start < end and math.isfinite(end)):
            raise ValueError("تأكد من ترتيب المشاهد ومددها.")
        scene.update(start=start, end=end)
        cursor = end
    styles.resolve_style_runtime(cfg, download_fonts=False)
    director.plan_storyboard(cfg)
    # Keep the output scoped to rendering. Do not embed job or voice settings.
    view = {key: cfg[key] for key in ("resolved_style", "_v4_storyboard", "captions") if key in cfg}
    view["_pieces"] = collage.payload(cfg)
    view["dur"] = cursor
    view["scenes"] = [
        {k: sc[k] for k in ("start", "end", "animation", "_use_animation") if k in sc}
        for sc in scenes
    ]
    tts = cfg.get("_tts") or {}
    view["_tts"] = {"words": tts.get("words") or [
        word for sc in tts.get("scenes", []) for word in sc.get("words", [])
    ]}
    if not view.get("captions"):
        view["captions"] = tts.get("captions", [])
    return view, estimated


def build(cfg):
    view, estimated = preview_config(cfg)
    page = (TEMPLATES / "pro.html").read_text()
    page = page.replace('<link rel="stylesheet" href="brand.css">', "")
    css = (TEMPLATES / "brand.css").read_text() + "\n" + (TEMPLATES / "v4_world.css").read_text()
    for name in ("Cairo", "Montserrat"):
        path = f"fonts/{name}.ttf"
        css = css.replace("../" + path, asset(path, "font/ttf"))
    page = page.replace('<link rel="stylesheet" href="v4_world.css">', f"<style>{css}</style>")
    page = page.replace('href="editorial_scene.css"',
                        'href="' + asset("templates/editorial_scene.css", "text/css") + '"')
    for name in ("zoomIn", "rotateInDownLeft"):
        path = f"assets/collage/motion/{name}.css"
        page = page.replace(f"../{path}", asset(path, "text/css"))
    page = re.sub(r'src="([\w-]+\.js)"', lambda m: 'src="' + asset(
        'templates/' + m[1], 'text/javascript') + '"', page)
    logo = asset("lib/readersmix-logo.svg", "image/svg+xml")
    page = page.replace("../lib/readersmix-logo.svg", logo)
    payload = json.dumps(view, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    page = page.replace("<head>", f"<head><script>window.CFG={payload}</script>", 1)
    shell = (TEMPLATES / "studio.html").read_text()
    title = cfg.get("title") or cfg["scenes"][0].get("title") or cfg.get("name") or "معاينة الريل"
    fields = {
        "LOGO": logo,
        "FONT": asset("fonts/Cairo.ttf", "font/ttf"),
        "TIMING": "توقيت تقديري" if estimated else "توقيت المشاهد",
        "FRAME": html.escape(page),
        "TITLE": html.escape(title),
    }
    return re.sub(r"@([A-Z]+)@", lambda match: fields[match[1]], shell)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "out/studio.html")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html" or args.output.resolve() == args.config.resolve():
        parser.error("اختر ملف HTML مستقلًا للإخراج.")
    result = build(json.loads(args.config.read_text(encoding="utf-8")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result, encoding="utf-8")
    print(args.output)
