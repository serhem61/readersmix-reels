#!/usr/bin/env python3
"""Regression tests for the PR #9 review fixes."""
import hashlib
import io
import json
import os
import shutil
import re
import socket
import subprocess
import urllib.request
import sys
import tempfile
import textwrap
import threading
import time
import unittest
import urllib.error
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import gemini_tts
import media

ROOT = Path(__file__).resolve().parent


def response(data):
    r = mock.MagicMock()
    r.__enter__.return_value.read.return_value = json.dumps(data).encode("utf-8")
    return r



@contextmanager
def mock_gemini_http(**kwargs):
    """Adapt in-memory urlopen fakes to the Gemini transport for retry/API tests.
    Cancellation tests use real child processes and a local HTTP server."""
    fake = mock.MagicMock(**kwargs)

    def transport(req, timeout):
        with fake(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    with mock.patch.object(gemini_tts, "_read_json_bounded", side_effect=transport):
        yield fake


class _SlowServer:
    """Local HTTP server that records when the client closes each connection."""

    def __init__(self, mode="hang"):
        self.mode = mode
        self.closed = threading.Event()
        self.received = threading.Event()
        self.stop = threading.Event()
        self.requests = []
        self.active = 0
        self.lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_GET(self):
                self.handle_any()

            def do_POST(self):
                self.handle_any()

            def handle_any(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n) if n else b""
                with outer.lock:
                    outer.active += 1
                    outer.requests.append({
                        "path": self.path,
                        "method": self.command,
                        "key": self.headers.get("x-goog-api-key"),
                        "body": body,
                    })
                outer.received.set()
                try:
                    if outer.mode == "ok":
                        self.reply(200, json.dumps({"models": [{"name": "models/gemini-test-tts"}]}).encode())
                    elif outer.mode == "http429":
                        self.reply(429, b"quota exceeded", {"Retry-After": "0"})
                    elif outer.mode == "404-then-hang":
                        if ":generateContent" in self.path:
                            self.reply(404, b"missing")
                        else:
                            self.stall()
                    else:
                        self.stall()
                except (BrokenPipeError, ConnectionResetError):
                    outer.closed.set()
                finally:
                    with outer.lock:
                        outer.active -= 1

            def reply(self, code, data, headers=None):
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Connection", "close")
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)
                self.close_connection = True

            def stall(self):
                if outer.mode in ("dribble",):
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", "100000")
                    self.end_headers()
                self.connection.settimeout(0.05)
                while not outer.stop.is_set():
                    try:
                        if outer.mode == "dribble":
                            self.connection.sendall(b" ")
                        if self.connection.recv(1, socket.MSG_PEEK) == b"":
                            outer.closed.set()
                            return
                    except socket.timeout:
                        continue
                    except (ConnectionResetError, BrokenPipeError, OSError):
                        outer.closed.set()
                        return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)

    def __enter__(self):
        self.thread.start()
        self.base = gemini_tts.GEMINI_API_BASE
        gemini_tts.GEMINI_API_BASE = f"http://127.0.0.1:{self.server.server_address[1]}/v1beta"
        self.proc_list = []
        real = subprocess.Popen

        def track(*args, **kwargs):
            proc = real(*args, **kwargs)
            self.proc_list.append((proc, args, kwargs))
            return proc

        self.tracker = mock.patch.object(gemini_tts.subprocess, "Popen", side_effect=track)
        self.tracker.start()
        self.env = mock.patch.dict(os.environ, {"no_proxy": "127.0.0.1,localhost", "NO_PROXY": "127.0.0.1,localhost"})
        self.env.start()
        return self

    def __exit__(self, *exc):
        self.env.stop()
        self.tracker.stop()
        gemini_tts.GEMINI_API_BASE = self.base
        self.stop.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


