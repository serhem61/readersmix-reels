#!/usr/bin/env python3
"""Simple smoke test: runs --preview on every config in configs/*.json."""
import glob
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
configs = sorted(glob.glob(str(ROOT / "configs" / "*.json")))
if not configs:
    print("No configs found!", file=sys.stderr)
    sys.exit(1)

print(f"Running --preview smoke test on {len(configs)} configs...")
r = subprocess.run([sys.executable, str(ROOT / "engine.py"), "--preview", *configs])
sys.exit(r.returncode)
