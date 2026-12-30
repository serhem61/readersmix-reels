#!/usr/bin/env python3
"""Regression tests for the PR #9 review fixes."""
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import gemini_tts
import media

ROOT = Path(__file__).resolve().parent


def response(data):
    r = mock.MagicMock()
    r.__enter__.return_value.read.return_value = json.dumps(data).encode("utf-8")
    return r


class TestImageLicenses(unittest.TestCase):
    def search(self, items):
        with mock.patch("urllib.request.urlopen", return_value=response({"results": items})):
            with mock.patch.object(media, "score_candidate", return_value=(90, "match")):
                return media._search_openverse("book")

    def item(self, lic="cc0", include=True):
        d = {"url": "https://example.invalid/a.jpg"}
        if include:
            d["license"] = lic
        return d

    def test_openverse_rejects_none_missing_and_empty_license(self):
        for lic in (None, "", "   ", 0, "by-sa", "by-nc"):
            with self.subTest(lic=lic):
                self.assertEqual(self.search([self.item(lic)]), [])
        self.assertEqual(self.search([self.item(include=False)]), [])

    def test_openverse_accepts_known_free_licenses(self):
        for lic in ("cc0", "by", "pdm", "CC0"):
            with self.subTest(lic=lic):
                self.assertEqual(len(self.search([self.item(lic)])), 1)

    def test_cached_image_without_license_is_refetched(self):
        for lic, expect_refetch in ((None, True), ("", True), ("CC", True), ("BY", False), ("CC0", False)):
            with self.subTest(lic=lic), tempfile.TemporaryDirectory() as td:
                key = hashlib.sha256(f"{media.CACHE_VERSION}:emerald:book".encode()).hexdigest()[:16]
                d = Path(td) / "images"
                d.mkdir()
                (d / f"{key}.jpg").write_bytes(b"x")
                (d / f"{key}.json").write_text(json.dumps({"license": lic}))

                def fallback(path, query):
                    return {"license": "CC0", "is_abstract": True, "local_path": str(path)}

                with mock.patch.object(media, "_search_openverse", return_value=[]) as so:
                    with mock.patch.object(media, "_search_wikimedia", return_value=[]):
                        with mock.patch.object(media, "_generate_fallback_bg", side_effect=fallback):
                            out = media.fetch_image("book", td)
                self.assertEqual(so.called, expect_refetch)
                if expect_refetch:
                    self.assertTrue(out["is_abstract"])
                    self.assertEqual(out["license"], "CC0")


