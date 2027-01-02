"""Readers Mix engine v4 — Free CC0/CC-BY image sourcing (Openverse + Wikimedia Commons)
with strict relevance scoring, moody-photo preference, consistent brand color grading
(dark emerald + #7FE35A tint + vignette + subtle grain), and designed abstract fallback."""
import hashlib
import io
import json
import math
import os
import threading
import re
import urllib.parse
import urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

UA = "ReadersMixEngine/4.0 (https://readersmix.com)"
CACHE_VERSION = "v4"

STOPWORDS = {
    "a", "an", "the", "of", "in", "on", "at", "to", "for", "with", "and", "or",
    "by", "from", "as", "is", "are", "photo", "image", "picture", "dark", "moody",
    "cinematic", "dramatic", "background", "minimal", "modern", "light", "lighting",
    "warm", "soft", "close", "up", "closeup", "portrait", "view", "style",
}

NEGATIVE_KEYWORDS = {
    "map", "street map", "diagram", "chart", "graph", "screenshot", "logo", "flag",
    "coat of arms", "stamp", "coin", "scan", "manuscript", "illustration", "drawing",
    "cartoon", "comic", "vector", "clipart", "meme", "poster", "flyer", "receipt",
    "newspaper", "blueprint", "floorplan", "plan", "turban", "parade", "carnival",
    "costume", "festival", "dancing", "dancer", "fish", "fin", "feather", "insect",
    "bug", "spider", "beetle", "signpost", "billboard", "infographic", "table",
    "spreadsheet", "document", "textbook", "page", "cover", "brochure", "icon",
}


def _tokenize(text):
    words = re.findall(r"[a-z]{3,}", (text or "").lower())
    return [w for w in words if w not in STOPWORDS]


def _stem_match(q_tok, cand_tokens):
    if q_tok in cand_tokens:
        return True
    prefix = q_tok[:4] if len(q_tok) >= 5 else q_tok
    for ct in cand_tokens:
        if ct.startswith(prefix) or (len(ct) >= 5 and q_tok.startswith(ct[:4])):
            return True
    return False


def score_candidate(query, cand):
    """Score a stock image candidate for relevance, quality, and aspect ratio.
    Returns (score, reasons). Candidates with score <= 0 should be rejected."""
    q_tokens = _tokenize(query)
    raw_q_lower = (query or "").lower()
    title = str(cand.get("title") or "")
    tags_raw = cand.get("tags") or []
    tag_names = [
        (t.get("name") if isinstance(t, dict) else str(t))
        for t in tags_raw
    ]
    meta_text = f"{title} {' '.join(tag_names)} {cand.get('alt_text') or ''}".lower()
    cand_tokens = set(_tokenize(meta_text))

    # Reject obvious junk / off-topic imagery unless explicitly requested in the query
    for bad in NEGATIVE_KEYWORDS:
        if bad in meta_text and bad not in raw_q_lower:
            return -100.0, f"rejected_keyword:{bad}"

    # Check token relevance
    matched = 0
    for qt in q_tokens:
        if _stem_match(qt, cand_tokens):
            matched += 1
    if q_tokens and matched == 0:
        return -50.0, "no_query_token_match"

    w = int(cand.get("width") or 0)
    h = int(cand.get("height") or 0)
    if w and h:
        if w < 640 or h < 480:
            return -40.0, f"too_small:{w}x{h}"
        aspect = w / float(h)
        if aspect > 2.35 or aspect < 0.35:
            return -35.0, f"extreme_aspect:{aspect:.2f}"
    else:
        aspect = 1.0

    # Relevance dominates score (never let a giant irrelevant map win by pixel count!)
    rel_ratio = matched / max(1, len(q_tokens))
    score = 60.0 * rel_ratio + 22.0 * matched

    # Prefer portrait / 4:5 / square framing for vertical 9:16 reels
    if 0.50 <= aspect <= 1.05:
        score += 18.0
    elif 1.05 < aspect <= 1.55:
        score += 8.0

    # Resolution bonus (capped so huge images cannot override relevance)
    if w >= 1000 and h >= 1000:
        score += 10.0
    elif w >= 800 and h >= 600:
        score += 5.0

    # Mood bonus for dark/cinematic/minimal/moody keywords in candidate metadata
    for mood_kw in ("dark", "shadow", "night", "moody", "silhouette", "minimal", "studio", "dramatic", "black"):
        if mood_kw in meta_text:
            score += 4.0

    return round(score, 2), f"matched={matched}/{len(q_tokens)}"


