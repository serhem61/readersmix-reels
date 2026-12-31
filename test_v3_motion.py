#!/usr/bin/env python3
"""Real-behavior tests for v3 Reference-Grade Motion Graphics Engine."""
from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
import numpy as np

import audio
import qc
import scene_engine
import styles
import tts

ROOT = Path(__file__).resolve().parent


class TestV3MotionEngine(unittest.TestCase):
    def test_whole_word_matching_prevents_substring_false_positives(self):
        # "happy" contains "app", but whole-word matching must NEVER match "app"
        self.assertFalse(scene_engine.has_whole_word("I would be happy to help", ("app",)))
        self.assertTrue(scene_engine.has_whole_word("Open the app right now", ("app",)))
        self.assertFalse(scene_engine.has_whole_word("هذا النص عادي تماما", ("هاتف", "تطبيق")))
        self.assertTrue(scene_engine.has_whole_word("استخدم الهاتف بذكاء", ("هاتف",)))

    def test_archetypes_never_invent_numbers_for_non_numeric_scenes(self):
        cfg = {
            "name": "test-non-numeric",
            "title": "لغتك هويتك",
            "scenes": [
                {"type": "hook", "title": "لغتك هويتك", "subtitle": "كل عبارة تصنع انطباعا", "narr": "لغتك هويتك في العمل"},
                {"type": "quote", "title": "الهدوء قوة", "subtitle": "تذكر دائما", "narr": "الهدوء يصنع الفرق مرات كثيرة"},
                {"type": "cta", "title": "تابعنا", "cta_text": "تابع Readers Mix", "narr": "تابعنا للمزيد"},
            ],
        }
        scene_engine.plan_scenes(cfg)
        self.assertNotIn(cfg["scenes"][1]["_scene_plan"]["archetype"], ("counter", "meter_ring"))
        self.assertEqual(cfg["scenes"][2]["_scene_plan"]["archetype"], "cta_profile")

    def test_stat_and_compare_and_checklist_archetypes_and_beats(self):
        cfg = {
            "name": "test-arch",
            "title": "علم النفس",
            "scenes": [
                {"type": "hook", "title": "لماذا الصمت أقوى؟", "narr": "لماذا الصمت أقوى في كل نقاش"},
                {"type": "stat", "value": 3, "suffix": " ثوانٍ", "title": "من الصمت", "dur": 4.2, "narr": "ثلاث ثوان من الصمت تكفي"},
                {"type": "compare", "bad_label": "الخطأ", "bad": "I will help you", "good_label": "الأفضل", "good": "I would be happy to help", "narr": "قارن بين العبارتين"},
                {"type": "checklist", "title": "ثلاث خطوات", "items": ["استمع", "كرر", "طبق"], "narr": "استمع وكرر وطبق"},
                {"type": "cta", "title": "تابعنا للمزيد", "cta_text": "تابع", "narr": "تابعنا"},
            ],
        }
        scene_engine.plan_scenes(cfg)
        self.assertEqual(cfg["scenes"][0]["_scene_plan"]["archetype"], "collision")
        self.assertEqual(cfg["scenes"][1]["_scene_plan"]["archetype"], "counter")
        self.assertGreaterEqual(len(cfg["scenes"][1]["_scene_plan"]["beats"]), 2)
        self.assertEqual(cfg["scenes"][2]["_scene_plan"]["archetype"], "compare_stamp")
        self.assertIn(cfg["scenes"][3]["_scene_plan"]["archetype"], ("podium", "checklist"))
        self.assertEqual(cfg["scenes"][4]["_scene_plan"]["archetype"], "cta_profile")

    def test_qc_catches_tiny_main_text_missing_main_text_and_empty_frames(self):
        bad_tiny = {
            "console_errors": [],
            "samples": [
                {"t": 0.0, "stage_coverage": 0.45, "boxes": [{"id": "title", "label": "title", "text": "عنوان", "x": 100, "y": 350, "w": 400, "h": 30, "fontSize": 16}]},
            ],
        }
        res_tiny = qc.evaluate_layout_qc(bad_tiny)
        tiny_row = next(r for r in res_tiny if r[0] == "main text readable (>=48px)")
        self.assertEqual(tiny_row[1], "FAIL")

        bad_empty = {
            "console_errors": [],
            "samples": [
                {"t": 0.0, "stage_coverage": 0.03, "boxes": [{"id": "badge", "label": "badge", "text": "شارة", "x": 100, "y": 350, "w": 120, "h": 40, "fontSize": 24}]},
            ],
        }
        res_empty = qc.evaluate_layout_qc(bad_empty)
        self.assertEqual(next(r for r in res_empty if r[0] == "main text present on every scene")[1], "FAIL")
        self.assertEqual(next(r for r in res_empty if r[0] == "frame visually filled")[1], "FAIL")

    def test_procedural_click_and_hit_sfx_generate_audio(self):
        m = audio.Mixer("mind", 2.0)
        m.pro([{"k": "hit", "t": 0.2}, {"k": "click", "t": 0.8}], 1.8)
        self.assertGreater(float(np.max(np.abs(m.out))), 0.1)

    def test_playwright_v3_content_exact_numbers_tracking_box_and_bidi_captions(self):
        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:
            if os.environ.get("CI") == "true":
                self.fail(f"playwright not installed: {exc}")
            self.skipTest(f"playwright not installed: {exc}")

        cfg = {
            "name": "v3-pw-test",
            "title": "لغة العمل سرك",
            "template": "pro",
            "style": "cinematic_dark",
            "pack": "mind",
            "fps": 30,
            "scenes": [
                {"type": "stat", "badge": "حقيقة", "value": 3, "suffix": " ثوانٍ", "title": "من الصمت تربك الآخر", "subtitle": "الدماغ يكره الفراغ", "dur": 3.4, "narr": "ثلاث ثوان من الصمت تربك الآخر"},
                {"type": "compare", "badge": "قارن", "bad_label": "الخطأ", "bad": "I will help you", "good_label": "الأفضل", "good": "I would be happy to help", "dur": 3.4, "narr": "بدل I will help you قل الأفضل"},
                {"type": "cta", "title": "تابعنا للمزيد", "cta_text": "تابع Readers Mix", "dur": 2.4, "narr": "تابعنا للمزيد"},
            ],
            "captions": [
                {
                    "start": 3.4,
                    "end": 6.6,
                    "words": [
                        {"text": "بدل", "start": 3.5, "end": 3.8},
                        {"text": "I", "start": 3.9, "end": 4.1},
                        {"text": "will", "start": 4.1, "end": 4.4},
                        {"text": "help", "start": 4.4, "end": 4.7},
                        {"text": "you", "start": 4.7, "end": 5.0},
                    ],
                }
            ],
        }
        scene_engine.plan_scenes(cfg)
        styles.resolve_style_runtime(cfg, cache_root=ROOT / ".cache", root_dir=ROOT, download_fonts=False)

        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            pg = browser.new_page(viewport={"width": 1080, "height": 1920})
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
            pg.goto((ROOT / "templates" / "pro.html").as_uri())
            pg.wait_for_function("window.READY===true", timeout=15000)

            # 1. Exact number "3" and "ثوانٍ" + tracking box active on headline
            pg.evaluate("setT(2.2)")
            stat_txt = pg.evaluate("document.querySelector('.v3-arch-counter').innerText")
            self.assertIn("3", stat_txt)
            self.assertIn("ثوانٍ", stat_txt)
            self.assertNotIn("01", stat_txt)
            tracked = pg.evaluate("document.querySelectorAll('.v3-hw.v3-track-active').length")
            self.assertEqual(tracked, 1)
            self.assertGreaterEqual(pg.evaluate("window.getStageCoverage()"), 0.35)

            # 2. Compare preserves BOTH phrases AND bottom caption groups English words inside LTR run
            pg.evaluate("setT(4.5)")
            cmp_txt = pg.evaluate("document.querySelector('.v3-arch-compare').innerText")
            self.assertIn("I will help you", cmp_txt)
            self.assertIn("I would be happy to help", cmp_txt)
            ltr_run = pg.evaluate("document.querySelector('#caption-pill .cap-ltr-run')?.innerText || ''")
            self.assertIn("I", ltr_run)
            self.assertIn("will", ltr_run)
            self.assertIn("help", ltr_run)
            self.assertIn("you", ltr_run)
            self.assertEqual(pg.evaluate("document.querySelector('#caption-pill .cap-ltr-run')?.getAttribute('dir')"), "ltr")

            # 3. CTA profile card has Follow button that flips to "تمت المتابعة" after cursor click
            pg.evaluate("setT(6.9)")
            self.assertIn("متابعة", pg.evaluate("document.querySelector('[data-v3=follow_txt]').textContent"))
            pg.evaluate("setT(8.4)")
            self.assertIn("تمت المتابعة", pg.evaluate("document.querySelector('[data-v3=follow_txt]').textContent"))

            browser.close()
            self.assertEqual(errs, [], f"Browser console errors: {errs}")



    def test_topic1_and_topic2_have_zero_archetype_repetition(self):
        # Reproduce business-english & psychology-silence sequences: zero duplicate archetypes!
        biz_cfg = {
            "name": "business-english",
            "title": "لغة العمل سرك",
            "scenes": [
                {"type": "hook", "badge": "لغة العمل", "title": "لغة العمل سرك", "subtitle": "كيف تتحدث الإنجليزية في العمل باحترافية", "narr": "لغة العمل سرك، لكنك تقفد وطيفتك بسبب الإنجليزية؟"},
                {"type": "image", "badge": "قاعدة مهمة", "title": "قاعدة 20 بالمئة", "subtitle": "مصطلحات أساسية", "narr": "ابدأ من المصطلحات اليومية التي تتكرر في كل اجتماع."},
                {"type": "compare", "badge": "قارن", "bad_label": "الخطأ الشائع", "bad": "I will help you", "good_label": "الأكثر احترافية", "good": "I would be happy to help", "narr": "بدل أن تقول I will help you استخدم عبارة أكثر احترافية."},
                {"type": "checklist", "badge": "ثلاث خطوات", "title": "خطوات الإتقان", "items": ["استمع لاجتماعات حقيقية", "كرر العبارات بصوت عال", "استخدمها في بريدك"], "narr": "استمع لاجتماعات حقيقية وكرر العبارات واستخدمها يوميا."},
                {"type": "quote", "badge": "الخلاصة", "title": "لغتك هويتك", "subtitle": "كل عبارة دقيقة تصنع انطباعًا أقوى", "narr": "تذكر أن لغتك هويتك في العمل وكل عبارة دقيقة تصنع انطباعا أقوى."},
                {"type": "cta", "title": "تابعنا للمزيد", "cta_text": "تابع Readers Mix", "narr": "تابع ريدرز ميكس."},
            ],
        }
        scene_engine.plan_scenes(biz_cfg)
        archs = [sc["_scene_plan"]["archetype"] for sc in biz_cfg["scenes"]]
        self.assertEqual(len(archs), len(set(archs)), f"Duplicate archetypes in Topic 1: {archs}")
        self.assertEqual(archs[-1], "cta_profile")
        self.assertNotEqual(archs[4], "collision")
        self.assertGreaterEqual(len(set(archs)), 5)

    def test_qc_fails_when_any_text_leaves_safe_area(self):
        def check(box):
            layout = {"console_errors": [], "samples": [
                {"t": 0.0, "stage_coverage": 0.5, "boxes": [], "text_safety": {"top": 312, "boxes": []}},
                {"t": 4.5, "stage_coverage": 0.5, "boxes": [], "text_safety": {"top": 312, "boxes": [box]}},
            ]}
            return next(r for r in qc.evaluate_layout_qc(layout) if r[0] == "all text inside safe area")

        good = {"text": "الصمت", "kind": "headline", "x": 60, "y": 320, "w": 300, "h": 100, "clipped": False}
        self.assertEqual(check(good)[1], "PASS")
        for change in (
            {"x": 59},
            {"x": 721},
            {"y": 311},
            {"x": -20},
            {"y": 1500},
            {"clipped": True},
            {"kind": "content", "x": 30},
            {"kind": "caption", "y": 1490},
        ):
            with self.subTest(change=change):
                result = check({**good, **change})
                self.assertEqual(result[1], "FAIL")
                self.assertIn("4.5s", result[2])

    def test_playwright_long_arabic_headlines_wrap_and_track_safely(self):
        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:
            if os.environ.get("CI") == "true":
                self.fail(f"playwright not installed: {exc}")
            self.skipTest(f"playwright not installed: {exc}")

        headlines = [
            "لماذا الصمت يجعلك الأقوى في أي نقاش؟",
            "من الصمت تربك الطرف الآخر",
            "رد الفعل السريع مقابل الحضور الهادئ",
            "تعلّم كيف تستمع بعناية قبل أن تجيب في كل اجتماع عمل مهم مع فريقك",
            "كيف تقول I would be happy to help في العمل؟",
        ]
        scenes, captions = [], []
        dur = 3.0
        for i, headline in enumerate(headlines):
            words = headline.split()
            start = i * dur
            step = (dur - 0.4) / len(words)
            timed = [{"text": w, "start": start + 0.2 + j * step, "end": start + 0.2 + (j + 1) * step}
                     for j, w in enumerate(words)]
            scenes.append({
                "type": "hook" if i == 0 else ("compare" if i == 2 else "quote"),
                "title": headline,
                "subtitle": "الصمت الواثق يصنع الفرق",
                "bad_label": "الخطأ",
                "good_label": "الأفضل",
                "bad": "الرد السريع",
                "good": "الحضور الهادئ",
                "dur": dur,
                "narr": headline,
            })
            captions.append({"start": start + 0.1, "end": start + dur - 0.1, "words": timed})

        cfg = {
            "name": "v3-long-headlines",
            "title": "فن الصمت",
            "template": "pro",
            "style": "cinematic_dark",
            "pack": "mind",
            "fps": 30,
            "scenes": scenes,
            "captions": captions,
        }
        scene_engine.plan_scenes(cfg)
        styles.resolve_style_runtime(cfg, cache_root=ROOT / ".cache", root_dir=ROOT, download_fonts=False)

        samples = []
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                pg = browser.new_page(viewport={"width": 1080, "height": 1920})
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                pg.goto((ROOT / "templates" / "pro.html").as_uri())
                pg.wait_for_function("window.READY===true", timeout=15000)

                for i, headline in enumerate(headlines):
                    with self.subTest(headline=headline):
                        tracked = set()
                        stable = None
                        font_sizes = set()
                        times = [i * dur + k * 0.1 for k in range(30)]
                        for t in times:
                            pg.evaluate("(t) => setT(t)", t)
                            data = pg.evaluate("""() => {
                              const box = e => { const r=e.getBoundingClientRect();
                                return {x:r.left,y:r.top,right:r.right,bottom:r.bottom,w:r.width,h:r.height}; };
                              const h=document.querySelector('[data-v3-head]');
                              return {
                                safety:getTextSafetyBoxes(), head:box(h),
                                fs:parseFloat(getComputedStyle(h).fontSize),
                                spacing:getComputedStyle(h).letterSpacing,
                                direction:getComputedStyle(h).direction,
                                camera:getComputedStyle(document.getElementById('camera')).transform,
                                hero:getComputedStyle(document.getElementById('hero')).transform,
                                stage:getComputedStyle(document.querySelector('[data-v3-stage]')).transform,
                                words:Array.from(h.querySelectorAll('.v3-hw')).map((e,j)=>{
                                  const inner=e.querySelector('.v3-hw-t');
                                  const dots=Array.from(e.querySelectorAll('.v3-d')).map(d=>({...box(d),display:getComputedStyle(d).display}));
                                  let top=0;
                                  for(let n=e;n&&n!==h;n=n.offsetParent) top+=n.offsetTop;
                                  return {j,text:inner.textContent,top,...box(e),inner:box(inner),dots,
                                    active:e.classList.contains('v3-track-active'),
                                    border:getComputedStyle(e).borderTopColor};
                                })
                              };
                            }""")
                            samples.append({"t": t, "stage_coverage": 0.5, "boxes": [], "text_safety": data["safety"]})
                            words = data["words"]
                            self.assertEqual(" ".join(w["text"] for w in words), headline)
                            self.assertGreaterEqual(data["fs"], 56)
                            self.assertLessEqual(data["fs"], 88)
                            font_sizes.add(data["fs"])
                            for key in ("camera", "hero", "stage"):
                                self.assertEqual(data[key], "none", f"{key} moves headline at {t:.2f}s")
                            if stable is None:
                                stable = data["head"]
                            for key in ("x", "y", "w", "h"):
                                self.assertAlmostEqual(data["head"][key], stable[key], delta=0.5)
                            self.assertEqual(data["direction"], "rtl")
                            self.assertIn(data["spacing"], ("0px", "normal"))

                            lines = []
                            for w in words:
                                if not lines or abs(lines[-1][0]["top"] - w["top"]) >= 18:
                                    lines.append([w])
                                else:
                                    lines[-1].append(w)
                            self.assertGreaterEqual(len(lines), 2)
                            self.assertLessEqual(len(lines), 3)
                            widths = [
                                max(w["right"] for w in line) - min(w["x"] for w in line)
                                for line in lines
                            ]
                            # No orphaned short line beside a much longer one.
                            if i != 4:
                                self.assertGreaterEqual(min(widths), max(widths) * 0.55, f"unbalanced lines: {widths}")

                            active = [w for w in words if w["active"]]
                            self.assertEqual(len(active), 1)
                            a = active[0]
                            tracked.add(a["j"])
                            self.assertNotIn("rgba(0, 0, 0, 0)", a["border"])
                            self.assertLessEqual(a["x"], a["inner"]["x"])
                            self.assertGreaterEqual(a["right"], a["inner"]["right"])
                            self.assertLessEqual(a["y"], a["inner"]["y"])
                            self.assertGreaterEqual(a["bottom"], a["inner"]["bottom"])
                            for d in a["dots"]:
                                self.assertNotEqual(d["display"], "none")
                                self.assertGreaterEqual(d["x"], 60)
                                self.assertLessEqual(d["right"], 1020)
                                self.assertGreaterEqual(d["y"], data["safety"]["top"])
                            for b in data["safety"]["boxes"]:
                                self.assertGreaterEqual(b["x"], 60, f"{t:.2f}s {b}")
                                self.assertLessEqual(b["x"] + b["w"], 1020, f"{t:.2f}s {b}")
                                self.assertGreaterEqual(b["y"], data["safety"]["top"], f"{t:.2f}s {b}")
                                self.assertLessEqual(b["y"] + b["h"], 1565, f"{t:.2f}s {b}")
                                self.assertFalse(b["clipped"], f"{t:.2f}s {b}")
                        self.assertEqual(len(font_sizes), 1)
                        # Tracking visits every word, including words on subsequent lines.
                        self.assertEqual(tracked, set(range(len(headlines[i].split()))))
                        if i == 3:
                            self.assertLess(next(iter(font_sizes)), 88)

                # Prove the browser collector and QC detect a real clipped headline.
                pg.evaluate("""() => {
                  const w=document.querySelector('.v3-hw');
                  w.style.opacity='1';
                  w.style.transform='translateX(-1200px)';
                }""")
                broken = pg.evaluate("getTextSafetyBoxes()")
                bad = qc.evaluate_layout_qc({"console_errors": [], "samples": [
                    {"t": 14.9, "boxes": [], "text_safety": broken}
                ]})
                self.assertEqual(next(r for r in bad if r[0] == "all text inside safe area")[1], "FAIL")
                self.assertEqual(errs, [])
            finally:
                browser.close()

        result = qc.evaluate_layout_qc({"console_errors": [], "samples": samples})
        self.assertEqual(next(r for r in result if r[0] == "all text inside safe area")[1], "PASS")


if __name__ == "__main__":
    unittest.main()
