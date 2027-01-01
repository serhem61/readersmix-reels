import unittest

from playwright.sync_api import sync_playwright

import engine
from test_collage import sample


class CaptureAssets(unittest.TestCase):
    def test_release_and_reload_across_transition(self):
        with sync_playwright() as pw:
            browser, page, errors = engine._open_page(pw, sample(), streaming=True)
            try:
                page.evaluate("""() => {
                  window.revoked = 0;
                  const revoke = URL.revokeObjectURL.bind(URL);
                  URL.revokeObjectURL = url => { window.revoked++; revoke(url); };
                }""")
                available = "RMCollage.available(CFG._v4_storyboard.beats[0])"
                self.assertFalse(page.evaluate(available))
                for t, expected in [(1, True), (3.05, True), (4, False), (1, True)]:
                    page.evaluate("t => seekForCapture(t)", t)
                    self.assertEqual(page.evaluate(available), expected)
                self.assertGreater(page.evaluate("window.revoked"), 0)
                self.assertEqual(page.locator("#v4-slot-curr [data-piece]").count(), 2)
                self.assertFalse(errors)
            finally:
                browser.close()
