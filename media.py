"""Readers Mix engine v3 — Free CC0/CC-BY image sourcing (Openverse + Wikimedia Commons)
with local caching, ATTRIBUTION.txt generation, and offline procedural fallback."""
import hashlib
import io
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

UA = "ReadersMixEngine/3.0 (https://readersmix.com)"


def _generate_fallback_bg(out_path, seed_text, w=1080, h=1920):
    """Generate a rich dark-emerald abstract bokeh/light-leak image for offline fallback."""
    h_bytes = hashlib.sha256(seed_text.encode("utf-8")).digest()
    img = Image.new("RGB", (w, h), (7, 18, 10))
    draw = ImageDraw.Draw(img, "RGBA")

    # Vertical gradient bands
    for y in range(0, h, 8):
        p = y / h
        r = int(8 + 14 * (1 - p))
        g = int(20 + 34 * math.sin(p * math.pi))
        b = int(12 + 16 * (1 - p))
        draw.rectangle([0, y, w, y + 8], fill=(r, g, b, 255))

    # Glowing bokeh circles seeded deterministically
    for i in range(9):
        bx = int((h_bytes[(i * 3) % 32] / 255.0) * w)
        by = int((h_bytes[(i * 3 + 1) % 32] / 255.0) * h)
        rad = 140 + int((h_bytes[(i * 3 + 2) % 32] / 255.0) * 320)
        is_bright = (i % 3 == 0)
        col = (127, 227, 90, 48 if is_bright else 26)
        draw.ellipse([bx - rad, by - rad, bx + rad, by + rad], fill=col)

    img = img.filter(ImageFilter.GaussianBlur(radius=65))
    img.save(out_path, "JPEG", quality=88)
    return {
        "title": f"Generated abstract background ({seed_text})",
        "creator": "Readers Mix Engine (procedural)",
        "license": "CC0",
        "source_url": "local://procedural",
        "local_path": str(out_path),
    }


def _download_and_fit(url, out_path, max_w=1440, max_h=1920):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=14) as resp:
        data = resp.read()
    im = Image.open(io.BytesIO(data)).convert("RGB")
    if im.width < 400 or im.height < 300:
        raise ValueError(f"Image too small: {im.width}x{im.height}")
    # Resize keeping aspect ratio so shortest side covers well without huge memory
    scale = max(1080 / im.width, 1350 / im.height)
    scale = min(scale, 1.5)
    nw = max(720, min(max_w, int(im.width * scale)))
    nh = max(720, min(max_h, int(im.height * scale)))
    if im.width > max_w or im.height > max_h:
        im.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
    elif im.width < 900:
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    im.save(out_path, "JPEG", quality=88, optimize=True)
    return out_path


def _search_openverse(query):
    params = urllib.parse.urlencode({
        "q": query,
        "license": "cc0,by",
        "page_size": 8,
    })
    url = f"https://api.openverse.org/v1/images/?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=12) as resp:
        d = json.loads(resp.read().decode("utf-8"))
    results = d.get("results") or []
    # Prefer large photos (jpg/png), avoid svg/gif
    ranked = []
    for r in results:
        u = r.get("url") or ""
        if not u or u.lower().endswith((".svg", ".gif")):
            continue
        w = int(r.get("width") or 0)
        h = int(r.get("height") or 0)
        score = (w * h) + (500000 if h >= w else 0)  # slight bonus for portrait
        ranked.append((score, r))
    ranked.sort(key=lambda x: x[0], reverse=True)
    return [r for _, r in ranked]


