#!/usr/bin/env python3
"""Tiny isolated HTTP worker for Gemini TTS.

Reads one request as JSON from stdin and writes one result as JSON to stdout.
The API key arrives only through stdin, never through argv. Kept separate from
gemini_tts.py so starting it does not import numpy or the rest of the engine.
"""
import base64
import json
import sys
import urllib.error
import urllib.request


def main():
    job = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    data = base64.b64decode(job["data"]) if job.get("data") is not None else None
    req = urllib.request.Request(
        job["url"], data=data, headers=job.get("headers") or {}, method=job.get("method") or "GET"
    )
    try:
        with urllib.request.urlopen(req, timeout=job["timeout"]) as resp:
            result = {"kind": "ok", "data": json.loads(resp.read().decode("utf-8"))}
    except urllib.error.HTTPError as e:
        try:
            body = e.read(4096).decode("utf-8", errors="replace")
        except Exception:
            body = ""
        finally:
            e.close()
        result = {
            "kind": "http",
            "code": e.code,
            "reason": str(e.reason),
            "retry_after": e.headers.get("Retry-After") if e.headers else None,
            "body": body,
        }
    except urllib.error.URLError as e:
        result = {"kind": "url", "error": str(e.reason)}
    except TimeoutError as e:
        result = {"kind": "timeout", "error": str(e)}
    except Exception as e:
        result = {"kind": "error", "error": f"{type(e).__name__}: {e}"}
    sys.stdout.write(json.dumps(result, ensure_ascii=False))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
