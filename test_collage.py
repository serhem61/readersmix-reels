import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

import collage
import director
import engine
import media


def sample(text="القهوة بجوار الكتاب", style="auto"):
    cfg = {"template": "pro", "style": style, "dur": 5,
           "scenes": [{"type": "image", "narr": text, "start": 0, "end": 3},
                      {"type": "cta", "narr": "تابعنا", "start": 3, "end": 5}],
           "_tts": {"words": [{"text": "القهوة", "start": .1, "end": .7},
                              {"text": "الكتاب", "start": 1.5, "end": 2.6}]}}
    director.plan_storyboard(cfg)
    return cfg


class CollageTests(unittest.TestCase):
    def test_catalog_is_complete_and_verified(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("unexpected network")):
            collage.sync()
        for key, entry in collage.catalog().items():
            self.assertTrue(entry["creator"])
            self.assertTrue(entry["source"].startswith("https://raw.githubusercontent.com/"))
            with self.assertRaises(ValueError):
                collage.verified(key, entry, b"broken")
        for license_name in ("unknown", "CC BY-NC"):
            with self.assertRaises(ValueError):
                collage.load(key, dict(entry, license=license_name))

    def test_timing_credits_and_fallback(self):
        cfg = sample()
        first, end = cfg["_v4_storyboard"]["beats"]
        self.assertEqual(first["collage"], [{"id": "photos/coffee.png", "at": .1},
                                            {"id": "cutouts/open-book.png", "at": 1.5}])
        self.assertNotIn("collage", end)
        self.assertEqual(len(collage.payload(cfg)), 3)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "credits"
            media.write_attribution(cfg["_attributions"], path)
            for phrase in ("Rachel Michetti", "Microsoft Corporation", "Daniel Eden", "zoomIn.css"):
                self.assertIn(phrase, path.read_text())
        for case in (sample(style="cinematic_dark"), sample("الهاتف يشتت قراءة الكتاب"),
                     sample("بدون قهوة"), sample("فكرة", "animated_characters")):
            self.assertFalse(collage.payload(case))
        with patch.object(collage, "load", side_effect=OSError):
            self.assertFalse(collage.payload(sample()))

    def test_one_renderer_per_auto_scene(self):
        for text, renderer in (
            ("افتح الكتاب", "collage"),
            ("اقرأ الفكرة ثم اشرحها بكلماتك", "editorial"),
            ("البندول يتأرجح", "svg_composer"),
            ("نمو النبات", "svg"),
        ):
            with self.subTest(text=text):
                beat = sample(text)["_v4_storyboard"]["beats"][0]
                self.assertEqual(beat["teaching_intent"]["renderer"], renderer)
                self.assertEqual("collage" in beat, renderer == "collage")
                self.assertEqual("scene_design" in beat, renderer == "editorial")

    def test_extended_assets_and_cinematic_motion(self):
        for text, asset in (("باحث في المختبر", "scientist"), ("قط صغير", "cat"),
                            ("تحت المجهر", "microscope"), ("الهوائي", "satellite-antenna"),
                            ("السينما فن", "movie-camera")):
            with self.subTest(text=text):
                beat = sample(text)["_v4_storyboard"]["beats"][0]
                self.assertIn("cutouts/" + asset + ".png", beat["teaching_intent"]["skills"])
                self.assertEqual(beat.get("collage_motion") == "dolly", asset == "movie-camera")

    def test_discovery_context_and_motion(self):
        for text, expected, excluded in (
            ("قمر صناعي", "satellite", "full-moon"),
            ("كوكب زحل", "ringed-planet", "globe-showing-europe-africa"),
            ("رائد الفضاء", "astronaut", "satellite"),
            ("يراقب رائد الفضاء كوكب زحل", "ringed-planet", "milky-way"),
            ("رائد أعمال", None, "astronaut"),
            ("قرص دواء", None, "computer-disk"),
        ):
            with self.subTest(text=text):
                pieces = sample(text)["_v4_storyboard"]["beats"][0].get("collage", [])
                ids = {p["id"] for p in pieces}
                self.assertNotIn(f"cutouts/{excluded}.png", ids)
                if expected:
                    self.assertIn(f"cutouts/{expected}.png", ids)
        for text, motion in (("يدور القمر حول الأرض", "orbit"), ("القمر والأرض", None)):
            self.assertEqual(sample(text)["_v4_storyboard"]["beats"][0].get("collage_motion"), motion)

    def test_meaning_drives_paper_layout_and_attribution(self):
        for text, layout in (
            ("التقط المصور صورة", "photographer"),
            ("تحمل الحمامة رسالة", "flight"),
            ("افتح الكتاب فتظهر مدينة", "storybook"),
            ("يرن المنبه", "echo"),
            ("نفحص الشبكية تحت المجهر", "lens"),
            ("يرصد هابل المجرات", "launch"),
        ):
            with self.subTest(text=text):
                cfg = sample(text)
                design = cfg["_v4_storyboard"]["beats"][0]["paper_design"]
                self.assertEqual(design["layout"], layout)
                if layout == "flight":
                    self.assertEqual(set(design["scenery"]), {"cutouts/cloud.png", "cutouts/mountain.png"})
                    for key in design["scenery"]:
                        self.assertIn(key, collage.payload(cfg))
                        self.assertIn(key, [x["title"] for x in cfg["_attributions"]])

    def test_paper_wipe_and_word_reveal_are_seekable(self):
        cfg = sample()
        cfg["dur"] = 7
        cfg.pop("_v4_storyboard")
        cfg["scenes"] = [
            {"type": "image", "narr": "التقط المصور صورة", "start": 0, "end": 2},
            {"type": "image", "narr": "تحمل الحمامة رسالة", "start": 2, "end": 5},
            {"type": "cta", "narr": "تابعنا", "start": 5, "end": 7}]
        cfg["_tts"]["words"] = [
            {"text": word, "start": start, "end": start + .45}
            for word, start in zip("التقط المصور صورة تحمل الحمامة رسالة".split(),
                                   (0, .6, 1.3, 2, 2.7, 3.6))]
        director.plan_storyboard(cfg)
        with sync_playwright() as pw:
            browser, page, errors = engine._open_page(pw, cfg)
            try:
                poses = []
                for t in (2.15, 4, 6, 2.15):
                    page.evaluate("(t)=>setT(t)", t)
                    clip = page.locator("#v4-slot-curr").evaluate("el=>el.style.clipPath")
                    if t == 2.15:
                        self.assertTrue(clip.startswith("polygon("))
                        poses.append(clip)
                    else:
                        self.assertEqual(clip, "")
                    if t != 6:
                        opacity = page.locator(".v4-kword").last.evaluate("el=>el.style.opacity")
                        self.assertEqual(opacity, "1" if t == 4 else "0")
                self.assertEqual(poses[0], poses[1])
                self.assertFalse(errors)
            finally:
                browser.close()

    def test_orbit_depth_and_reverse_seek(self):
        with sync_playwright() as pw:
            browser, page, errors = engine._open_page(pw, sample("يدور القمر حول الأرض"))
            try:
                moon = page.locator('[data-piece="cutouts/full-moon.png"]')
                earth = page.locator('[data-piece="cutouts/globe-showing-europe-africa.png"]')
                self.assertGreater(float(earth.evaluate("el=>el.style.opacity")), .5)
                poses = []
                for t in (.65, 2.2, .65):
                    page.evaluate("(t)=>setT(t)", t)
                    poses.append(moon.evaluate("el=>[el.style.zIndex,el.style.transform]"))
                self.assertEqual([pose[0] for pose in poses], ["3", "1", "3"])
                self.assertEqual(poses[0], poses[2])
                self.assertFalse(errors)
            finally:
                browser.close()

    def test_paper_highlighting_keeps_arabic_type_stable(self):
        with sync_playwright() as pw:
            browser, page, errors = engine._open_page(pw, sample("يدور القمر حول الأرض"))
            try:
                sizes = set()
                for t in (.2, 1, 1.6, 2.5):
                    page.evaluate("(t)=>setT(t)", t)
                    self.assertFalse(page.evaluate("getTextSafetyBoxes().boxes[0].clipped"))
                    sizes.add(page.locator("#v4-kinetic-text").evaluate("el=>el.style.fontSize"))
                self.assertEqual(len(sizes), 1)
                self.assertFalse(errors)
            finally:
                browser.close()

    def test_film_uses_decoded_assets_and_resets_on_cta(self):
        with sync_playwright() as pw:
            browser, page, errors = engine._open_page(pw, sample("السينما فن"))
            try:
                reel = page.locator(".paper-reel")
                poses = []
                for t in (1, 2, 4, 1):
                    page.evaluate("(t)=>setT(t)", t)
                    if t == 4:
                        self.assertEqual(page.locator(".paper-shot").count(), 0)
                        self.assertFalse(reel.first.is_visible())
                        continue
                    self.assertEqual(reel.count(), 2)
                    self.assertTrue(page.locator(".paper-reel img").evaluate_all(
                        "els=>els.length>0 && els.every(el=>el.src.startsWith('data:image/') && el.naturalWidth)"))
                    poses.append(reel.evaluate_all("els=>els.map(el=>el.style.transform)"))
                self.assertNotEqual(poses[0], poses[1])
                self.assertEqual(poses[0], poses[2])
                self.assertFalse(errors)
            finally:
                browser.close()

    def test_first_headline_measured_with_arabic_font(self):
        cfg = sample("باحث في المختبر يفحص العينة تحت المجهر")
        with sync_playwright() as pw:
            browser, page, errors = engine._open_page(pw, cfg)
            try:
                page.evaluate("document.fonts.ready")
                initial = page.evaluate("getTextSafetyBoxes().boxes[0]")
                self.assertFalse(initial["clipped"])
                self.assertGreaterEqual(initial["y"], 312)
                self.assertLessEqual(initial["h"], 228)
                page.evaluate("setT(1); setT(0)")
                self.assertEqual(initial, page.evaluate("getTextSafetyBoxes().boxes[0]"))
                self.assertFalse(errors)
            finally:
                browser.close()

    def test_pro_camera_and_reverse_seek(self):
        with sync_playwright() as pw:
            browser, page, errors = engine._open_page(pw, sample())
            try:
                previous = None
                for t in (.7, 1.67, 3.2, 4, 1.67):
                    page.evaluate("(t)=>setT(t)", t)
                    if t == .7:
                        self.assertEqual(page.locator(".paper-detail").evaluate("el=>el.style.opacity"), "0")
                    if t == 1.67:
                        pose = page.locator(".paper-world *").evaluate_all(
                            "els => els.map(el => [getComputedStyle(el).transform, getComputedStyle(el).opacity])")
                        frame = Image.open(io.BytesIO(page.screenshot()))
                        if previous is not None:
                            self.assertEqual(previous[0], pose)
                            # Chromium can re-rasterize antialiased edges after remounting.
                            diff = ImageChops.difference(previous[1], frame)
                            self.assertLess(max(ImageStat.Stat(diff).mean), 1)
                        previous = pose, frame
                        self.assertEqual(page.locator(".paper-detail img").evaluate(
                            "el=>getComputedStyle(el).animationName"), "zoomIn")
                    if t == 4:
                        self.assertEqual(page.locator(".paper-world").count(), 0)
                self.assertFalse(errors)
            finally:
                browser.close()
