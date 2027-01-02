#!/usr/bin/env python3
"""Real-behavior tests for Readers Mix Reels v4 Continuous World Engine."""
from __future__ import annotations

import json
import os
import re
import tempfile
import unittest
from pathlib import Path

import audio
import director
import scene_engine
import styles
import tts
import writer

ROOT = Path(__file__).resolve().parent


class TestV4DirectorAndSchema(unittest.TestCase):
    def test_beat_timing_matches_normalized_arabic_tokens(self):
        words = [
            {"text": "إقرأْ", "start": 0.1},
            {"word": "كل", "start": 0.4},
            {"text": "يوم", "start": 0.8},
            {"text": "ثم استرح", "start": 2.7},
        ]
        ranges = director._align_clauses_to_time(
            ["اقرأ كل يوم،", "ثم استرح"], 0.0, 4.0, words
        )
        self.assertEqual(ranges, [(0.0, 2.7), (2.7, 4.0)])

    def test_beat_timing_repeated_words_align_in_order(self):
        words = [
            {"text": "اقرأ", "start": 0.1},
            {"text": "كل", "start": 0.4},
            {"text": "يوم", "start": 0.6},
            {"text": "اقرأ كتابا", "start": 2.5},
        ]
        self.assertEqual(director._align_clauses_to_time(
            ["اقرأ كل يوم", "اقرأ كتابا"], 0.0, 4.0, words
        ), [(0.0, 2.5), (2.5, 4.0)])

    def test_beat_timing_mismatched_tokens_use_proportional_fallback(self):
        words = [
            {"text": "مختلف", "start": 0.1},
            {"text": "عن", "start": 0.8},
            {"text": "النص", "start": 2.7},
            {"text": "الأصلي", "start": 3.0},
        ]
        self.assertEqual(director._align_clauses_to_time(
            ["اقرأ كل يوم", "ثم استرح"], 0.0, 4.0, words
        ), [(0.0, 2.7), (2.7, 4.0)])

    def test_storyboard_skips_malformed_word_timestamps(self):
        cfg = {
            "scenes": [
                {"type": "hook", "narr": "اقرأ كل يوم", "start": 0, "end": 2},
                {"type": "cta", "narr": "تابعنا الآن", "start": 2, "end": 4},
            ],
            "_tts": {"words": [
                {"start": None, "text": "اقرأ"},
                {"start": "invalid", "text": "كل"},
                {"start": float("inf"), "text": "يوم"},
                {"start": 2.0, "text": "تابعنا"},
                {"start": 2.5, "text": "الآن"},
            ]},
        }
        beats = director.plan_storyboard(cfg)["beats"]
        self.assertEqual([(b["start"], b["end"]) for b in beats], [(0, 2), (2, 4)])

    def test_beat_timing_remains_inside_short_scene(self):
        clauses = ["أول خطوة", "ثاني خطوة", "آخر خطوة"]
        words = [{"start": 10.95, "end": 10.99}] * 6
        ranges = director._align_clauses_to_time(clauses, 10.0, 11.0, words)
        self.assertEqual(len(ranges), 3)
        self.assertEqual(ranges[0][0], 10.0)
        self.assertEqual(ranges[-1][1], 11.0)
        for start, end in ranges:
            self.assertTrue(10.0 <= start < end <= 11.0)
        self.assertEqual([end for _, end in ranges[:-1]], [start for start, _ in ranges[1:]])

    def test_beat_timing_uses_next_spoken_word_boundary(self):
        words = [{"start": t} for t in (0.1, 0.4, 2.1, 2.4, 3.5, 3.8)]
        ranges = director._align_clauses_to_time(
            ["أول خطوة", "ثاني خطوة", "آخر خطوة"], 0.0, 5.0, words
        )
        self.assertEqual(ranges, [(0.0, 2.1), (2.1, 3.5), (3.5, 5.0)])

    def test_beat_timing_fallback_with_invalid_timestamps(self):
        for words in (None, [{"start": "invalid"}] * 3, [{"start": float("nan")}] * 3):
            with self.subTest(words=words):
                ranges = director._align_clauses_to_time(["أول", "ثاني", "ثالث"], 0.0, 0.3, words)
                self.assertEqual(ranges[0][0], 0.0)
                self.assertEqual(ranges[-1][1], 0.3)
                self.assertTrue(all(a < b for a, b in ranges))
                self.assertEqual([b for _, b in ranges[:-1]], [a for a, _ in ranges[1:]])

    def test_metaphor_catalog_and_lexicon_scale_and_js_parity(self):
        self.assertGreaterEqual(len(director.METAPHOR_CATALOG), 40)
        self.assertGreaterEqual(len(director.ARABIC_METAPHOR_LEXICON), 300)
        js_src = (ROOT / "templates" / "v4_metaphors.js").read_text(encoding="utf-8")
        for m in director.METAPHOR_CATALOG:
            self.assertRegex(
                js_src,
                rf"\b{re.escape(m)}\s*\(",
                f"Metaphor {m!r} missing renderer in templates/v4_metaphors.js",
            )

    def test_fallback_whole_word_mapping_and_no_substring_bugs(self):
        # Arabic semantic accuracy with proclitics/suffixes
        cases = [
            ("ماذا يحدث لعقلك كل يوم", "brain"),
            ("تنشط خلايا الدماغ وتبني الوصلات العصبية", "neurons"),
            ("ترفع تركيزك بدقة", "lens_target"),
            ("تقوي ذاكرتك الحديدية", "vault_lock"),
            ("حل أصعب المشكلات", "knot_untangle"),
            ("الصمت والهدوء العميق", "water_ripples"),
            ("ادخار أموالك وبناء الثروة", "money_growth"),
        ]
        for text, expected in cases:
            ranked = director.score_metaphors_for_text(text)
            top3 = [m for m, _ in ranked[:3]]
            self.assertIn(expected, top3, f"Expected {expected!r} in top 3 for {text!r}, got {top3}")

        # No substring collision ("happy" contains "app" -> must NOT trigger phone_distraction)
        ranked_happy = director.score_metaphors_for_text("I feel happy today")
        self.assertNotIn("phone_distraction", [m for m, _ in ranked_happy])

    def test_zero_invented_numbers_gate_in_storyboard_and_fallback(self):
        cfg = {
            "template": "pro",
            "title": "قوة الهدوء",
            "scenes": [
                {"type": "hook", "title": "قوة الهدوء", "narr": "الهدوء يمنحك وضوحًا في التفكير.", "start": 0.0, "end": 3.5},
                {"type": "stat", "title": "أثر الصمت", "narr": "الصمت يجعل حضورك أقوى بلا أرقام.", "start": 3.5, "end": 7.0},
                {"type": "cta", "title": "تابع ريدرز ميكس", "narr": "تابع ريدرز ميكس اليوم.", "start": 7.0, "end": 9.5},
            ],
            "storyboard": [
                {
                    "scene_index": 0,
                    "text_span": "الهدوء يمنحك وضوحًا",
                    "metaphor": "brain",
                    "params": {"number": "100%", "label": "نجاح 99%"},
                    "camera": {"move": "push_in", "zoom": 1.1},
                    "transition": "slam_in",
                },
                {
                    "scene_index": 1,
                    "text_span": "الصمت يجعل حضورك أقوى",
                    "metaphor": "stat_callout",
                    "params": {"number": "100", "unit": "%"},
                    "camera": {"move": "push_in"},
                    "transition": "morph",
                },
            ],
        }
        sb = director.plan_storyboard(cfg)
        b0, b1 = sb["beats"][0], sb["beats"][1]
        self.assertNotIn("number", b0["params"])
        self.assertNotIn("label", b0["params"])
        self.assertNotEqual(b1["metaphor"], "stat_callout")
        self.assertNotIn("number", b1["params"])

    def test_real_script_numbers_and_half_hour_clock_preserved(self):
        cfg = {
            "template": "pro",
            "title": "القراءة والادخار",
            "scenes": [
                {"type": "hook", "title": "نصف ساعة يوميًا", "narr": "ماذا يحدث لعقلك لو قرأت نصف ساعة كل يوم؟", "start": 0.0, "end": 4.0},
                {"type": "stat", "title": "قاعدة 20 بالمئة", "value": 20, "suffix": "%", "narr": "ادخر 20 بالمئة من دخلك.", "start": 4.0, "end": 7.5},
                {"type": "cta", "title": "تابعنا", "narr": "تابع ريدرز ميكس.", "start": 7.5, "end": 10.0},
            ],
        }
        sb = director.plan_storyboard(cfg)
        self.assertEqual(sb["beats"][0]["params"].get("clock_minutes"), 30)
        self.assertEqual(sb["beats"][1]["metaphor"], "stat_callout")
        self.assertEqual(sb["beats"][1]["params"].get("number"), "20%")

    def test_storyboard_validation_drops_invalid_and_clamps_camera(self):
        self.assertIsNone(director.validate_storyboard_entry("bad"))
        self.assertIsNone(director.validate_storyboard_entry({"metaphor": "nonexistent_widget"}))
        valid = director.validate_storyboard_entry({
            "scene_index": 0,
            "metaphor": "neurons",
            "camera": {"move": "push_in", "zoom": 9.9, "pan_x": 999, "tilt": -99},
            "transition": "swipe_left",  # invalid -> stripped
            "sfx": ["sparkle", "bogus_sfx"],
        })
        self.assertIsNotNone(valid)
        self.assertLessEqual(valid["camera"]["zoom"], 1.22)
        self.assertLessEqual(valid["camera"]["pan_x"], 36.0)
        self.assertGreaterEqual(valid["camera"]["tilt"], -2.5)
        self.assertEqual(valid["transition"], "")
        self.assertEqual(valid["sfx"], ["sparkle"])

    def test_fallback_splits_long_scenes_and_prevents_repetition(self):
        cfg = {
            "template": "pro",
            "title": "فوائد القراءة",
            "scenes": [
                {"type": "hook", "title": "ماذا يحدث لعقلك؟", "narr": "هل تعلم ماذا يحدث لعقلك لو قرأت نصف ساعة كل يوم؟", "start": 0.0, "end": 5.0},
                {"type": "checklist", "title": "ثلاث فوائد", "narr": "ترفع تركيزك، تقوي ذاكرتك الحديدية، وتضاعف قدرتك الفائقة على حل أصعب المشكلات.", "start": 5.0, "end": 13.0},
                {"type": "cta", "title": "تابعنا", "narr": "تابع ريدرز ميكس اليوم.", "start": 13.0, "end": 16.0},
            ],
        }
        sb = director.plan_storyboard(cfg)
        self.assertGreaterEqual(len(sb["beats"]), 5)
        metas = [b["metaphor"] for b in sb["beats"]]
        self.assertEqual(len(metas), len(set(metas)), f"Repeated metaphors in reel: {metas}")
        self.assertEqual(metas[-1], "cta_arcs")

    def test_writer_schema_preserves_valid_storyboard_without_extra_calls(self):
        self.assertIn('"storyboard"', writer.SYSTEM_PROMPT)
        self.assertNotIn('"mascot"', writer.SYSTEM_PROMPT)
        raw = {
            "title": "قوة القراءة",
            "inferred_goal": "تعليمي",
            "style": "cinematic_dark",
            "pack": "mind",
            "music": "cinematic",
            "scenes": [
                {"type": "hook", "title": "نصف ساعة", "narr": "ماذا يحدث لعقلك لو قرأت نصف ساعة؟", "image_query": "dark brain glow"},
                {"type": "cta", "title": "تابع ريدرز ميكس", "narr": "تابع ريدرز ميكس اليوم."},
            ],
            "storyboard": [
                {"scene_index": 0, "metaphor": "brain", "text_span": "نصف ساعة", "transition": "slam_in"},
                {"scene_index": 0, "metaphor": "invalid_xyz"},
                {"scene_index": 1, "metaphor": "cta_arcs", "transition": "draw_on"},
            ],
        }
        norm = writer.normalize_config(raw, job_id="test-v4", topic="قوة القراءة", duration="short", voice="ar-SA-HamedNeural", music="auto")
        self.assertIn("storyboard", norm)
        self.assertEqual(len(norm["storyboard"]), 2)
        self.assertEqual([e["metaphor"] for e in norm["storyboard"]], ["brain", "cta_arcs"])