GRADE_PROFILES = {
    "emerald":       {"sat": 0.76, "con": 1.16, "bri": 0.78, "mul": (0.90, 0.96, 0.88), "sh": (0.022, 0.055, 0.030), "mid": (0.020, 0.068, 0.022), "vig": 0.52},
    "cinema_dark":   {"sat": 0.74, "con": 1.22, "bri": 0.72, "mul": (0.95, 0.91, 0.86), "sh": (0.020, 0.025, 0.038), "mid": (0.055, 0.038, 0.014), "vig": 0.58},
    "vivid_pop":     {"sat": 1.08, "con": 1.20, "bri": 0.88, "mul": (0.98, 0.97, 1.02), "sh": (0.028, 0.022, 0.055), "mid": (0.024, 0.026, 0.030), "vig": 0.36},
    "editorial_warm":{"sat": 0.70, "con": 1.08, "bri": 0.94, "mul": (1.03, 0.99, 0.91), "sh": (0.045, 0.038, 0.026), "mid": (0.045, 0.036, 0.020), "vig": 0.24},
    "slate_story":   {"sat": 0.82, "con": 1.16, "bri": 0.82, "mul": (0.94, 0.95, 1.00), "sh": (0.022, 0.034, 0.058), "mid": (0.044, 0.028, 0.018), "vig": 0.42},
    "notebook_soft": {"sat": 0.78, "con": 1.10, "bri": 0.84, "mul": (0.95, 0.96, 0.92), "sh": (0.026, 0.036, 0.032), "mid": (0.030, 0.034, 0.024), "vig": 0.38},
    "cyber_cool":    {"sat": 0.82, "con": 1.24, "bri": 0.74, "mul": (0.86, 0.95, 1.06), "sh": (0.015, 0.032, 0.068), "mid": (0.010, 0.054, 0.072), "vig": 0.54},
}


