import tempfile
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

import studio


class StudioTests(unittest.TestCase):
    def test_invalid_input(self):
        for cfg in ({"scenes": []}, {"scenes": [{"start": 1, "end": 0}]},
                    {"template": "physics", "scenes": [{}]}):
            with self.assertRaises(ValueError):
                studio.preview_config(cfg)

    def test_offline_playback_and_caption_boundaries(self):
        words = [{"text": "اقرأ", "start": 0, "end": .5},
                 {"text": "اليوم", "start": .5, "end": 1}]
        cfg = {
            "title": "اقرأ <اليوم>", "template": "pro", "voice": "private-audio-path",
            "scenes": [{"type": "hook", "start": 0, "end": 1, "narr": "اقرأ اليوم"},
                       {"type": "cta", "start": 1, "end": 3, "narr": "تابعنا"}],
            "captions": [{"words": words, "start": 0, "end": 1},
                         {"text": "تابعنا", "start": 1, "end": 2}],
        }
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
            path = Path(tmp) / "studio.html"
            document = studio.build(cfg)
            self.assertNotIn("private-audio-path", document)
            path.write_text(document, encoding="utf-8")
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 360, "height": 740}, offline=True)
            page.goto(path.as_uri())
            page.wait_for_selector("nav button", timeout=5000)
            self.assertEqual(page.locator("h1").inner_text(), cfg["title"])
            self.assertTrue(page.evaluate("document.body.scrollWidth <= innerWidth"))
            frame = page.frame_locator("iframe")
            active = frame.locator(".v4-cword.active")
            for t, expected in [(.5, "اليوم"), (.1, "اقرأ"), (1, "تابعنا"), (.51, "اليوم")]:
                page.locator("input").fill(str(t))
                self.assertEqual(active.all_text_contents(), [expected])
            page.locator("nav button").last.click()
            self.assertEqual(page.locator("input").input_value(), "1")
            page.locator("#play").click()
            page.wait_for_function("document.querySelector('input').valueAsNumber > 1.1")
            page.locator("input").fill("2.5")
            self.assertTrue(frame.locator("#v4-caption-pill").is_hidden())
            self.assertEqual(page.locator("#play").inner_text(), "تشغيل")
            browser.close()
