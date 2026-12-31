"""Regression coverage for meaning-first and mixed visual direction."""
import unittest
import director
import styles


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

    def test_manual_semantic_style_does_not_enable_characters(self):
        cfg = {"title": "قصة", "style": "cinematic_dark", "requested_style": "cinematic_dark",
               "scenes": [{"type": "image", "narr": "القطة تمشي",
                           "animation": {"characters": [{"kind": "cat"}]}}]}
        styles.resolve_style_runtime(cfg, download_fonts=False)
        self.assertFalse(cfg["scenes"][0]["_use_animation"])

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
                page.goto((Path(__file__).resolve().parent.parent / "templates" / "pro.html").as_uri())
                page.wait_for_function("window.READY===true")
                for t, character in ((1, True), (4, False), (1, True)):
                    page.evaluate("(t)=>setT(t)", t)
                    self.assertEqual(page.locator("#anim-canvas").is_visible(), character)
                    self.assertEqual(page.locator("#v4-camera").is_visible(), not character)
            finally:
                browser.close()
