#!/usr/bin/env python3
"""Real-behavior tests for v3 Reference-Grade Motion Graphics Engine."""
from __future__ import annotations

import contextlib
import io
import json
import random
import re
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

        # Self-contained copy of the psychology-silence topic, so CI tests both reels.
        psychology_cfg = json.loads('{   "name": "psychology-silence",   "title": "لماذا الصمت الذكي يجعلك الأقوى في أي نقاش؟",   "scenes": [     {       "type": "hook",       "badge": "علم النفس",       "title": "لماذا الصمت يجعلك الأقوى في أي نقاش؟",       "highlight": "الصمت",       "subtitle": "سر نفسي يغير توازن القوة فورًا",       "narr": "لماذا الصمت الذكي يجعلك الأقوى في أي نقاش؟ السر أبسط مما تتخيل."     },     {       "type": "stat",       "badge": "حقيقة نفسية",       "value": 3,       "suffix": " ثوانٍ",       "ring_pct": 0.75,       "title": "من الصمت تربك الطرف الآخر",       "highlight": "تربك",       "subtitle": "الدماغ يكره الفراغ ويحاول ملأه بالحقيقة",       "narr": "ثلاث ثوانٍ فقط من الصمت قبل الرد كافية لإرباك الطرف الآخر."     },     {       "type": "compare",       "badge": "الفرق النفسي",       "bad_label": "رد الفعل السريع",       "bad": "التبرير والدفاع المتوتر فورًا",       "good_label": "الحضور الهادئ",       "good": "توقف قصير ونظرة واثقة قبل الكلام",       "narr": "بدل الدفاع المتوتر فورًا، توقف لحظة وانظر بثقة قبل أن تتكلم."     },     {       "type": "checklist",       "badge": "3 قواعد ذهبية",       "title": "كيف تستخدم الصمت بذكاء",       "highlight": "بذكاء",       "items": [         "توقف ثلاث ثوانٍ بعد السؤال",         "حافظ على تواصل بصري هادئ",         "تكلّم بجمل قصيرة وواضحة"       ],       "narr": "توقف ثلاث ثوانٍ، حافظ على تواصل بصري هادئ، وتكلم بجمل قصيرة."     },     {       "type": "quote",       "badge": "الخلاصة",       "title": "الواثق لا يرفع صوته، بل يترك للصمت هيبته",       "highlight": "هيبته",       "author": "Readers Mix",       "narr": "تذكر دائمًا: الواثق لا يرفع صوته، بل يترك للصمت هيبته."     },     {       "type": "cta",       "title": "جرّبها في نقاشك القادم",       "highlight": "نقاشك القادم",       "cta_text": "تابع Readers Mix للمزيد",       "narr": "جرّب هذه القاعدة اليوم، وتابع ريدرز ميكس للمزيد."     }   ] }')
        psychology_summary = scene_engine.plan_scenes(psychology_cfg)
        psych_archs = [sc["_scene_plan"]["archetype"] for sc in psychology_cfg["scenes"]]
        self.assertEqual(psychology_cfg["name"], "psychology-silence")
        self.assertEqual(len(psych_archs), len(set(psych_archs)), f"Duplicate archetypes in Topic 2: {psych_archs}")
        self.assertGreaterEqual(len(set(psych_archs)), 5)
        self.assertEqual(psych_archs, ["collision", "counter", "compare_stamp", "podium", "flow", "cta_profile"])
        self.assertEqual(biz_cfg["_scene_engine"]["archetype_reuse"], [])
        self.assertEqual(psychology_summary["archetype_reuse"], [])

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

    def test_stat_without_digits_never_uses_numeric_archetype(self):
        variants = [
            {},
            {"value": None},
            {"value": ""},
            {"value": " "},
            {"value": "غير محدد"},
            {"value": False},
            {"value": True},
            {"value": float("nan")},
            {"value": float("inf")},
            {"suffix": "%"},
            {"title": "نسبة التقدم"},
            {"archetype": "counter"},
            {"archetype": "meter_ring"},
        ]
        for extra in variants:
            with self.subTest(extra=extra):
                stat = {"type": "stat", "title": "الهدوء يمنحك القوة", "subtitle": "استمع قبل أن تجيب",
                        "narr": "الاستماع يصنع فرقا في كل حديث", **extra}
                cfg = {"name": "no-number", "scenes": [
                    {"type": "hook", "title": "فن الاستماع"},
                    stat,
                    {"type": "cta", "title": "تابعنا"},
                ]}
                summary = scene_engine.plan_scenes(cfg)
                self.assertFalse(scene_engine.scene_has_number(stat))
                self.assertNotIn(stat["_scene_plan"]["archetype"], ("counter", "meter_ring"))
                self.assertEqual(summary["archetype_reuse"], [])

    def test_real_numbers_still_allow_numeric_archetypes(self):
        for extra in (
            {"value": 0},
            {"value": 3},
            {"value": "2.5"},
            {"value": "40%"},
            {"title": "قاعدة 20 بالمئة"},
            {"subtitle": "انتظر ٣ ثوانٍ"},
            {"narr": "هناك 7 أسباب لذلك"},
        ):
            with self.subTest(extra=extra):
                stat = {"type": "stat", **extra}
                self.assertTrue(scene_engine.scene_has_number(stat))
                cfg = {"name": "number", "scenes": [
                    {"type": "hook", "title": "افتتاح"}, stat, {"type": "cta", "title": "تابعنا"}
                ]}
                scene_engine.plan_scenes(cfg)
                self.assertIn(stat["_scene_plan"]["archetype"], ("counter", "meter_ring"))

    def test_playwright_stat_without_digits_renders_no_invented_number(self):
        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:
            if os.environ.get("CI") == "true":
                self.fail(f"playwright not installed: {exc}")
            self.skipTest(f"playwright not installed: {exc}")

        base = {"type": "stat", "title": "الهدوء يمنحك القوة", "subtitle": "استمع قبل أن تجيب",
                "narr": "الاستماع يصنع فرقا في كل حديث", "dur": 3.0}
        cfg = {
            "name": "v3-no-invented-number", "title": "فن الاستماع", "template": "pro",
            "style": "cinematic_dark", "pack": "mind", "fps": 30,
            "scenes": [
                dict(base),
                dict(base),
                dict(base),
                dict(base, value=None, archetype="meter_ring"),
                {"type": "stat", "title": "قيمة حقيقية", "value": 0, "dur": 3.0},
                {"type": "cta", "title": "تابعنا", "dur": 2.0},
            ],
            "captions": [],
        }
        scene_engine.plan_scenes(cfg)
        styles.resolve_style_runtime(cfg, cache_root=ROOT / ".cache", root_dir=ROOT, download_fonts=False)
        # Simulate stale or external plans that request a numeric layout anyway.
        cfg["scenes"][1]["_scene_plan"]["archetype"] = "counter"
        cfg["scenes"][2]["_scene_plan"]["archetype"] = "meter_ring"
        cfg["scenes"][3]["_scene_plan"]["archetype"] = "counter"

        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                pg = browser.new_page(viewport={"width": 1080, "height": 1920})
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                pg.goto((ROOT / "templates" / "pro.html").as_uri())
                pg.wait_for_function("window.READY===true", timeout=15000)

                for i in range(4):
                    self.assertIsNone(pg.evaluate("(sc) => RMV3.extractExactNumber(sc)", cfg["scenes"][i]))
                    for local in (0.0, 0.2, 0.6, 2.0):
                        with self.subTest(scene=i, time=local):
                            pg.evaluate("(t) => setT(t)", i * 3.0 + local)
                            data = pg.evaluate("""() => {
                              const s=document.querySelector('#hero .v3-scene');
                              return {arch:s.getAttribute('data-arch'), text:s.innerText,
                                      numeric:s.querySelectorAll('.v3-arch-counter,.v3-arch-meter,[data-qc=stat]').length};
                            }""")
                            self.assertEqual(data["arch"], "flow")
                            self.assertEqual(data["numeric"], 0)
                            self.assertIn(base["subtitle"], data["text"])
                            self.assertIsNone(re.search(r"\d", data["text"]), data["text"])

                pg.evaluate("setT(14.0)")
                self.assertEqual(pg.evaluate("document.querySelector('#hero [data-qc=stat]').textContent"), "0")
                checks = pg.evaluate("""() => [
                  {value:'40%'}, {title:'قاعدة 20 بالمئة'}, {subtitle:'انتظر ٣ ثوانٍ'},
                  {narr:'هناك 7 أسباب'}, {value:' '}, {value:false}
                ].map(sc => { const n=RMV3.extractExactNumber(sc); return n ? n.raw : null; })""")
                self.assertEqual(checks, ["40", "20", "3", "7", None, None])
                self.assertEqual(errs, [])
            finally:
                browser.close()

    def test_repeated_comparisons_use_unique_alternatives(self):
        scenes = [
            {"type": "hook", "title": "افتتاح هادئ", "archetype": "step_tile"},
            *[
                {"type": "compare", "bad": "الرد المتسرع", "good": "الاستماع الهادئ", "title": "اختر الهدوء"}
                for _ in range(3)
            ],
            {"type": "cta", "title": "تابعنا"},
        ]
        cfg = {"name": "comparisons", "scenes": scenes}
        summary = scene_engine.plan_scenes(cfg)
        archs = [sc["_scene_plan"]["archetype"] for sc in scenes]
        self.assertEqual(archs[1:3], ["compare_stamp", "collision"])
        self.assertEqual(len(archs), len(set(archs)), archs)
        self.assertEqual(summary["archetype_reuse"], [])

    def test_repeated_checklists_use_unique_alternatives(self):
        scenes = [
            {"type": "hook", "title": "افتتاح هادئ", "archetype": "step_tile"},
            *[
                {"type": "checklist", "title": "نصائح", "items": ["استمع", "تأمل", "أجب"]}
                for _ in range(3)
            ],
            {"type": "cta", "title": "تابعنا"},
        ]
        cfg = {"name": "checklists", "scenes": scenes}
        summary = scene_engine.plan_scenes(cfg)
        archs = [sc["_scene_plan"]["archetype"] for sc in scenes]
        self.assertEqual(archs[1:3], ["checklist", "podium"])
        self.assertEqual(len(archs), len(set(archs)), archs)
        self.assertEqual(summary["archetype_reuse"], [])

    def test_explicit_archetype_hint_cannot_repeat(self):
        scenes = [
            {"type": "hook", "title": "افتتاح", "archetype": "phone"},
            {"type": "quote", "title": "الهدوء قوة", "archetype": "phone"},
            {"type": "image", "title": "فكرة أخرى", "archetype": "flow"},
            {"type": "cta", "title": "تابعنا"},
        ]
        cfg = {"name": "hints", "scenes": scenes}
        scene_engine.plan_scenes(cfg)
        archs = [sc["_scene_plan"]["archetype"] for sc in scenes]
        self.assertEqual(archs[0], "phone")
        self.assertNotEqual(archs[1], "phone")
        self.assertEqual(archs[2], "flow")
        self.assertEqual(len(archs), len(set(archs)), archs)

        for hint in scene_engine.CONCEPT_ARCHETYPES:
            with self.subTest(hint=hint):
                chosen = scene_engine.select_concept_archetype(
                    {"type": "image", "title": "فكرة", "value": 5, "archetype": hint},
                    "story", "", 1, 4, hint, random.Random(1), {hint},
                )
                self.assertNotEqual(chosen, hint)

    def test_long_reel_records_reuse_only_after_exhaustion(self):
        scenes = [
            {"type": "image", "title": f"فكرة", "subtitle": "استمع إلى الآخرين",
             "value": i, "narr": "كل محادثة فرصة للتعلم"}
            for i in range(25)
        ]
        scenes[0]["type"] = "hook"
        scenes.append({"type": "cta", "title": "تابعنا"})
        cfg = {"name": "long-reel", "scenes": scenes}
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            summary = scene_engine.plan_scenes(cfg)
        archs = [sc["_scene_plan"]["archetype"] for sc in scenes]

        # Nine content archetypes are available because every content scene has a number.
        first_nine = archs[:9]
        self.assertEqual(len(set(first_nine)), 9, archs)
        self.assertNotIn("cta_profile", archs[:-1])
        self.assertEqual(archs[-1], "cta_profile")
        self.assertEqual([r["index"] for r in summary["archetype_reuse"]], list(range(9, 25)))
        self.assertIn("all suitable archetypes are exhausted", output.getvalue())

        fallbacks = ("flow", "phone", "step_tile", "podium", "checklist", "collision", "compare_stamp")
        for i, sc in enumerate(scenes):
            plan = sc["_scene_plan"]
            if 9 <= i < 25:
                self.assertIn(archs[i], fallbacks)
                self.assertNotEqual(archs[i], archs[i - 1])
                eligible = [a for a in fallbacks if a != archs[i - 1]]
                self.assertEqual(archs[:i].count(archs[i]), min(archs[:i].count(a) for a in eligible))
                self.assertEqual(plan["archetype_reuse"]["reason"], "suitable_archetypes_exhausted")
                self.assertEqual(summary["scenes"][i]["archetype_reuse"], plan["archetype_reuse"])
            else:
                self.assertNotIn("archetype_reuse", plan)

        # Without numbers, exhaustion happens earlier and never introduces numeric archetypes.
        plain = {"name": "long-plain", "scenes": [
            {"type": "image" if i else "hook", "title": "الهدوء", "archetype": "counter"}
            for i in range(12)
        ] + [{"type": "cta", "title": "تابعنا"}]}
        with contextlib.redirect_stdout(io.StringIO()):
            plain_summary = scene_engine.plan_scenes(plain)
        plain_archs = [sc["_scene_plan"]["archetype"] for sc in plain["scenes"]]
        self.assertFalse(set(plain_archs) & {"counter", "meter_ring"})
        self.assertEqual(len(set(plain_archs[:7])), 7)
        self.assertEqual([r["index"] for r in plain_summary["archetype_reuse"]], list(range(7, 12)))


if __name__ == "__main__":
    unittest.main()