class TestV4AudioAndBrowser(unittest.TestCase):
    def test_procedural_v4_sfx_events_build_cleanly(self):
        events = [
            {"k": "hit", "t": 0.05},
            {"k": "whoosh", "t": 0.25},
            {"k": "riser", "t": 0.60, "d": 0.35},
            {"k": "sparkle", "t": 1.10},
            {"k": "tick", "t": 1.40},
            {"k": "thud", "t": 1.70},
            {"k": "click", "t": 2.00},
            {"k": "morph", "t": 2.30},
            {"k": "sonic_logo", "t": 2.70},
            {"k": "cta", "t": 2.85},
        ]
        cfg = {"template": "pro", "dur": 4.0, "endT": 2.7, "pack": "mind", "music": "off", "sfx": "soft"}
        with tempfile.TemporaryDirectory() as td:
            wav = Path(td) / "v4_sfx.wav"
            audio.build(events, cfg, wav)
            self.assertTrue(wav.exists())
            self.assertGreater(wav.stat().st_size, 44000)

    def test_playwright_determinism_safe_areas_and_no_carousel_chrome(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            if os.environ.get("CI"):
                self.fail("playwright not installed in CI")
            self.skipTest("playwright not installed")

        cfg = {
            "name": "test-v4-det",
            "title": "ماذا يحدث لعقلك لو قرأت نصف ساعة يوميًا",
            "template": "pro",
            "style": "cinematic_dark",
            "scenes": [
                {"type": "hook", "title": "ماذا يحدث لعقلك؟", "narr": "هل تعلم ماذا يحدث لعقلك لو قرأت نصف ساعة كل يوم؟"},
                {"type": "image", "title": "وصلات عصبية", "narr": "القراءة اليومية تنشط خلايا الدماغ وتبني آلاف الوصلات العصبية الجديدة."},
                {"type": "cta", "title": "تابع ريدرز ميكس", "narr": "تابع ريدرز ميكس وابدأ رحلتك اليوم!"},
            ],
        }
        styles.resolve_style_runtime(cfg, cache_root=ROOT / ".cache", root_dir=ROOT, download_fonts=False)
        cfg["_tts"] = tts._offline_fallback(cfg["scenes"])
        cfg["captions"] = cfg["_tts"]["captions"]
        scene_engine.sync_scene_timings(cfg)

        with sync_playwright() as p:
            browser = p.chromium.launch(
                args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"]
            )
            pg = browser.new_page(viewport={"width": 1080, "height": 1920})
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
            pg.goto((ROOT / "templates" / "pro.html").as_uri())
            pg.wait_for_function("window.READY===true", timeout=15000)

            # 1. Determinism: exact same frame bytes at t=2.25 after seeking away and back
            pg.evaluate("setT(2.25)")
            shot_a = pg.screenshot(type="png")
            pg.evaluate("setT(6.50)")
            pg.evaluate("setT(2.25)")
            shot_b = pg.screenshot(type="png")
            self.assertEqual(shot_a, shot_b, "setT(t) must be 100% deterministic across seeks")

            # 2. No slide counter (1/3 etc.) anywhere in visible text
            body_txt = pg.evaluate("document.body.innerText")
            self.assertNotRegex(body_txt, r"\b\d+/\d+\b", f"Found slide counter in v4 DOM: {body_txt}")

            # 3. Safe areas & zero clipped text across all beats
            for b in cfg["_v4_storyboard"]["beats"]:
                t_mid = (b["start"] + b["end"]) / 2.0
                pg.evaluate(f"setT({t_mid:.3f})")
                safety = pg.evaluate("window.getTextSafetyBoxes()")
                cov = pg.evaluate("window.getStageCoverage()")
                self.assertGreaterEqual(cov, 0.35, f"Low stage coverage at t={t_mid}: {cov}")
                for box in safety["boxes"]:
                    self.assertFalse(box["clipped"], f"Clipped text at t={t_mid}: {box}")
                    self.assertGreaterEqual(box["x"], 60, f"Left safe violation: {box}")
                    self.assertLessEqual(box["x"] + box["w"], 1020, f"Right safe violation: {box}")
                    self.assertGreaterEqual(box["y"], 312, f"Top safe violation: {box}")
                    self.assertLessEqual(box["y"] + box["h"], 1565, f"Bottom safe violation: {box}")

            self.assertEqual(errs, [], f"Console/page errors: {errs}")
            browser.close()


    def test_kinetic_headline_tracks_actual_spoken_word_and_pauses(self):
        from playwright.sync_api import sync_playwright
        cfg = {
            "template": "pro", "dur": 4,
            "scenes": [{"type": "hook", "narr": "اقرأ كل يوم", "start": 0, "end": 4}],
            "_tts": {"words": [
                {"text": "إقرأْ", "start": 0.2, "end": 0.6},
                {"word": "كل", "start": 2.0, "end": 2.2},
                {"text": "يوم", "start": 2.3, "end": 3.8},
            ]},
        }
        director.plan_storyboard(cfg)
        styles.resolve_style_runtime(cfg, cache_root=ROOT / ".cache", root_dir=ROOT, download_fonts=False)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                pg = browser.new_page(viewport={"width": 1080, "height": 1920})
                pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                pg.goto((ROOT / "templates" / "pro.html").as_uri())
                pg.wait_for_function("window.READY===true", timeout=15000)
                for t, expected in [(2.1, ["كل"]), (0.4, ["اقرأ"]), (1.5, []), (3.0, ["يوم"]), (2.1, ["كل"])]:
                    pg.evaluate("(t) => setT(t)", t)
                    self.assertEqual(pg.locator(".v4-kword.tracked").all_text_contents(), expected)
            finally:
                browser.close()

    def test_stickman_canvas_moves_and_falls_back_deterministically(self):
        from playwright.sync_api import sync_playwright
        import hashlib
        anim = styles.normalize_scene_animation({
            "type": "image", "animation": {
                "bg": "room",
                "characters": [{"id": "c1", "kind": "stickman", "x": 0.5}],
                "actions": [{"char": "c1", "action": "walk", "start": 0, "end": 1,
                             "from_x": 0.3, "to_x": 0.7}],
            }
        })
        self.assertEqual(anim["characters"][0]["kind"], "stickman")
        cfg = {"template": "pro", "resolved_style": "animated_characters", "dur": 8,
               "scenes": [{"type": "image", "narr": "خطوة نحو المعرفة", "start": 0,
                           "end": 4, "animation": anim, "_use_animation": True},
                          {"type": "image", "narr": "واصل التعلم", "start": 4, "end": 8}]}
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                pg = browser.new_page(viewport={"width": 1080, "height": 1920})
                pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                pg.goto((ROOT / "templates" / "pro.html").as_uri())
                pg.wait_for_function("window.READY===true", timeout=15000)
                hashes = []
                for t in (0.5, 2.5, 5.0, 0.5):
                    pg.evaluate("(t) => setT(t)", t)
                    if t == 5.0:
                        self.assertFalse(pg.locator("#anim-canvas").is_visible())
                        self.assertTrue(pg.locator("#v4-camera").is_visible())
                        continue
                    self.assertTrue(pg.locator("#anim-canvas").is_visible())
                    self.assertFalse(pg.locator("#v4-camera").is_visible())
                    data = pg.locator("#anim-canvas").evaluate("(el) => el.toDataURL()")
                    self.assertGreater(len(data), 10000)
                    hashes.append(hashlib.sha256(data.encode()).hexdigest())
                self.assertNotEqual(hashes[0], hashes[1])
                self.assertEqual(hashes[0], hashes[2])
                # A mid-frame exception must not poison the next seek.
                pg.evaluate("""() => {
                    window.originalRenderStage = AnimEngine.renderStage;
                    AnimEngine.renderStage = (ctx) => {
                        ctx.save(); ctx.translate(500, 400);
                        ctx.globalAlpha = 0.1;
                        throw new Error("synthetic failure");
                    };
                    setT(1.5);
                }""")
                self.assertFalse(pg.locator("#anim-canvas").is_visible())
                self.assertTrue(pg.locator("#v4-camera").is_visible())
                pg.evaluate("""() => {
                    AnimEngine.renderStage = window.originalRenderStage;
                    setT(0.5);
                }""")
                self.assertTrue(pg.locator("#anim-canvas").is_visible())
                data = pg.locator("#anim-canvas").evaluate("(el) => el.toDataURL()")
                self.assertEqual(hashes[0], hashlib.sha256(data.encode()).hexdigest())
            finally:
                browser.close()

    def test_editorial_composition_varies_and_caption_hides_during_pause(self):
        from playwright.sync_api import sync_playwright
        cfg = {
            "template": "pro", "dur": 12,
            "scenes": [
                {"type": "hook", "narr": "اقرأ كل يوم", "start": 0, "end": 4},
                {"type": "image", "narr": "المعرفة توسع مداركك", "start": 4, "end": 8},
                {"type": "image", "narr": "التفكير يصنع الفرق", "start": 8, "end": 12},
            ],
            "storyboard": [
                {"scene_index": 0, "metaphor": "brain", "text_span": "اقرأ كل يوم"},
                {"scene_index": 1, "metaphor": "seed_tree", "text_span": "المعرفة توسع مداركك"},
                {"scene_index": 2, "metaphor": "road_fork", "text_span": "التفكير يصنع الفرق"},
            ],
            "captions": [{"text": "اقرأ كل يوم", "start": 0.2, "end": 1.0}],
        }
        # This test isolates renderer geometry, not semantic ranking. Use explicit
        # renderer fixtures after planning so the director can evolve independently.
        director.plan_storyboard(cfg)
        for beat, metaphor in zip(cfg["_v4_storyboard"]["beats"], ("brain", "seed_tree", "road_fork")):
            beat["metaphor"] = metaphor
            beat.pop("scene_design", None)
            beat.pop("collage", None)
            beat["params"] = {}
        styles.resolve_style_runtime(cfg, cache_root=ROOT / ".cache", root_dir=ROOT, download_fonts=False)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                pg = browser.new_page(viewport={"width": 1080, "height": 1920})
                pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                pg.goto((ROOT / "templates" / "pro.html").as_uri())
                pg.wait_for_function("window.READY===true", timeout=15000)
                pg.evaluate("setT(0.5)")
                self.assertTrue(pg.locator("#v4-caption-pill").is_visible())
                pg.evaluate("setT(2)")
                self.assertFalse(pg.locator("#v4-caption-pill").is_visible())
                self.assertNotIn("caption", [b["kind"] for b in pg.evaluate("getTextSafetyBoxes().boxes")])
                transforms = []
                alignments = []
                families = []
                lights = []
                for t in (2, 6, 10, 2):
                    pg.evaluate("(t) => setT(t)", t)
                    transforms.append(pg.locator("#v4-slot-curr").evaluate("(el) => el.style.transform"))
                    families.append(pg.locator("#v4-stage").get_attribute("data-composition"))
                    lights.append(pg.locator("#v4-bg-layer").evaluate("(el) => el.style.backgroundImage"))
                    alignments.append(pg.locator("#v4-kinetic-text").evaluate("(el) => getComputedStyle(el).textAlign"))
                self.assertEqual(families, ["focus", "growth", "journey", "focus"])
                self.assertEqual(alignments, ["center", "center", "right", "center"])
                self.assertTrue(all("radial-gradient" in light for light in lights))
                self.assertEqual(len(set(lights[:3])), 3)
                self.assertEqual(lights[0], lights[3])
                # Camera and light must not jump at a scene boundary.
                def camera_at(t):
                    pg.evaluate("(t) => setT(t)", t)
                    return pg.locator("#v4-camera").evaluate("(el) => Array.from(new DOMMatrix(getComputedStyle(el).transform).toFloat64Array())")
                before, after = camera_at(3.999), camera_at(4.0)
                self.assertLess(max(abs(a - b) for a, b in zip(before, after)), 1.0)
                self.assertEqual(len(set(transforms[:3])), 3)
                pg.evaluate("setT(5)")
                growth_start = pg.locator("#v4-slot-curr").evaluate("(el) => el.style.transform")
                pg.evaluate("setT(7)")
                growth_end = pg.locator("#v4-slot-curr").evaluate("(el) => el.style.transform")
                self.assertNotEqual(growth_start, growth_end)
                self.assertEqual(transforms[0], transforms[3])
            finally:
                browser.close()

    def test_official_logo_svg_silhouette_iou(self):
        """Verify lib/readersmix-logo.svg matches the exact official Readers Mix logo silhouette (IoU >= 0.92)."""
        svg_path = ROOT / "lib" / "readersmix-logo.svg"
        svg_txt = svg_path.read_text(encoding="utf-8")
        # Structural check: exactly 1 circle (dot) + 2 butt-ended 300-deg arcs, no extra rings
        self.assertEqual(len(re.findall(r"<circle\b", svg_txt)), 1)
        self.assertEqual(len(re.findall(r"<path\b", svg_txt)), 2)
        self.assertIn('stroke-linecap="butt"', svg_txt)
        # Watermark in pro.html must reference the single canonical SVG
        pro_html = (ROOT / "templates" / "pro.html").read_text(encoding="utf-8")
        self.assertIn("../lib/readersmix-logo.svg", pro_html)

        official_png = ROOT / "tests" / "fixtures" / "readersmix-logo-official.png"
        self.assertTrue(official_png.is_file(), f"Missing official logo test fixture: {official_png}")

        import numpy as np
        from PIL import Image
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as td:
            rendered = Path(td) / "logo.png"
            with sync_playwright() as p:
                b = p.chromium.launch(args=["--disable-dev-shm-usage", "--disable-gpu"])
                pg = b.new_page(viewport={"width": 400, "height": 400})
                pg.set_content(f'<html><body style="margin:0;background:transparent">{svg_txt.replace("<svg ", "<svg width=400 height=400 ")}</body></html>')
                pg.screenshot(path=str(rendered), omit_background=True)
                b.close()

            def to_mask(path, size=320):
                im = Image.open(path).convert("RGBA")
                m = np.array(im)[:, :, 3] > 128
                ys, xs = np.where(m)
                cropped = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
                w, h = cropped.size
                scale = (size - 16) / max(w, h)
                nw, nh = int(round(w * scale)), int(round(h * scale))
                res = cropped.resize((nw, nh), Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                canvas.paste(res, ((size - nw) // 2, (size - nh) // 2))
                return np.array(canvas)[:, :, 3] > 128

            m_png = to_mask(official_png)
            m_svg = to_mask(rendered)
            iou = float(np.logical_and(m_png, m_svg).sum()) / float(np.logical_or(m_png, m_svg).sum())
            self.assertGreaterEqual(iou, 0.92, f"Logo SVG silhouette IoU too low: {iou:.4f} < 0.92")

    def test_official_logo_is_flat_official_color(self):
        import xml.etree.ElementTree as ET
        root = ET.fromstring((ROOT / "lib" / "readersmix-logo.svg").read_text(encoding="utf-8"))
        tags = [el.tag.split("}")[-1] for el in root.iter()]
        self.assertNotIn("linearGradient", tags)
        self.assertNotIn("radialGradient", tags)
        self.assertNotIn("filter", tags)
        self.assertNotIn("url(", ET.tostring(root, encoding="unicode"))
        for el in root.iter():
            tag = el.tag.split("}")[-1]
            if tag == "circle":
                self.assertEqual(el.attrib.get("fill"), "#62A939")
            elif tag == "path":
                self.assertEqual(el.attrib.get("stroke"), "#62A939")

        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            if os.environ.get("CI"):
                self.fail("playwright not installed in CI")
            self.skipTest("playwright not installed")

        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                pg = browser.new_page(viewport={"width": 1080, "height": 1920})
                cfg = {"template": "pro", "title": "اختبار الشعار", "scenes": [
                    {"type": "cta", "title": "تابع ريدرز ميكس", "narr": "تابع ريدرز ميكس", "start": 0, "end": 4}
                ]}
                pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                pg.goto((ROOT / "templates" / "pro.html").as_uri())
                pg.wait_for_function("window.READY===true", timeout=15000)
                for t in (0.4, 1.2, 3.9):
                    pg.evaluate(f"setT({t})")
                    result = pg.evaluate("""() => {
                      const groups=[...document.querySelectorAll('[data-official-logo="cta"]')];
                      return groups.map(g => ({
                        grad: g.querySelectorAll('linearGradient,radialGradient').length,
                        shapes:[...g.querySelectorAll('circle,path')].map(el => {
                          const cs=getComputedStyle(el);
                          return {tag:el.tagName, fill:cs.fill, stroke:cs.stroke, filter:el.getAttribute('filter')};
                        })
                      }));
                    }""")
                    self.assertGreater(len(result), 0)
                    flat = "rgb(98, 169, 57)"
                    for g in result:
                        self.assertEqual(g["grad"], 0)
                        for sh in g["shapes"]:
                            self.assertIsNone(sh["filter"])
                            if sh["tag"] == "circle":
                                self.assertEqual(sh["fill"], flat)
                                self.assertEqual(sh["stroke"], "none")
                            else:
                                self.assertEqual(sh["stroke"], flat)
                                self.assertEqual(sh["fill"], "none")
                wm = pg.evaluate("""async () => {
                  const img=document.querySelector('#v4-watermark img');
                  await img.decode();
                  const c=document.createElement('canvas'); c.width=100; c.height=100;
                  const x=c.getContext('2d'); x.drawImage(img,0,0,100,100);
                  return {src:img.getAttribute('src'), opacity:getComputedStyle(img).opacity,
                          parentOpacity:getComputedStyle(img.parentElement).opacity,
                          filter:getComputedStyle(img).filter,
                          center:[...x.getImageData(50,52,1,1).data],
                          arc:[...x.getImageData(50,29,1,1).data]};
                }""")
                self.assertEqual(wm["src"], "../lib/readersmix-logo.svg")
                self.assertEqual(wm["opacity"], "1")
                self.assertEqual(wm["parentOpacity"], "1")
                self.assertEqual(wm["filter"], "none")
                self.assertEqual(wm["center"], [98, 169, 57, 255])
                self.assertEqual(wm["arc"], [98, 169, 57, 255])

                # Legacy brand helpers and signal intro must use the same flat color.
                pg.add_script_tag(path=str(ROOT / "templates" / "brand.js"))
                pg.add_script_tag(path=str(ROOT / "templates" / "mascot.js"))
                legacy = pg.evaluate("""async () => {
                  const out=[];
                  for (const mode of ['fallback','mascot']) {
                    const c=document.createElement('canvas'); c.width=400; c.height=400;
                    const x=c.getContext('2d');
                    if(mode==='fallback'){ BRAND.logoImg=null; BRAND.drawLogo(x,200,200,400,'brand'); }
                    else { BRAND.logoImg=null; RMMascot.drawLogoArcs(x,200,200,180,1,1); }
                    const d=x.getImageData(0,0,400,400).data;
                    const colors=new Set();
                    for(let i=0;i<d.length;i+=4){
                      if(d[i+3]===255) colors.add(d[i]+','+d[i+1]+','+d[i+2]);
                    }
                    out.push([...colors]);
                  }
                  return out;
                }""")
                for colors in legacy:
                    self.assertEqual(colors, ["98,169,57"])
            finally:
                browser.close()

    def test_cta_cursor_never_covers_follow_button_text(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            if os.environ.get("CI"):
                self.fail("playwright not installed in CI")
            self.skipTest("playwright not installed")

        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                pg = browser.new_page(viewport={"width": 1080, "height": 1920})
                cfg = {"template": "pro", "title": "تابع ريدرز ميكس", "scenes": [
                    {"type": "cta", "title": "تابع ريدرز ميكس", "narr": "تابع ريدرز ميكس، وابدأ رحلتك اليوم!", "start": 0, "end": 4}
                ]}
                pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                pg.goto((ROOT / "templates" / "pro.html").as_uri())
                pg.wait_for_function("window.READY===true", timeout=15000)

                seen = set()
                after_click = 0
                clicked_edge = 0
                final_cursors = None
                for i in range(80):
                    pg.evaluate(f"setT({i * 0.05:.2f})")
                    rows = pg.evaluate("""() => {
                      const box = el => {
                        const r=el.getBoundingClientRect();
                        return {l:r.left,t:r.top,r:r.right,b:r.bottom};
                      };
                      return [...document.querySelectorAll('[data-cta-button="text"]')].map(text => {
                        const svg=text.ownerSVGElement;
                        const cursor=svg.querySelector('[data-cta-cursor] polygon');
                        const button=svg.querySelector('[data-cta-button="bg"]');
                        let tip=null;
                        if(cursor){
                          const pt=cursor.ownerSVGElement.createSVGPoint();
                          const q=pt.matrixTransform(cursor.getScreenCTM());
                          tip={x:q.x,y:q.y};
                        }
                        const bb=text.getBBox(), bg=button.getBBox();
                        return {
                          label:text.textContent.trim(), text:box(text), button:box(button),
                          cursor:cursor ? box(cursor) : null, tip,
                          local:{l:bb.x,r:bb.x+bb.width,t:bb.y,b:bb.y+bb.height},
                          localButton:{l:bg.x,r:bg.x+bg.width,t:bg.y,b:bg.y+bg.height},
                          opacity:Number(text.parentElement.getAttribute('opacity'))
                        };
                      });
                    }""")
                    self.assertGreater(len(rows), 0, f"CTA missing at {i * .05:.2f}s")
                    for row in rows:
                        seen.add(row["label"])
                        if row["cursor"]:
                            a, b = row["cursor"], row["text"]
                            intersects = a["l"] < b["r"] and a["r"] > b["l"] and a["t"] < b["b"] and a["b"] > b["t"]
                            self.assertFalse(intersects, f"Cursor covers CTA text at {i * .05:.2f}s: {row}")
                            if row["label"] == "تمت المتابعة ✓":
                                after_click += 1
                            if not row["label"].endswith("✓") and row["tip"]:
                                x, y = row["tip"]["x"], row["tip"]["y"]
                                bt = row["button"]
                                if bt["l"] <= x <= bt["r"] and bt["t"] <= y <= bt["b"]:
                                    self.assertGreater(x, row["text"]["r"])
                                    clicked_edge += 1
                        if row["opacity"] > 0.5:
                            a, b = row["local"], row["localButton"]
                            self.assertGreaterEqual(a["l"], b["l"] + 16, str(row))
                            self.assertLessEqual(a["r"], b["r"] - 16, str(row))
                            self.assertGreaterEqual(a["t"], b["t"], str(row))
                            self.assertLessEqual(a["b"], b["b"], str(row))
                        if i == 79:
                            final_cursors = [r for r in rows if r["cursor"] is not None]
                self.assertEqual(seen, {"تابع الآن", "تمت المتابعة ✓"})
                self.assertGreater(after_click, 0)
                self.assertGreater(clicked_edge, 0)
                self.assertEqual(final_cursors, [])
            finally:
                browser.close()

class TestV4NarrationGrounding(unittest.TestCase):
    def plan(self, narration, entries=None, **extra):
        entry = {"scene_index": 0, "metaphor": "stat_callout", "text_span": narration}
        provided = entries if entries is not None else [{}]
        sb = [dict(entry, **e) for e in provided]
        scene = {"type": "stat", "title": narration, "narr": narration, "start": 0, "end": 4}
        scene.update(extra.pop("scene", {}))
        cfg = {"template": "pro", "scenes": [scene], "storyboard": sb}
        cfg.update(extra)
        return cfg, director.plan_storyboard(cfg)["beats"]

    def test_invented_headline_numbers_fall_back_to_narration(self):
        narr = "القراءة اليومية تنشط خلايا الدماغ"
        for invented in ("100 طريقة", "١٠٠ طريقة", "۱۰۰ طريقة", "عشرة أسرار", "مئة فائدة",
                         "ألف فرصة", "مليون نتيجة", "نصف الوقت", "ربع الجهد"):
            with self.subTest(invented=invented):
                _, beats = self.plan(narr, [{"metaphor": "brain", "headline": invented}])
                self.assertEqual(beats[0]["headline"], narr)

    def test_unit_is_derived_from_the_verified_number_context(self):
        _, beats = self.plan("استمر لمدة 100 يوم.", [{"headline": "100 يوم", "params": {"number": 100, "unit": "مليون"}}])
        self.assertEqual(beats[0]["params"]["number"], "100")
        self.assertEqual(beats[0]["params"]["unit"], "يوم")

        _, beats = self.plan("استمر لمدة 100 يوم ثم ادفع 5 دولارات.", [{"params": {"number": 100, "unit": "دولارات"}}])
        self.assertEqual(beats[0]["params"]["unit"], "يوم")

        _, beats = self.plan("الرقم المفضل لديك هو 7.", [{"params": {"number": 7, "unit": "مليون"}}])
        self.assertNotIn("unit", beats[0]["params"])

        _, beats = self.plan("استمر لمدة 100 يوم.", [{"headline": "100 مليون"}])
        self.assertEqual(beats[0]["headline"], "استمر لمدة 100 يوم")

    def test_text_span_must_be_normalized_substring_of_scene_narration(self):
        narr = "هل تعلم ماذا يحدث لعقلك لو قرأت نصف ساعة كل يوم؟"
        _, beats = self.plan(narr, [{"metaphor": "brain", "text_span": "احفظ 1000 دولار في البنك", "headline": "1000 دولار"}])
        self.assertEqual(beats[0]["text_span"], narr)
        self.assertEqual(beats[0]["headline"], director._narration_headline(narr))

        _, beats = self.plan("اقرأ ٣ كتب، ثم استرح.", [{"metaphor": "book_open", "text_span": "اقرأ 3 كتب"}])
        self.assertEqual(beats[0]["text_span"], "اقرأ 3 كتب")

        _, beats = self.plan("اقرأ 110 صفحة.", [{"metaphor": "book_open", "text_span": "10 صفحة"}])
        self.assertEqual(beats[0]["text_span"], "اقرأ 110 صفحة.")

    def test_unsupported_percentage_is_rejected(self):
        narr = "اقرأ 20 صفحة كل يوم وادخر 5 بالمئة"
        _, beats = self.plan(narr, [{
            "headline": "20%",
            "text_span": "اقرأ 20% صفحة كل يوم",
            "params": {
                "number": "20%",
                "unit": "%",
                "label": "٢٠٪",
                "items": ["20 بالمئة", "20 صفحة"],
            },
        }])
        b = beats[0]
        self.assertEqual(b["headline"], director._narration_headline(narr))
        self.assertNotIn("20%", b["headline"])
        self.assertEqual(b["text_span"], narr)
        self.assertEqual(b["params"]["number"], "20")
        self.assertEqual(b["params"]["unit"], "صفحة")
        self.assertNotIn("label", b["params"])
        self.assertEqual(b["params"]["items"], ["20 صفحة"])

        _, beats = self.plan("ادخر 20 بالمئة من دخلك.", [{
            "headline": "ادخر ٢٠٪", "params": {"number": "20%", "unit": "%"}
        }])
        self.assertEqual(beats[0]["headline"], "ادخر ٢٠٪")
        self.assertEqual(beats[0]["params"]["number"], "20%")

    def test_other_scenes_and_titles_cannot_authorize_numbers(self):
        cfg = {
            "scenes": [
                {"type": "hook", "narr": "اقرأ كل يوم", "title": "100 كتاب", "value": 100, "start": 0, "end": 3},
                {"type": "cta", "narr": "تابعنا الآن", "title": "تابعنا خلال 7 أيام", "start": 3, "end": 6, "value": 7},
                {"type": "image", "narr": "ادخر 100 دولار", "start": 6, "end": 9},
            ],
            "storyboard": [
                {"scene_index": 0, "metaphor": "brain", "text_span": "اقرأ كل يوم", "headline": "100 كتاب",
                 "params": {"number": 100, "unit": "كتاب", "label": "مليون", "items": ["ربع"],
                            "clock_minutes": 99, "emphasis": ["100"]}, "emphasis": ["100"]},
            ],
        }
        beats = director.plan_storyboard(cfg)["beats"]
        self.assertEqual(beats[0]["headline"], "اقرأ كل يوم")
        self.assertEqual(beats[0]["params"], {})
        self.assertNotIn("100", beats[0]["emphasis"])
        self.assertEqual(beats[1]["headline"], "تابعنا الآن")

    def test_captions_and_character_text_are_grounded(self):
        narr = "اقرأ كل يوم لتحافظ على تركيزك"
        cfg, _ = self.plan(narr, [{"metaphor": "brain"}],
            captions=[
                {"start": 0, "end": 1, "text": "اقرأ 99 كتاب"},
                {"start": 1, "end": 2, "words": [{"text": "مليون", "start": 1, "end": 2}]},
                {"start": 2, "end": 3, "text": "اقرأ كل يوم"},
            ],
            _tts={"words": [{"word": "٨٨٪", "start": 0, "end": 1}]},
            scene={"animation": {
                "characters": [{"label": "10 أشخاص"}, {"label": "قارئ"}],
                "props": [{"kind": "speech", "text": "نجاح كامل 100%"}],
            }},
        )
        for caption in cfg["captions"]:
            self.assertTrue(director.quantities_supported(director._caption_text(caption), narr))
        self.assertEqual(cfg["captions"][2]["text"], "اقرأ كل يوم")
        self.assertTrue(director.quantities_supported(cfg["_tts"]["words"][0]["word"], narr))
        anim = cfg["scenes"][0]["animation"]
        self.assertEqual(anim["characters"][0]["label"], "")
        self.assertEqual(anim["characters"][1]["label"], "قارئ")
        self.assertEqual(anim["props"][0]["text"], "")

    def test_browser_does_not_render_invented_quantities(self):
        from playwright.sync_api import sync_playwright
        narr = "استمر لمدة 100 يوم"
        cfg, _ = self.plan(narr, [{
            "headline": "100% نجاح",
            "params": {"number": 100, "unit": "مليون"},
        }], captions=[{"start": 0, "end": 4, "text": "ربح 500 دولار"}])
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                pg = browser.new_page(viewport={"width": 1080, "height": 1920})
                pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                pg.goto((ROOT / "templates" / "pro.html").as_uri())
                pg.wait_for_function("window.READY===true")
                pg.evaluate("setT(2)")
                text = pg.locator("#v4-stage").text_content()
                self.assertIn("100", text)
                self.assertIn("يوم", text)
                for bad in ("100%", "مليون", "500"):
                    self.assertNotIn(bad, text)
            finally:
                browser.close()


class SemanticDirectorTests(unittest.TestCase):
    def test_meaning_before_novelty(self):
        from unittest.mock import patch
        with patch.object(director, "score_metaphors_for_text", return_value=[("brain", 6), ("book_open", 1)]):
            self.assertEqual(director.pick_metaphor_deterministic("ذاكرة", "image", {"brain"}, "brain"), "brain")
            self.assertEqual(director.direct_metaphor("ذاكرة", "image", "rocket", set(), None, 0), "brain")

    def test_numbers_and_cta_guard(self):
        self.assertNotEqual(director.direct_metaphor("فكرة", "image", "stat_callout", set(), None, 0), "stat_callout")
        self.assertNotEqual(director.direct_metaphor("فكرة", "image", "cta_arcs", set(), None, 0), "cta_arcs")
        self.assertEqual(director.direct_metaphor("تابعنا", "cta", "brain", set(), None, 0), "cta_arcs")

    def test_auto_mixes_only_authored_character_scenes(self):
        animation = {"bg": "room", "characters": [{"id": "c1", "kind": "cat"}],
                     "actions": [{"char": "c1", "action": "fly"}]}
        cfg = {"title": "قصة", "style": "cinematic_dark", "requested_style": "auto",
               "scenes": [{"type": "image", "narr": "القطة تمشي", "animation": animation},
                          {"type": "stat", "narr": "النسبة 40%", "animation": animation},
                          {"type": "image", "narr": "فكرة أخرى"}]}
        styles.resolve_style_runtime(cfg, download_fonts=False)
        self.assertEqual([s["_use_animation"] for s in cfg["scenes"]], [True, False, False])
        self.assertEqual(cfg["scenes"][0]["animation"]["actions"][0]["action"], "idle")

    def test_legacy_style_preserves_scene_animation(self):
        cfg = {"title": "قصة", "style": "cinematic_dark", "requested_style": "cinematic_dark",
               "scenes": [{"type": "image", "narr": "القطة تمشي",
                           "animation": {"characters": [{"kind": "cat"}]}}]}
        styles.resolve_style_runtime(cfg, download_fonts=False)
        self.assertTrue(cfg["scenes"][0]["_use_animation"])

    def test_hybrid_renderer_switches_in_both_seek_directions(self):
        from pathlib import Path
        import json
        from playwright.sync_api import sync_playwright
        cfg = {"template": "pro", "resolved_style": "cinematic_dark", "dur": 6,
               "scenes": [{"type": "image", "narr": "يمشي", "start": 0, "end": 3,
                           "_use_animation": True,
                           "animation": {"bg": "room", "characters": [{"id": "c1", "kind": "stickman"}]}},
                          {"type": "stat", "narr": "النسبة 40%", "start": 3, "end": 6,
                           "_use_animation": False}]}
        director.plan_storyboard(cfg)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                page = browser.new_page(viewport={"width": 1080, "height": 1920})
                page.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                page.goto((Path(__file__).resolve().parent / "templates" / "pro.html").as_uri())
                page.wait_for_function("window.READY===true")
                for t, character in ((1, True), (4, False), (1, True)):
                    page.evaluate("(t)=>setT(t)", t)
                    self.assertEqual(page.locator("#anim-canvas").is_visible(), character)
                    self.assertEqual(page.locator("#v4-camera").is_visible(), not character)
            finally:
                browser.close()

    def test_long_text_repair_preserves_words_and_seek_state(self):
        from pathlib import Path
        import json
        from playwright.sync_api import sync_playwright
        headline = "المسؤولية والاستمرارية والاستراتيجيات والتحديات والتطورات"
        caption = "كلمة " + "استراتيجيات" * 5
        cfg = {"template": "pro", "resolved_style": "cinematic_dark", "dur": 6,
               "scenes": [{"type": "image", "narr": headline, "start": 0, "end": 3},
                          {"type": "image", "narr": "فكرة أخرى", "start": 3, "end": 6}],
               "captions": [{"text": caption, "start": 0, "end": 2.9}]}
        director.plan_storyboard(cfg)
        cfg["_v4_storyboard"]["beats"][0]["headline"] = headline
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                page = browser.new_page(viewport={"width": 1080, "height": 1920})
                page.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                page.goto((Path(__file__).resolve().parent / "templates" / "pro.html").as_uri())
                page.wait_for_function("window.READY===true")
                page.evaluate("document.fonts.ready")
                def snapshot():
                    page.evaluate("setT(0.5)")
                    return page.evaluate("""() => ({
                        boxes: window.getTextSafetyBoxes(),
                        headline: document.querySelector('#v4-kinetic-text').textContent,
                        caption: document.querySelector('#v4-caption-text').textContent,
                        font: parseFloat(getComputedStyle(document.querySelector('#v4-kinetic-text')).fontSize)
                    })""")
                first = snapshot()
                self.assertEqual(first["headline"], headline)
                self.assertEqual(first["caption"], caption)
                self.assertGreaterEqual(first["font"], 48)
                for box in first["boxes"]["boxes"]:
                    self.assertFalse(box["clipped"], box)
                    self.assertGreaterEqual(box["y"], 312)
                    self.assertLessEqual(box["y"] + box["h"], 1565)
                page.evaluate("setT(4)")
                self.assertEqual(snapshot(), first)
            finally:
                browser.close()

    def test_transition_svg_references_are_local_and_unique(self):
        from pathlib import Path
        import json
        from playwright.sync_api import sync_playwright
        cfg = {"template": "pro", "resolved_style": "cinematic_dark", "dur": 6,
               "scenes": [{"type": "image", "narr": "الذاكرة", "start": 0, "end": 3},
                          {"type": "image", "narr": "النمو", "start": 3, "end": 6}]}
        director.plan_storyboard(cfg)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                page = browser.new_page(viewport={"width": 1080, "height": 1920})
                page.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                page.goto((Path(__file__).resolve().parent / "templates" / "pro.html").as_uri())
                page.wait_for_function("window.READY===true")
                page.evaluate("setT(3.1)")
                result = page.evaluate("""() => {
                    const slots = ['#v4-slot-prev', '#v4-slot-curr'].map(s => document.querySelector(s));
                    const ids = slots.flatMap(s => Array.from(s.querySelectorAll('[id]'), e => e.id));
                    const unresolved = slots.flatMap(s => Array.from(s.querySelectorAll('*')).flatMap(el =>
                        Array.from(el.attributes).flatMap(a =>
                            Array.from(a.value.matchAll(/url\\(#([^)]*)\\)/g), m => m[1])
                        ).filter(id => !s.contains(document.getElementById(id)))
                    ));
                    return { counts: slots.map(s => s.querySelectorAll('[id]').length),
                             duplicate: ids.length !== new Set(ids).size, unresolved };
                }""")
                self.assertTrue(all(n > 0 for n in result["counts"]))
                self.assertFalse(result["duplicate"])
                self.assertEqual(result["unresolved"], [])
            finally:
                browser.close()

    def test_abstract_metaphor_survives_lexical_bias(self):
        from unittest.mock import patch
        with patch.object(director, "score_metaphors_for_text", return_value=[("brain", 6), ("book_open", 1)]):
            self.assertEqual(director.direct_metaphor("التفكير يصنع الفرق", "image", "road_fork", set(), None, 0), "road_fork")
            self.assertEqual(director.direct_metaphor("التفكير يصنع الفرق", "image", "road_fork", {"road_fork"}, "road_fork", 1), "road_fork")
            self.assertEqual(director.direct_metaphor("التفكير يصنع الفرق", "image", "map_pin", set(), None, 0), "brain")

    def test_repeated_word_cannot_inflate_score_without_bound(self):
        single = dict(director.score_metaphors_for_text("عقل"))
        repeated = dict(director.score_metaphors_for_text(" ".join(["عقل"] * 20)))
        self.assertGreater(single["brain"], 0)
        self.assertAlmostEqual(repeated["brain"], single["brain"] * 1.4)

    def test_phrase_matches_whole_words(self):
        from unittest.mock import patch
        with patch.object(director, "ARABIC_METAPHOR_LEXICON", {"كل يوم": [("calendar_streak", 2)]}):
            self.assertEqual(director.score_metaphors_for_text("مشكل يومي"), [])
            self.assertEqual(director.score_metaphors_for_text("كل يوم"), [("calendar_streak", 3.6)])


    def test_editorial_sound_events_respect_silence_and_closing_signature(self):
        from pathlib import Path
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                page = browser.new_page()
                page.goto((Path(__file__).resolve().parent / "templates" / "pro.html").as_uri())
                events = page.evaluate("""() => window.V4World.buildV4Events([
                    {start:0, dur:2, sfx:['hit','whoosh']},
                    {start:2, dur:2, transition:'morph', sfx:[]},
                    {start:4, dur:1, transition:'match_cut', sfx:['whoosh']},
                    {start:5, dur:2, transition:'draw_on', sfx:['morph','click']},
                    {start:7, dur:2, is_cta:true, sfx:['sonic_logo','click']}
                ], 9)""")
                self.assertEqual([e["k"] for e in events], ["hit", "morph", "sonic_logo"])
                self.assertTrue(all(0 <= e["t"] < 9 for e in events))
            finally:
                browser.close()

    def test_narrative_learning_processes_override_generic_icons(self):
        examples = [("تحفظ ثم تنسى كل شيء", "memory_decay"),
                    ("الاسترجاع النشط يثبت المعلومات", "active_recall"),
                    ("راجع على فترات متباعدة", "spaced_review")]
        for text, expected in examples:
            with self.subTest(text=text):
                self.assertEqual(director.pick_metaphor_deterministic(text, "image", set()), expected)
                self.assertEqual(director.direct_metaphor(text, "image", "brain", set(), None, 0), expected)

    def test_narrative_scenes_render_and_change_over_time(self):
        from playwright.sync_api import sync_playwright
        cfg = {"template": "pro", "resolved_style": "cinematic_dark", "dur": 9,
               "scenes": [{"type": "image", "narr": text, "start": i*3, "end": (i+1)*3}
                          for i, text in enumerate(("تحفظ ثم تنسى كل شيء",
                          "الاسترجاع النشط يثبت المعلومات", "راجع على فترات متباعدة"))]}
        director.plan_storyboard(cfg)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                page = browser.new_page(viewport={"width":1080,"height":1920})
                page.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
                page.goto((ROOT/"templates"/"pro.html").as_uri())
                page.wait_for_function("window.READY===true")
                for i, kind in enumerate(("memory_decay","active_recall","spaced_review")):
                    selector = '#v4-slot-curr [data-narrative-scene="'+kind+'"]'
                    page.evaluate("(t)=>setT(t)", i*3+.6)
                    first = page.locator(selector).inner_html()
                    page.evaluate("(t)=>setT(t)", i*3+2.4)
                    self.assertNotEqual(first,page.locator(selector).inner_html())
                    for box in page.evaluate("getTextSafetyBoxes().boxes"):
                        self.assertFalse(box["clipped"],box)
                    page.evaluate("(t)=>setT(t)", i*3+.6)
                    self.assertEqual(first,page.locator(selector).inner_html())
            finally:
                browser.close()



if __name__ == "__main__":
    unittest.main()