def _grade_image(im, target_w=1200, target_h=2133, seed_text="rm", grade_mode="emerald"):
    """Apply consistent Readers Mix pro color grade:
    center-cover crop, moody exposure, contrast boost, dark-emerald shadow tint + subtle #7FE35A midtone tint,
    cinematic radial vignette, and light organic film grain."""
    # Center-cover crop to 9:16 aspect ratio with headroom for Ken Burns motion
    src_w, src_h = im.size
    target_ar = target_w / float(target_h)
    src_ar = src_w / float(src_h)
    if src_ar > target_ar:
        new_w = int(round(src_h * target_ar))
        left = max(0, (src_w - new_w) // 2)
        im = im.crop((left, 0, left + new_w, src_h))
    else:
        new_h = int(round(src_w / target_ar))
        top = max(0, (src_h - new_h) // 2)
        im = im.crop((0, top, src_w, top + new_h))

    im = im.resize((target_w, target_h), Image.Resampling.LANCZOS)

    prof = GRADE_PROFILES.get(grade_mode or "emerald", GRADE_PROFILES["emerald"])
    im = ImageEnhance.Color(im).enhance(prof["sat"])
    im = ImageEnhance.Contrast(im).enhance(prof["con"])
    im = ImageEnhance.Brightness(im).enhance(prof["bri"])

    arr = np.asarray(im, dtype=np.float32) / 255.0

    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    shadow_w = np.clip(1.0 - luma * 1.6, 0.0, 1.0)
    mid_w = np.clip(1.0 - np.abs(luma - 0.45) * 2.2, 0.0, 1.0)

    mr, mg, mb = prof["mul"]
    sr, sg, sb = prof["sh"]
    tr, tg, tb = prof["mid"]
    arr[:, :, 0] = arr[:, :, 0] * mr + shadow_w * sr + mid_w * tr
    arr[:, :, 1] = arr[:, :, 1] * mg + shadow_w * sg + mid_w * tg
    arr[:, :, 2] = arr[:, :, 2] * mb + shadow_w * sb + mid_w * tb

    # Smooth cinematic radial vignette (darker edges, brighter focus center-upper)
    yy, xx = np.mgrid[0:target_h, 0:target_w].astype(np.float32)
    nx = (xx / target_w - 0.5) * 2.0
    ny = (yy / target_h - 0.44) * 2.0
    r2 = nx * nx * 0.85 + ny * ny * 0.95
    vig = np.clip(1.0 - prof["vig"] * (r2 ** 1.15), 0.28, 1.0)
    arr *= vig[:, :, None]

    # Subtle deterministic organic grain
    seed = int.from_bytes(hashlib.sha256(seed_text.encode("utf-8")).digest()[:4], "big")
    rng = np.random.default_rng(seed)
    grain = rng.normal(0.0, 0.014, size=(target_h, target_w, 1)).astype(np.float32)
    arr = np.clip(arr + grain, 0.0, 1.0)

    return Image.fromarray((arr * 255.0).astype(np.uint8), mode="RGB")


def _measure_moodiness(im):
    """Return a moodiness score: prefers darker, richer photos and penalizes white-background stock."""
    small = im.resize((120, 120), Image.Resampling.BILINEAR)
    arr = np.asarray(small, dtype=np.float32)
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    mean_luma = float(np.mean(luma))
    white_frac = float(np.mean(luma > 235.0))
    if white_frac > 0.35:
        return -45.0  # white-box stock photo
    if mean_luma < 125.0:
        return 14.0
    if mean_luma < 165.0:
        return 6.0
    return -10.0


def _generate_fallback_bg(out_path, seed_text, w=1200, h=2133, grade_mode="emerald"):
    """Generate a rich dark-emerald abstract bokeh/light-leak image for offline or low-relevance fallback."""
    h_bytes = hashlib.sha256(seed_text.encode("utf-8")).digest()
    img = Image.new("RGB", (w, h), (6, 15, 9))
    draw = ImageDraw.Draw(img, "RGBA")

    # Deep vertical emerald-slate gradient
    for y in range(0, h, 8):
        p = y / h
        r = int(6 + 10 * (1 - p))
        g = int(16 + 32 * math.sin(p * math.pi * 0.9))
        b = int(10 + 18 * (1 - abs(p - 0.45)))
        draw.rectangle([0, y, w, y + 8], fill=(r, g, b, 255))

    # Glowing organic aurora orbs seeded deterministically
    for i in range(10):
        bx = int((h_bytes[(i * 3) % 32] / 255.0) * w)
        by = int((h_bytes[(i * 3 + 1) % 32] / 255.0) * h)
        rad = 180 + int((h_bytes[(i * 3 + 2) % 32] / 255.0) * 380)
        is_accent = (i % 3 == 0)
        col = (127, 227, 90, 42 if is_accent else 22)
        draw.ellipse([bx - rad, by - rad, bx + rad, by + rad], fill=col)

    img = img.filter(ImageFilter.GaussianBlur(radius=75))
    img = _grade_image(img, target_w=w, target_h=h, seed_text=seed_text, grade_mode=grade_mode)
    _atomic_save_jpeg(img, out_path)
    return {
        "title": f"Designed abstract dark-emerald background ({seed_text})",
        "creator": "Readers Mix Engine (procedural)",
        "license": "CC0",
        "source_url": "local://procedural",
        "local_path": str(out_path),
        "is_abstract": True,
    }


def _download_image(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=14) as resp:
        data = resp.read()
    im = Image.open(io.BytesIO(data)).convert("RGB")
    if im.width < 560 or im.height < 420:
        raise ValueError(f"Image too small: {im.width}x{im.height}")
    return im


def _search_openverse(query):
    params = urllib.parse.urlencode({
        "q": query,
        "license": "cc0,by",
        "category": "photograph",
        "page_size": 20,
    })
    url = f"https://api.openverse.org/v1/images/?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=12) as resp:
        d = json.loads(resp.read().decode("utf-8"))
    results = d.get("results") or []
    ranked = []
    for r in results:
        u = r.get("url") or ""
        if not u or u.lower().endswith((".svg", ".gif", ".tif", ".tiff")):
            continue
        if not openverse_license_allowed(r.get("license")):
            continue
        sc, reason = score_candidate(query, r)
        if sc > 0:
            ranked.append((sc, reason, r))
    ranked.sort(key=lambda x: x[0], reverse=True)
    return ranked


_ALLOWED_LICENSE_RE = re.compile(
    r"^(cc0(?:[ -]?\d(?:\.\d)?)?|cc[ -]?zero(?:[ -]?\d(?:\.\d)?)?|public domain(?: mark)?(?:[ -]?\d(?:\.\d)?)?|pd|pdm|cc[ -]?by(?:[ -]?\d(?:\.\d)?)?(?:[ -]?international)?)$", re.IGNORECASE
)


def license_allowed(lic):
    """True only for CC0 / Public Domain / CC BY (any version). Rejects SA, NC, ND, GFDL, unknown."""
    s = re.sub(r"\s+", " ", str(lic or "")).strip()
    s = s.replace("Creative Commons", "CC").strip()
    return bool(_ALLOWED_LICENSE_RE.match(s))


def openverse_license_allowed(lic):
    """Openverse returns short license codes (cc0, by, pdm). Missing licenses are rejected."""
    if not isinstance(lic, str):
        return False
    s = lic.strip().lower()
    if not s:
        return False
    if license_allowed(s):
        return True
    return license_allowed(f"cc {s}")


def _cached_license_allowed(meta):
    lic = meta.get("license")
    return license_allowed(lic) or openverse_license_allowed(lic)


def _search_wikimedia(query):
    params = urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrlimit": "12",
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
    ranked = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        mime = ii.get("mime", "")
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            continue
        img_url = ii.get("thumburl") or ii.get("url")
        if not img_url:
            continue
        meta = ii.get("extmetadata") or {}
        lic = (meta.get("LicenseShortName") or {}).get("value", "")
        if not license_allowed(lic):
            continue  # only CC0 / Public Domain / CC BY images
        artist = (meta.get("Artist") or {}).get("value", "Wikimedia Commons")
        desc = (meta.get("ImageDescription") or {}).get("value", "")
        cand = {
            "title": p.get("title", query),
            "alt_text": re.sub(r"<[^>]+>", " ", desc)[:240],
            "creator": re.sub(r"<[^>]+>", " ", artist).strip()[:80] or "Wikimedia Commons",
            "license": lic,
            "url": img_url,
            "width": ii.get("width", 1280),
            "height": ii.get("height", 960),
            "foreign_landing_url": ii.get("descriptionurl", img_url),
        }
        sc, reason = score_candidate(query, cand)
        if sc > 0:
            ranked.append((sc, reason, cand))
    ranked.sort(key=lambda x: x[0], reverse=True)
    return ranked


def _atomic_save_jpeg(img, path):
    """Write to a unique temp file then rename, so parallel writers never leave a half file."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    img.save(tmp, "JPEG", quality=88, optimize=True)
    os.replace(tmp, path)


def _atomic_write_text(path, text):
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def fetch_image(query, cache_root, grade_mode="emerald"):
    """Fetch a relevant, moody CC0/CC-BY photograph for query into cache_root/images/,
    apply consistent brand color grade, or fall back to a designed abstract background."""
    gm = grade_mode or "emerald"
    key = hashlib.sha256(f"{CACHE_VERSION}:{gm}:{query.strip().lower()}".encode("utf-8")).hexdigest()[:16]
    idir = Path(cache_root) / "images"
    idir.mkdir(parents=True, exist_ok=True)
    img_path = idir / f"{key}.jpg"
    meta_path = idir / f"{key}.json"

    if img_path.exists() and meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if not _cached_license_allowed(meta):
                raise ValueError("cached image has no allowed license")
            meta["local_path"] = str(img_path)
            return meta
        except (ValueError, OSError):
            pass  # corrupt cache entry: refetch

    ranked = []
    try:
        ranked.extend(_search_openverse(query))
    except Exception as e:
        print(f"WARN: Openverse search failed for '{query}': {e}")

    if len(ranked) < 2 and len(_tokenize(query)) > 2:
        short_q = " ".join(_tokenize(query)[:2])
        try:
            ranked.extend(_search_openverse(short_q))
        except Exception:
            pass

    if len(ranked) < 2:
        try:
            ranked.extend(_search_wikimedia(query))
        except Exception as e:
            print(f"WARN: Wikimedia search failed for '{query}': {e}")

    # Deduplicate by URL and sort by relevance score
    seen_urls = set()
    unique_ranked = []
    for sc, reason, cand in sorted(ranked, key=lambda x: x[0], reverse=True):
        u = cand.get("url")
        if u and u not in seen_urls:
            seen_urls.add(u)
            unique_ranked.append((sc, reason, cand))

    # Inspect up to top 4 relevant candidates and pick the best combination of relevance + moody tone
    best = None
    for sc, reason, cand in unique_ranked[:4]:
        try:
            im = _download_image(cand["url"])
            mood_bonus = _measure_moodiness(im)
            total = sc + mood_bonus
            if total < 25.0:
                continue  # skip glaring white-box or weak matches
            if best is None or total > best[0]:
                best = (total, reason, cand, im)
            if total >= 85.0:
                break  # strong relevant moody photo found
        except Exception:
            continue

    if best is not None:
        total, reason, cand, im = best
        graded = _grade_image(im, target_w=1200, target_h=2133, seed_text=query, grade_mode=gm)
        _atomic_save_jpeg(graded, img_path)
        meta = {
            "query": query,
            "title": cand.get("title") or query,
            "creator": cand.get("creator") or "Unknown",
            "license": (cand.get("license") or "CC").upper(),
            "source_url": cand.get("foreign_landing_url") or cand.get("url"),
            "local_path": str(img_path),
            "score": round(total, 1),
            "match_reason": reason,
            "is_abstract": False,
        }
        _atomic_write_text(meta_path, json.dumps(meta, ensure_ascii=False, indent=2))
        return meta

    # Designed abstract dark-emerald fallback instead of a bad/irrelevant photo
    meta = _generate_fallback_bg(img_path, query)
    meta["query"] = query
    _atomic_write_text(meta_path, json.dumps(meta, ensure_ascii=False, indent=2))
    return meta


def resolve_scene_media(cfg, cfg_dir, root_dir, cache_root):
    """Resolve local images or fetch relevant graded CC0/CC-BY images for all scenes in cfg.
    Runs network fetches concurrently across scenes while preserving deterministic order.
    Updates each scene's 'image_uri' (file:// URI) and returns attribution list."""
    from concurrent.futures import ThreadPoolExecutor

    scenes = cfg.get("scenes") or []
    local_results = {}
    fetch_jobs = []

    for idx, sc in enumerate(scenes):
        img_spec = sc.get("image")
        query = sc.get("image_query")
        if isinstance(img_spec, dict):
            query = img_spec.get("query") or query
            img_spec = img_spec.get("path")

        if isinstance(img_spec, str) and img_spec.strip():
            raw = img_spec.strip()
            if raw.startswith("auto:"):
                query = raw[5:].strip()
            else:
                p = Path(raw)
                if not p.is_absolute():
                    cand = (Path(cfg_dir) / p).resolve()
                    if not cand.exists():
                        cand = (Path(root_dir) / p).resolve()
                    p = cand
                if p.exists():
                    local_results[idx] = (p.as_uri(), False, None)
                    continue
                elif not query:
                    query = raw

        plan = sc.get("_scene_plan") if isinstance(sc.get("_scene_plan"), dict) else None
        if plan and plan.get("visual_mode") == "procedural":
            # Procedural layout: skip unnecessary stock photo fetch & avoid image spam
            continue

        if query:
            fetch_jobs.append((idx, query))

    fetched = {}
    if fetch_jobs:
        grade_mode = (cfg.get("_style") or {}).get("media_grade", "emerald")
        # Fetch each distinct query once, even if several scenes share it (no duplicate
        # downloads and no two threads writing the same cache file).
        by_query = {}
        for idx, q in fetch_jobs:
            by_query.setdefault(q.strip().lower(), []).append(idx)
        first_query = {}
        for idx, q in fetch_jobs:
            first_query.setdefault(q.strip().lower(), q)
        max_w = min(4, len(by_query))
        with ThreadPoolExecutor(max_workers=max_w) as ex:
            futs = {ex.submit(fetch_image, first_query[k], cache_root, grade_mode): k for k in by_query}
            for fut, k in futs.items():
                meta = fut.result()
                for idx in by_query[k]:
                    fetched[idx] = dict(meta)

    attributions = []
    used_source_urls = set()
    for idx, sc in enumerate(scenes):
        if idx in local_results:
            uri, is_abs, _ = local_results[idx]
            sc["image_uri"] = uri
            sc["_is_abstract_bg"] = is_abs
        elif idx in fetched:
            meta = fetched[idx]
            src_url = meta.get("source_url") or meta.get("local_path")
            if src_url and not meta.get("is_abstract") and src_url in used_source_urls:
                # Prevent excessive image reuse across scenes in the same reel
                sc.pop("image_uri", None)
                sc["_is_abstract_bg"] = True
                continue
            if src_url and not meta.get("is_abstract"):
                used_source_urls.add(src_url)
            sc["image_uri"] = Path(meta["local_path"]).resolve().as_uri()
            sc["_is_abstract_bg"] = bool(meta.get("is_abstract"))
            if meta.get("license") != "GENERATED":
                attributions.append(meta)

    return attributions


def write_attribution(attributions, out_path):
    if not attributions:
        return
    lines = [
        "Readers Mix Engine — Image Attributions (CC0 / Public Domain / CC BY / MIT)",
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
        if a.get("sha256"):
            lines.append(f"  SHA256:  {a['sha256']}")
            lines.append(f"  Pixels:  {a.get('width')} x {a.get('height')}")
            lines.append(f"  Tags:    {a.get('tags', '')}")
        lines.append("")
    if any(a.get("license") == "MIT" for a in attributions):
        root = Path(__file__).parent / "assets/collage"
        for notice in ("LICENSE-MIT.txt", "motion/LICENSE"):
            lines.append((root / notice).read_text(encoding="utf-8"))
    Path(out_path).write_text("\n".join(lines), encoding="utf-8")