class TestStickColors(unittest.TestCase):
    def test_stick_uses_only_brand_colors(self):
        s = (ROOT / "templates" / "stick.html").read_text(encoding="utf-8")
        self.assertIn("rgba(234,243,230,", [l for l in s.split("const x=o.x") if "ellipse" in l][0])
        allowed_hex = {"#7FE35A", "#5EC93B", "#4BB42A", "#050805", "#0B1A0E", "#15311B", "#EAF3E6"}
        allowed_rgb = {
            (127, 227, 90), (94, 201, 59), (75, 180, 42), (5, 8, 5),
            (11, 26, 14), (21, 49, 27), (234, 243, 230), (0, 0, 0),
        }
        for h in re.findall(r"#[0-9a-fA-F]{3,8}\b", s):
            self.assertIn(h.upper(), allowed_hex)
        for m in re.findall(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", s):
            self.assertIn(tuple(int(x) for x in m), allowed_rgb)
        self.assertIsNone(re.search(r"hsla?\(", s))


class TestChromiumLaunchCheck(unittest.TestCase):
    def run_check(self, launch_fails):
        text = (ROOT / ".github/workflows/render.yml").read_text(encoding="utf-8")
        start = text.index("          PW_OK=0\n")
        end = text.index("          # apt creates root-only")
        script = textwrap.dedent(text[start:end])
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            pkg = td / "playwright"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("")
            log = td / "log.txt"
            (pkg / "sync_api.py").write_text(textwrap.dedent('''
                import os
                class B:
                    def launch(self, **kw):
                        assert kw.get("headless") is True
                        with open(os.environ["PW_LOG"], "a") as f: f.write("launch\\n")
                        if os.environ.get("PW_FAIL") == "1":
                            raise RuntimeError("broken browser")
                        return self
                    def close(self):
                        with open(os.environ["PW_LOG"], "a") as f: f.write("close\\n")
                class P:
                    chromium = B()
                    def __enter__(self): return self
                    def __exit__(self, *a): return False
                def sync_playwright(): return P()
            '''))
            (pkg / "__main__.py").write_text(
                "import os, sys\n"
                "with open(os.environ['PW_LOG'], 'a') as f:\n"
                "    f.write(' '.join(sys.argv[1:]) + '\\n')\n"
            )
            bind = td / "bin"
            bind.mkdir()
            for name, body in {
                "python": f'#!/bin/sh\nexec "{sys.executable}" "$@"\n',
                "sudo": '#!/bin/sh\nexec "$@"\n',
            }.items():
                f = bind / name
                f.write_text(body)
                f.chmod(0o755)
            env = dict(os.environ)
            env.update({
                "PATH": f"{bind}:{env.get('PATH', '')}",
                "PYTHONPATH": str(td),
                "PW_CACHE_HIT": "true",
                "PW_LOG": str(log),
                "PW_FAIL": "1" if launch_fails else "0",
            })
            p = subprocess.run(["bash", "-e", "-c", script], env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(p.returncode, 0, p.stderr)
            return log.read_text().splitlines()

    def test_cache_hit_launches_and_closes_chromium(self):
        calls = self.run_check(False)
        self.assertEqual(calls, ["install-deps chromium", "launch", "close"])

    def test_failed_launch_reinstalls_chromium(self):
        calls = self.run_check(True)
        self.assertEqual(calls, ["install-deps chromium", "launch", "install --force chromium"])


class TestGeminiBudgetBounds(unittest.TestCase):
    def setUp(self):
        self.prev = gemini_tts._BUDGET["deadline"]

    def tearDown(self):
        gemini_tts._BUDGET["deadline"] = self.prev

    def test_discovery_timeout_is_within_shared_budget(self):
        for left, expected in ((100.0, 5.0), (6.0, 5.0)):
            gemini_tts._BUDGET["deadline"] = time.monotonic() + left
            with mock.patch("urllib.request.urlopen", return_value=response({"models": []})) as uo:
                gemini_tts._discover_tts_models("k")
            self.assertLessEqual(uo.call_args.kwargs["timeout"], expected)

    def test_discovery_stops_when_budget_is_below_floor(self):
        gemini_tts._BUDGET["deadline"] = time.monotonic() + 4.0
        with mock.patch("urllib.request.urlopen") as uo:
            with self.assertRaises(gemini_tts.GeminiTTSBudgetExceeded):
                gemini_tts._discover_tts_models("k")
            uo.assert_not_called()

    def test_request_timeout_never_exceeds_remaining_budget(self):
        seen = []

        def fake(req, timeout=None):
            seen.append(timeout)
            raise urllib.error.HTTPError(req.full_url, 401, "no", {}, io.BytesIO(b"{}"))

        gemini_tts._BUDGET["deadline"] = time.monotonic() + 6.0
        with mock.patch("urllib.request.urlopen", side_effect=fake):
            with self.assertRaises(RuntimeError):
                gemini_tts._call_gemini_tts_api("مرحبا", "k", "Charon", "excited", models=["m1"])
        self.assertEqual(len(seen), 1)
        self.assertLessEqual(seen[0], 6.0)

        gemini_tts._BUDGET["deadline"] = time.monotonic() + 3.0
        with mock.patch("urllib.request.urlopen") as uo:
            with self.assertRaises(gemini_tts.GeminiTTSBudgetExceeded):
                gemini_tts._call_gemini_tts_api("مرحبا", "k", "Charon", "excited", models=["m1"])
            uo.assert_not_called()

    def test_hung_request_is_abandoned_at_wall_clock_deadline(self):
        release = threading.Event()

        def hung(req, timeout=None):
            release.wait(5)
            raise TimeoutError("late")

        try:
            with mock.patch.object(gemini_tts, "MIN_REQUEST_S", 0.05):
                gemini_tts._BUDGET["deadline"] = time.monotonic() + 0.2
                with mock.patch("urllib.request.urlopen", side_effect=hung) as uo:
                    t0 = time.monotonic()
                    with self.assertRaises(gemini_tts.GeminiTTSBudgetExceeded):
                        gemini_tts._call_gemini_tts_api("مرحبا", "k", "Charon", "excited", models=["m1", "m2"])
                    self.assertLess(time.monotonic() - t0, 2.0)
                    self.assertEqual(uo.call_count, 1)
        finally:
            release.set()

    def test_budget_exhaustion_falls_back_to_whole_video_edge(self):
        import tts
        cfg = {"voice_tts": "pro", "scenes": [{"type": "hook", "narr": "ابدأ اليوم."}]}

        def exhausted(coro):
            coro.close()
            raise RuntimeError("edge offline in test")

        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}):
                with mock.patch.object(gemini_tts, "synthesize_scenes", side_effect=gemini_tts.GeminiTTSBudgetExceeded("budget")):
                    with mock.patch("tts.asyncio.run", side_effect=exhausted) as edge:
                        with self.assertRaises(tts.NarrationError):
                            tts.synthesize_scenes(cfg, td)
                        self.assertGreaterEqual(edge.call_count, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
