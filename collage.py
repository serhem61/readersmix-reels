"""Verified local image library for the production pro template.

Only the explicit maintenance command uses the network. Runtime reads the
checked-in manifest, never a URL or filesystem path supplied by the writer.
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
    if "width" in entry or "height" in entry:
        with Image.open(io.BytesIO(data)) as image:
            if image.size != (entry.get("width"), entry.get("height")):
                raise ValueError(f"Unexpected collage dimensions: {key}")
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
    keys = {piece["id"] for beat in cfg.get("_v4_storyboard", {}).get("beats", [])
            for piece in beat.get("collage", [])}
    return payload_for_keys(keys | {TEXTURE}) if keys else {}


def payload_for_keys(keys):
    """Read only the requested catalog entries, never paths from the browser."""
    entries = catalog()
    result = {}
    for key in sorted(set(keys)):
        entry = entries.get(key)
        if not entry:
            continue
        try:
            data = load(key, entry)
        except (ValueError, OSError):
            continue
        mime = "jpeg" if key.endswith(".jpg") else "png"
        result[key] = f"data:image/{mime};base64," + base64.b64encode(data).decode("ascii")
    return result



def audit_catalog():
    """Verify every catalog entry locally: license, SHA-256, and image dimensions.

    Zero network access. Non-destructive. Returns a structured audit summary.
    """
    entries = catalog()
    verified_items = []
    missing = []
    invalid = []
    for key, entry in sorted(entries.items()):
        path = ROOT / key
        if not path.exists():
            missing.append(key)
            continue
        try:
            data = verified(key, entry, path.read_bytes())
            with Image.open(io.BytesIO(data)) as im:
                width, height = im.size
                fmt = im.format
        except Exception as exc:
            invalid.append({"key": key, "error": str(exc)})
            continue
        verified_items.append({
            "key": key,
            "license": entry["license"],
            "creator": entry.get("creator", ""),
            "width": width,
            "height": height,
            "format": fmt,
            "bytes": len(data),
            "sha256": entry["sha256"],
        })
    return {
        "total": len(entries),
        "verified": len(verified_items),
        "missing": missing,
        "invalid": invalid,
        "items": verified_items,
    }

if __name__ == "__main__":
    sync()
