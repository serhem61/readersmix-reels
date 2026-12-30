#!/usr/bin/env python3
"""Render-only helper (honors config validation, relative paths, and voice timing)."""
import json
import sys
import engine

if len(sys.argv) < 2:
    print("Usage: python render_only.py configs/x.json", file=sys.stderr)
    sys.exit(2)

cfg = engine.prepare_config(sys.argv[1], run_voice=True)
out = engine.ROOT / "out" / cfg["name"]
out.mkdir(parents=True, exist_ok=True)
raw, events, cfg, _ = engine.render(cfg, out)
(out / "events.json").write_text(json.dumps(events), encoding="utf-8")
print("rendered", cfg["dur"], len(events), raw)
