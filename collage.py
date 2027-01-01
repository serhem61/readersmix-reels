"""Verified local image library for the production pro template.

Payload assembly is offline. Optional NGA intake runs in storyboard planning
and restricts downloads to the checked-in archive, never a writer-provided URL.
"""
import base64
import hashlib
import io
import json
from pathlib import Path
import urllib.request

from PIL import Image

ROOT = Path(__file__).resolve().parent / "assets/collage"
TEXTURE = "photos/brick.png"
LICENSES = {"CC0", "Public Domain", "MIT"}


def catalog():
    return json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))


def verified(key, entry, data):
    if entry["license"] not in LICENSES or hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError(f"Unverified collage asset: {key}")
    return data


def load(key, entry):
    return verified(key, entry, (ROOT / key).read_bytes())


def sync():
    """Restore absent library files from pinned upstream revisions."""
    for key, entry in catalog().items():
        path = ROOT / key
        if path.exists():
            load(key, entry)
            continue
        if not entry["source"].startswith("https://raw.githubusercontent.com/"):
            raise ValueError("Unsupported asset host")
        with urllib.request.urlopen(entry["source"], timeout=15) as response:
            data = verified(key, entry, response.read(4_000_001))
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in {"JPEG", "PNG"} or max(image.size) > 4096:
                raise ValueError(key)
            image.verify()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def payload(cfg):
    """Pass only the assets in this storyboard to the browser, once per page."""
    import collage_archive
    keys = {piece["id"]: piece.get("sha256") for beat in cfg.get("_v4_storyboard", {}).get("beats", [])
            for piece in beat.get("collage", [])}
    if not keys:
        return {}
    for beat in cfg["_v4_storyboard"]["beats"]:
        for key in beat.get("paper_design", {}).get("scenery", []):
            keys.setdefault(key, None)
    entries = catalog()
    result = {}
    for key in sorted(set(keys) | {TEXTURE}):
        entry = entries.get(key)
        try:
            if entry:
                data = load(key, entry)
            elif key.startswith(collage_archive.PREFIX):
                data = collage_archive.read(key, keys[key])
            else:
                continue
        except (ValueError, OSError):
            continue
        mime = "jpeg" if key.endswith(".jpg") else "png"
        result[key] = f"data:image/{mime};base64," + base64.b64encode(data).decode("ascii")
    return result


if __name__ == "__main__":
    sync()