def _search_wikimedia(query):
    params = urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": query,
        "gsrlimit": "6",
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|mime|size",
        "iiurlwidth": "1280",
        "format": "json",
    })
    url = f"https://commons.wikimedia.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=12) as resp:
        d = json.loads(resp.read().decode("utf-8"))
    pages = list((d.get("query") or {}).get("pages", {}).values())
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        mime = ii.get("mime", "")
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            continue
        img_url = ii.get("thumburl") or ii.get("url")
        if not img_url:
            continue
        meta = ii.get("extmetadata") or {}
        lic = (meta.get("LicenseShortName") or {}).get("value", "CC")
        artist = (meta.get("Artist") or {}).get("value", "Wikimedia Commons")
        out.append({
            "title": p.get("title", query),
            "creator": artist[:80],
            "license": lic,
            "url": img_url,
            "foreign_landing_url": ii.get("descriptionurl", img_url),
        })
    return out


def fetch_image(query, cache_root):
    """Fetch a CC0/CC-BY image for query into cache_root/images/, with offline fallback."""
    key = hashlib.sha256(query.strip().lower().encode("utf-8")).hexdigest()[:16]
    idir = Path(cache_root) / "images"
    idir.mkdir(parents=True, exist_ok=True)
    img_path = idir / f"{key}.jpg"
    meta_path = idir / f"{key}.json"

    if img_path.exists() and meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["local_path"] = str(img_path)
        return meta

    candidates = []
    try:
        candidates.extend(_search_openverse(query))
    except Exception as e:
        print(f"WARN: Openverse search failed for '{query}': {e}")

    if not candidates and len(query.split()) > 2:
        short_q = " ".join(query.split()[:2])
        try:
            candidates.extend(_search_openverse(short_q))
        except Exception:
            pass

    if not candidates:
        try:
            candidates.extend(_search_wikimedia(query))
        except Exception as e:
            print(f"WARN: Wikimedia search failed for '{query}': {e}")

    for cand in candidates[:5]:
        try:
            _download_and_fit(cand["url"], img_path)
            meta = {
                "query": query,
                "title": cand.get("title") or query,
                "creator": cand.get("creator") or "Unknown",
                "license": (cand.get("license") or "CC").upper(),
                "source_url": cand.get("foreign_landing_url") or cand.get("url"),
                "local_path": str(img_path),
            }
            meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
            return meta
        except Exception:
            continue

    # Offline / empty fallback
    meta = _generate_fallback_bg(img_path, query)
    meta["query"] = query
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def resolve_scene_media(cfg, cfg_dir, root_dir, cache_root):
    """Resolve local images or fetch CC0/CC-BY images for all scenes in cfg.
    Updates each scene's 'image_uri' (file:// URI) and returns attribution list."""
    attributions = []
    for sc in cfg.get("scenes") or []:
        img_spec = sc.get("image")
        query = sc.get("image_query")
        if isinstance(img_spec, dict):
            query = img_spec.get("query") or query
            img_spec = img_spec.get("path")

        if img_spec and isinstance(img_spec, str):
            p = Path(img_spec)
            if not p.is_absolute():
                for base in (cfg_dir, root_dir):
                    cand = (base / p).resolve()
                    if cand.exists():
                        p = cand
                        break
            if p.exists():
                sc["image_uri"] = p.resolve().as_uri()
                continue

        if query:
            meta = fetch_image(query, cache_root)
            sc["image_uri"] = Path(meta["local_path"]).resolve().as_uri()
            attributions.append(meta)

    return attributions


def write_attribution(attributions, out_path):
    if not attributions:
        return
    lines = [
        "Readers Mix Engine v3 — Image Attributions (CC0 / CC-BY)",
        "=" * 56,
        "",
    ]
    seen = set()
    for a in attributions:
        key = a.get("source_url")
        if key in seen:
            continue
        seen.add(key)
        lines.append(f"- Query:   {a.get('query', '')}")
        lines.append(f"  Title:   {a.get('title', '')}")
        lines.append(f"  Creator: {a.get('creator', 'Unknown')}")
        lines.append(f"  License: {a.get('license', 'CC')}")
        lines.append(f"  Source:  {a.get('source_url', '')}")
        lines.append("")
    Path(out_path).write_text("\n".join(lines), encoding="utf-8")