def write_tone_audio(path):
    import wave
    import numpy as np
    sr = 24000
    t = np.arange(sr) / sr
    x = (0.3 * np.sin(2 * np.pi * 220 * t) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(x.tobytes())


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
            with mock_gemini_http(return_value=response({"models": []})) as uo:
                gemini_tts._discover_tts_models("k")
            self.assertLessEqual(uo.call_args.kwargs["timeout"], expected)

    def test_discovery_stops_when_budget_is_below_floor(self):
        gemini_tts._BUDGET["deadline"] = time.monotonic() + 4.0
        with mock.patch.object(gemini_tts.subprocess, "Popen") as uo:
            with self.assertRaises(gemini_tts.GeminiTTSBudgetExceeded):
                gemini_tts._discover_tts_models("k")
            uo.assert_not_called()

    def test_request_timeout_never_exceeds_remaining_budget(self):
        seen = []

        def fake(req, timeout=None):
            seen.append(timeout)
            raise urllib.error.HTTPError(req.full_url, 401, "no", {}, io.BytesIO(b"{}"))

        gemini_tts._BUDGET["deadline"] = time.monotonic() + 6.0
        with mock_gemini_http(side_effect=fake):
            with self.assertRaises(RuntimeError):
                gemini_tts._call_gemini_tts_api("مرحبا", "k", "Charon", "excited", models=["m1"])
        self.assertEqual(len(seen), 1)
        self.assertLessEqual(seen[0], 6.0)

        gemini_tts._BUDGET["deadline"] = time.monotonic() + 3.0
        with mock.patch.object(gemini_tts.subprocess, "Popen") as popen:
            with self.assertRaises(gemini_tts.GeminiTTSBudgetExceeded):
                gemini_tts._call_gemini_tts_api("مرحبا", "k", "Charon", "excited", models=["m1"])
            popen.assert_not_called()

    def assert_all_children_reaped(self, server):
        self.assertTrue(server.proc_list)
        for proc, _args, _kw in server.proc_list:
            self.assertIsNotNone(proc.poll(), "Gemini HTTP child is still alive")
            with self.assertRaises(ChildProcessError):
                os.waitpid(proc.pid, os.WNOHANG)

    def test_timeout_kills_generation_and_closes_connection(self):
        for mode in ("hang", "dribble"):
            with self.subTest(mode=mode), _SlowServer(mode) as server:
                with mock.patch.object(gemini_tts, "MIN_REQUEST_S", 0.1):
                    budget = 0.8
                    t0 = time.monotonic()
                    gemini_tts._BUDGET["deadline"] = t0 + budget
                    with self.assertRaises(gemini_tts.GeminiTTSBudgetExceeded):
                        gemini_tts._call_gemini_tts_api(
                            "مرحبا", "secret-test-key", "Charon", "excited", models=["m1", "m2"]
                        )
                    elapsed = time.monotonic() - t0
                self.assertTrue(server.received.is_set())
                self.assertLess(elapsed, budget + 0.7)
                self.assertEqual(len(server.proc_list), 1)
                self.assert_all_children_reaped(server)
                self.assertTrue(server.closed.wait(1.0), "server did not see the connection close")

    def test_timeout_kills_model_discovery(self):
        with _SlowServer("dribble") as server:
            with mock.patch.object(gemini_tts, "MIN_REQUEST_S", 0.1):
                budget = 0.8
                t0 = time.monotonic()
                gemini_tts._BUDGET["deadline"] = t0 + budget
                with self.assertRaises(gemini_tts.GeminiTTSBudgetExceeded):
                    gemini_tts._discover_tts_models("secret-test-key")
                self.assertLess(time.monotonic() - t0, budget + 0.7)
            self.assertTrue(server.received.is_set())
            self.assert_all_children_reaped(server)
            self.assertTrue(server.closed.wait(1.0), "server did not see the connection close")

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required to decode narration audio")
    def test_edge_fallback_starts_only_after_gemini_child_ended(self):
        import tts
        from test_review_fixes import write_tone_audio

        cfg = {"voice_tts": "pro", "scenes": [{"type": "hook", "narr": "ابدأ اليوم."}]}
        observations = []

        with _SlowServer("dribble") as server, tempfile.TemporaryDirectory() as td:
            async def fake_edge(text, voice, rate, pitch, out_mp3):
                observations.append({
                    "children_alive": [proc.poll() is None for proc, _, _ in server.proc_list],
                    "closed": server.closed.wait(1.0),
                })
                write_tone_audio(out_mp3)
                return []

            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "secret-test-key"}):
                with mock.patch.object(gemini_tts, "MIN_REQUEST_S", 0.1):
                    with mock.patch.object(gemini_tts, "_budget_s", return_value=0.8):
                        with mock.patch.object(tts, "_synth_one", side_effect=fake_edge):
                            with mock.patch("sys.stdout", new_callable=io.StringIO):
                                res = tts.synthesize_scenes(cfg, td)

            self.assertEqual(res["voice_engine"], "edge_fallback")
            self.assertEqual(len(observations), 1)
            self.assertEqual(observations[0]["children_alive"], [False])
            self.assertTrue(observations[0]["closed"])
            self.assert_all_children_reaped(server)

    def test_child_ignoring_terminate_is_killed_and_reaped(self):
        code = (
            "import signal, sys, time\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "print('ready', flush=True)\n"
            "time.sleep(30)\n"
        )
        proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(proc.stdout.readline().strip(), "ready")
            gemini_tts._stop_child(proc)
            self.assertEqual(proc.returncode, -9)
            self.assertIsNotNone(proc.poll())
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            proc.stdout.close()

    def test_child_returns_json_and_http_errors_without_exposing_key(self):
        gemini_tts._BUDGET["deadline"] = time.monotonic() + 30
        secret = "secret-test-key-123"
        for mode in ("ok", "http429"):
            with self.subTest(mode=mode), _SlowServer(mode) as server:
                req = urllib.request.Request(
                    gemini_tts.GEMINI_API_BASE + "/models/m1:generateContent",
                    data=b'{"text":"hello"}',
                    headers={"Content-Type": "application/json", "x-goog-api-key": secret},
                    method="POST",
                )
                with mock.patch.dict(os.environ, {"VOICE_REF_B64": "private-voice"}):
                    if mode == "ok":
                        data = gemini_tts._read_json_bounded(req, 10)
                        self.assertEqual(data["models"][0]["name"], "models/gemini-test-tts")
                    else:
                        with self.assertRaises(urllib.error.HTTPError) as cm:
                            gemini_tts._read_json_bounded(req, 10)
                        self.assertEqual(cm.exception.code, 429)
                        self.assertEqual(cm.exception.headers.get("Retry-After"), "0")
                        self.assertEqual(cm.exception.read(), b"quota exceeded")
                self.assertEqual(server.requests[0]["key"], secret)
                self.assertEqual(server.requests[0]["method"], "POST")
                self.assertEqual(server.requests[0]["body"], b'{"text":"hello"}')
                for proc, args, kw in server.proc_list:
                    self.assertNotIn(secret, repr(args) + repr(kw))
                    self.assertNotIn("VOICE_REF_B64", kw["env"])
                self.assert_all_children_reaped(server)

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
