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
        if re.search(r"\b"+re.escape(bad)+r"\b", meta_text) and bad not in raw_q_lower:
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


def _search_openverse(query, *, page=1):
    params = urllib.parse.urlencode({
        "q": query,
        "license": "cc0,by,pdm",
        "category": "photograph",
        "page_size": 20,
        "page": page,
    })
    url = f"https://api.openverse.org/v1/images/?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=6) as resp:
        d = json.loads(resp.read(4_000_000).decode("utf-8"))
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


def _search_wikimedia(query, *, nearby=None):
    params = urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": query,
        "gsrlimit": "50",
        "iiextmetadatafilter": "LicenseShortName|LicenseUrl|ImageDescription|Artist|Categories",
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|mime|size",
        "iiurlwidth": "1280",
        "format": "json",
    })
    if nearby:
        params = dict(urllib.parse.parse_qsl(params))
        for name in ("gsrsearch", "gsrnamespace", "gsrlimit"):
            del params[name]
        params.update(generator="geosearch", ggsnamespace="6", ggslimit="50",
                      ggsradius="8000", ggscoord="%s|%s" % nearby)
        params = urllib.parse.urlencode(params)
    url = f"https://commons.wikimedia.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=7) as resp:
        d = json.loads(resp.read(4_000_000).decode("utf-8"))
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
            "license_url": (meta.get("LicenseUrl") or {}).get("value", ""),
            "tags": [{"name": (meta.get("Categories") or {}).get("value", "")[:500]}],
            "url": img_url,
            "original_url": ii.get("url") or img_url,
            "width": ii.get("width", 1280),
            "height": ii.get("height", 960),
            "foreign_landing_url": ii.get("descriptionurl", img_url),
        }
        if nearby:
            cand["nearby"] = True
            cand["tags"].append({"name": query})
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
        if a.get("changes"):
            lines.append(f"  Changes: {a['changes']}")
        if a.get("license_url"):
            lines.append(f"  Terms:   {a['license_url']}")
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

# The pro route keeps provider downloads out of the shared Actions cache.
_PHOTO_HOSTS = {"upload.wikimedia.org", "live.staticflickr.com", "images.metmuseum.org",
                "images.rawpixel.com", "www.loc.gov", "tile.loc.gov"}
_REJECT_PHOTO = re.compile(
    r"\b(?:ai[ _-]?(?:generated|art|image|created)|generated (?:by|with) ai|generative ai|"
    r"midjourney|dall[ -]?e|stable diffusion|artificial intelligence|3d render|computer generated)\b|"
    r"water[ -]?mark|filigrane|shutterstock|istockphoto|alamy|stockphoto|copyrighted|"
    r"\b(?:logo|collage|diagram|painting|drawing|illustration|gravure|map|atlas|poster|"
    r"museum object|book scan|book page|p[0-9]{2,5}|musée|painting|paintings|oil on canvas|lithograph|aquarelle|postcard|screenshot|engraving|pdf|plan|banner)\b", re.I)


def _photo_url(url):
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or ""
    return (parsed.scheme == "https" and not parsed.username and
            (host in _PHOTO_HOSTS or host.endswith(".staticflickr.com")))


class _SafePhotoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _photo_url(newurl):
            raise ValueError("Untrusted photo redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _photo_credit(cand):
    title = str(cand.get("title") or "")
    author = str(cand.get("creator") or "").strip()
    license_id = str(cand.get("license") or "").strip()
    source = str(cand.get("foreign_landing_url") or "")
    desc = " ".join(str(cand.get(k) or "") for k in ("title", "alt_text", "tags", "url"))
    if (not title or not author or author.lower() in {"unknown", "wikimedia commons", "anonymous"}
            or _REJECT_PHOTO.search(desc) or not source.startswith(("https://", "http://"))
            or not _photo_url(cand.get("url", ""))):
        return None
    if license_id.lower() == "by":
        license_id = "CC BY " + str(cand.get("license_version") or "")
    if not license_allowed(license_id):
        return None
    link = str(cand.get("license_url") or "")
    if link.startswith("//creativecommons.org/"):
        link = "https:" + link
    if link and re.search(r"(?:-nc|-nd|-sa|/by-sa/)", link, re.I):
        return None
    if "by" in license_id.lower():
        version = re.search(r"\d\.\d", license_id)
        if not version:
            return None
        link = link or "https://creativecommons.org/licenses/by/" + version.group() + "/"
        if not re.fullmatch(r"https?://creativecommons\.org/licenses/by/" +
                            re.escape(version.group()) + r"(?:/[^?#]*)?", link):
            return None
    return dict(title=title, creator=author, license=license_id, license_url=link, source_url=source)


def _get_photo(url):
    from PIL import ImageOps
    if not _photo_url(url):
        raise ValueError("Untrusted host")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.build_opener(_SafePhotoRedirect()).open(req, timeout=7) as resp:
        raw = resp.read(14_000_001)
    if len(raw) > 14_000_000:
        raise ValueError("Oversize photo")
    with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as img:
        if (min(img.size) < 680 or max(img.size) < 1024 or img.width*img.height > 32_000_000
                or getattr(img, "is_animated", False)):
            raise ValueError("Invalid image geometry")
        if re.search(r"watermark|shutterstock|alamy|istockphoto", str(img.info.get("comment", "")), re.I):
            raise ValueError("Watermark metadata")
        img = ImageOps.exif_transpose(img).convert("RGB")
    small = np.asarray(img.convert("L").resize((96, 96)))
    if small.std() < 16:
        raise ValueError("Low detail")
    return img, hashlib.sha256(raw).hexdigest()


def _nearby_commons(place, region, country):
    """Resolve only a country-confirmed article. Nearby photos are regional evidence."""
    params = urllib.parse.urlencode(dict(action="query", titles=place, redirects=1,
        prop="coordinates|extracts", exintro=1, explaintext=1, format="json"))
    req = urllib.request.Request("https://en.wikipedia.org/w/api.php?" + params,
                                 headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=5) as resp:
        pages = json.loads(resp.read(500_000))["query"]["pages"]
    for page in pages.values():
        intro = _terms(page.get("extract", "")[:600])
        if (not _terms(country) or not _terms(country) <= intro
                or not _terms(place) <= _terms(page.get("title"))
                or (region and not _terms(region) <= intro)):
            continue
        for coords in page.get("coordinates", []):
            if coords.get("globe", "earth") == "earth":
                return [c for _, _, c in _search_wikimedia(
                    place, nearby=(float(coords["lat"]), float(coords["lon"]))) if _photo_credit(c)]
    return []


def _photo_search(query):
    ranked = []
    for provider in (_search_wikimedia, _search_openverse):
        try:
            ranked.extend(provider(query))
        except (OSError, ValueError, TypeError, KeyError) as err:
            print(f"[media] {provider.__name__}: {type(err).__name__}")
    return [c for _, _, c in sorted(ranked, key=lambda r: -r[0]) if _photo_credit(c)]


def _terms(text):
    return set(_tokenize(str(text or "")))


# Short, cross-language visual concepts keep regional matches tied to the scene.
_SUBJECTS = {
    "bridge": "bridge bridges pont viaduct viaduc جسر جسور",
    "canyon": "gorge gorges canyon ravine valley cliff cliffs vallée vallee وادي مضيق",
    "mountains": "mountain mountains montagne montagnes massif rock rocky rocks rochers mountainrange peaks cliffs hills mont monts جبل جبال",
    "oasis": "oasis oases palm palms palmier palmiers palmeraie نخيل واحة",
    "river": "river stream oued wadi rivière riviere نهر",
    "desert": "desert désert sahara saharan dunes dune erg sand صحراء",
    "ruins": "ruins ruines archaeological archaeology آثار",
    "coast": "coast coastal beach shore plage ساحل",
    "forest": "forest woods forêt غابة",
}


def _subjects(text):
    words = set(re.findall(r"[^\W_]+", text.casefold()))
    return {k for k,v in _SUBJECTS.items() if words.intersection(v.split())}


# A fallback may illustrate a material or landscape. It must never be presented
# as an identified landmark, even if a different city shares the same name.
_DETAILS = {
    "bridge": "stone arch bridge",
    "canyon": "desert canyon cliffs",
    "mountains": "rocky desert mountains",
    "oasis": "date palm grove",
    "river": "river water",
    "desert": "desert sand dunes",
    "ruins": "ancient stone ruins",
    "forest": "forest trees",
    "coast": "coast waves",
}


# Non-identifying close-ups only. Never substitute another landmark.
_CLOSEUPS = {
    "oasis": ("palm leaves", "palm fronds"),
    "bridge": ("stone masonry", "stone arch detail", "stone wall texture"),
    "mountains": ("rock texture", "sandstone texture"),
    "canyon": ("sandstone texture", "rock strata"),
    "desert": ("sand ripples", "sand texture"),
    "river": ("water ripples",),
    "ruins": ("stone masonry",),
}


def _detail_matches(query, candidate):
    """Require a close-up subject in the title, not incidental background text."""
    title = re.sub(r"^File:|\.jpe?g$", "", candidate["title"], flags=re.I).replace("_", " ")
    words = _tokenize(title)
    if len(words) > 10 or set(words).intersection({
            "troops", "soldiers", "war", "army", "people", "portrait", "gun", "battle",
            "bridge", "city", "tower", "church", "castle", "temple", "museum", "statue",
            "vehicle", "shadow", "shadows", "bird", "house", "building", "train", "fence",
            "painting", "abstract", "graphic", "digital", "render", "artwork", "illustration"}):
        return False
    return all(_stem_match(word, words[:6]) for word in _terms(query))


def _scene_queries(beat, sc, place, region, country):
    from creative_brain import _art_tokens
    raw = sc.get("image_queries") or [sc.get("image_query")]
    queries = [q.strip()[:96] for q in raw[:2] if isinstance(q, str) and _terms(q)] if isinstance(raw, list) else []
    tokens = _art_tokens(beat["text_span"])
    subjects = [k for k, v in _SUBJECTS.items() if tokens.intersection(v.split())]
    if subjects:
        if not queries or not (_subjects(queries[0]) & set(subjects)):
            queries.insert(0, " ".join([place, *subjects[:2], country]).strip())
        for subject in subjects[:2]:
            if place:
                queries.append(f"{place} {subject}")
    if not queries:
        queries = [place or sc.get("title") or beat["text_span"]]
    return list(dict.fromkeys(q for q in [*queries, place, region] if q))


def _photo_choices(queries, results, place, region, country=""):
    """Keep the actual landmark first. Regional context must be identified as such."""
    options = {}
    concepts = _subjects(queries[0])
    for q in queries:
        for c in results.get(q, []):
            tags = " ".join(str(t.get("name", "")) for t in (c.get("tags") or []) if isinstance(t, dict))
            text = f"{c['title']} {c.get('alt_text') or ''} {tags}"
            words = _terms(text)
            local = bool(_terms(place) and _terms(place) <= words and not c.get("nearby"))
            regional = bool(c.get("nearby") or _terms(region) and _terms(region) <= words)
            national = bool(_terms(country) and _terms(country) <= words)
            if country.endswith("a") and not national:
                national = country.casefold()+"n" in words
            depicted = _subjects(text)
            # Provider tags may describe habitat or origin, not the subject
            # of the photograph (e.g. a zoo animal tagged with a country).
            if place and re.search(r"\b[2-9] phot[.]|\b(?:triptych|diptych|contact sheet)\b", c["title"], re.I):
                continue
            if place and (concepts or not local):
                title = c["title"].replace("_", " ")
                if re.search(r"\b(animals?|mammals?|zoo|wildlife|specimen|fauna|sheep|birds?|insects?)\b", title, re.I):
                    continue
                if not (local or regional):
                    depicted = _subjects(title)
                    if not depicted:
                        continue
            overlap = concepts & depicted
            scope = ""
            if place:
                # When no specific landmark is available, use geographically
                # verified scenery as context, never a substitute foreign landmark.
                landscape = depicted & {"mountains", "canyon", "oasis", "river", "desert"}
                context = bool((regional or national) and landscape and "bridge" not in depicted)
                if concepts and not overlap and not context:
                    continue
                if not concepts and not (local or (regional and depicted)):
                    continue
                if re.search(r"\b(caravan|caravane|vehicle|mercedes|portrait|museum|musée|railway|railroad|postcards)\b", text, re.I):
                    continue
                if "bridge" in concepts and "bridge" not in depicted and not context:
                    continue
                if "bridge" in depicted and country and not (regional or (local and national)):
                    continue
                if not (local and regional) and "bridge" in overlap:
                    # Different named bridges in the same country can be misleading.
                    if not (words & {"arch", "arches", "stone", "masonry", "roman", "pierre"}):
                        continue
                if local and (regional or (not region and national)):
                    scope = ""
                elif regional:
                    scope = "region"
                elif national:
                    scope = "illustration"
                elif not country and overlap and q in _DETAILS.values():
                    scope = "detail"
                else:
                    continue
            score = max(score_candidate(term, c)[0] for term in queries)
            if score <= 0:
                continue
            if place and concepts and not overlap:
                score -= 250
            score += 65*len(overlap) + 100*("bridge" in overlap) + 55*("oasis" in overlap)
            key = c["foreign_landing_url"]
            priority = {"": 1200, "region": 800, "illustration": 400, "detail": 0}
            options[key] = (score + priority[scope], c, scope)
    return sorted(options.values(), key=lambda item: -item[0])


def plan_photographs(cfg, directory):
    """Resolve uncovered beats once per job, then render offline in all workers."""
    from concurrent.futures import ThreadPoolExecutor
    from creative_brain import factual_topic
    from director import quantities_supported
    import time
    beats = cfg["_v4_storyboard"]["beats"]
    factual = factual_topic(cfg)
    place = str(cfg.get("place_query") or "").strip()
    region = str(cfg.get("region_query") or "").strip()
    country = str(cfg.get("country_query") or "").strip()
    requests = []
    for i, beat in enumerate(beats):
        sc = cfg["scenes"][beat["scene_index"]]
        ad = beat["art_direction"]
        if factual:
            from smart_director import POLARITY_TOKENS
            ad["polarity"] = ("ink", "chalk", "deep")[i % 3]
            ad["tokens"] = POLARITY_TOKENS[ad["polarity"]]
        count = max(1, math.ceil(beat["dur"]/3.6))
        ad["shot_starts"] = [round(beat["start"]+n*beat["dur"]/count, 4) for n in range(count)]
        if (beat.get("is_cta") or beat.get("composition_id") or sc.get("_use_animation")
                or beat.get("collage") or beat.get("metaphor") in {"stat_callout", "cta_arcs"}
                or beat.get("scene_design", {}).get("kind") in {"proportions", "contrast", "illustrated"}):
            continue
        queries = _scene_queries(beat, sc, place, region, country)
        if queries:
            if place:
                for concept in sorted(_subjects(queries[0])):
                    if country:
                        queries.append(f"{country} {concept}")
                    if not country:
                        queries.append(_DETAILS[concept])
            requests.append((beat, queries))
    cfg["_job_photos"] = {}
    cfg["_photo_requests"] = len(requests)
    if not requests:
        return
    # Spend the first provider requests on scene subjects before broader
    # geography. Reserve neutral close-ups only for missing exact matches.
    details = {}
    if place:
        for beat, qs in requests:
            subjects = _subjects(qs[0]) | _subjects(" ".join(qs[1:3]))
            details[beat["beat_index"]] = [q for key in sorted(subjects)
                                          for q in _CLOSEUPS.get(key, ())][:4]
    first = [qs[0] for _, qs in requests]
    backup = list(dict.fromkeys(q for group in details.values() for q in group))[:10]
    terms = list(dict.fromkeys(first + [q for _, qs in requests for q in qs]))[:20]
    if country and place:
        # Use additional scenery mentioned in the narration as context only.
        from creative_brain import _art_tokens
        spoken = _art_tokens(" ".join(beat["text_span"] for beat,_ in requests))
        for concept in ("mountains", "desert", "oasis", "canyon", "river"):
            if spoken.intersection(_SUBJECTS[concept].split()):
                terms.append(f"{country} {concept}")
        if any(_subjects(qs[0]) & {"mountains","desert","oasis","canyon"} for _,qs in requests):
            terms.extend([f"{country} mountains", f"{country} landscape"])
        if any(_subjects(q) & {"desert","oasis"} for q in terms):
            terms.extend([f"{country} desert", f"{country} dunes", f"{country} palm trees"])
        terms = list(dict.fromkeys(terms))[:24]
    search_order = list(dict.fromkeys(first[:4] + backup + terms))
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = dict(zip(search_order, pool.map(_photo_search, search_order)))
    # Multiword locations are often indexed only in file titles or local categories.
    if place and len(results.get(place, [])) < 10 and re.fullmatch(r"[a-zA-Z -]{3,64}", place):
        for expr in (f'intitle:"{place}"', f'incategory:"{place}"', f'"{place}"'):
            if len(results.get(place, [])) >= 15:
                break
            try:
                results.setdefault(place, []).extend(c for _, _, c in _search_wikimedia(expr)
                                                    if _photo_credit(c))
            except (OSError, ValueError, TypeError, KeyError):
                pass
    # Commons groups many landscape photographs under plural category names,
    # whose filenames alone do not include the country.
    if country and place and re.fullmatch(r"[a-zA-Z -]{3,64}", country):
        categories = {"oasis":"Oases", "canyon":"Gorges", "mountains":"Mountains",
                      "bridge":"Roman bridges", "river":"Rivers", "desert":"Deserts"}
        concepts = sorted({v for q in terms for v in _subjects(q)})
        for concept in [c for c in concepts if c in categories][:4]:
            try:
                title = f"{categories[concept]} of {country}"
                matches = _search_wikimedia(f'deepcat:"{title}"')
                results.setdefault(f"{country} {concept}", []).extend(
                    dict(c, tags=c["tags"] + [{"name": title}]) for _,_,c in matches if _photo_credit(c))
            except (OSError, ValueError, TypeError, KeyError):
                pass
    if place and country:
        try:
            results.setdefault(place, []).extend(_nearby_commons(place, region, country))
        except (OSError, ValueError, TypeError, KeyError):
            pass
        # Share verified regional landscape candidates between scenes.
        for _, qs in requests:
            qs.extend(q for q in terms if q.startswith(country + " ") and q not in qs)
        # Narrow license eligibility at search time as well as verifying the
        # individual record. Otherwise ShareAlike files can fill the first page.
        landscape_terms = [q for q in terms if q.startswith(country + " ") and
                           _subjects(q) & {"mountains","desert","oasis","canyon","river"}]
        if landscape_terms and len({c["url"] for _, qs in requests for _, c, _ in
                                    _photo_choices(qs, results, place, region, country)}) < 6:
            def expand(term):
                found = []
                for provider in (lambda: _search_wikimedia(term+" filelicense:cc-by"),
                                 lambda: _search_openverse(term, page=2)):
                    try:
                        found.extend(c for _,_,c in provider() if _photo_credit(c))
                    except (OSError, ValueError, TypeError, KeyError):
                        continue
                return found
            extra = list(dict.fromkeys([place, region or place] + landscape_terms[:4]))
            with ThreadPoolExecutor(max_workers=3) as pool:
                for term, hits in zip(extra, pool.map(expand, extra)):
                    results.setdefault(term, []).extend(hits)
    directory.mkdir(parents=True, exist_ok=True)
    used_sha256, used_urls, attempted, titles = set(), set(), set(), set()
    deadline = time.monotonic()+45
    failures = {}
    counts = []
    # Allocate scarce landmark images to the most specific matching lines first.
    def relevance(request):
        specific = _terms(request[1][0]) - _terms(place) - _terms(region)
        return max((len(specific & _terms(c["title"])) for q in request[1]
                    for c in results.get(q, [])), default=0)

    # Secure one photo per beat before spending the remaining budget on alternate angles.
    def best_match(request):
        choices = _photo_choices(request[1], results, place, region, country)
        return (choices[0][0] if choices else 0, relevance(request))

    ordered = sorted(requests, key=best_match, reverse=True)
    extras = [(beat, qs) for beat,qs in ordered if place and len(beat["art_direction"]["shot_starts"]) > 1]
    # Give every scene first refusal on its own subject. Only then let an
    # uncovered scene use a different, labelled detail from the same story.
    context = list(dict.fromkeys(q for group in details.values() for q in group))
    missing = ordered if context and len(ordered) > 1 else []
    for rank, (beat, qs) in enumerate(ordered + missing + extras):
        alternate = rank >= len(ordered) + len(missing)
        supporting = not alternate and rank >= len(ordered)
        if supporting and "photo" in beat:
            continue
        if alternate and ("photo" not in beat or len(used_sha256) >= 10):
            continue
        choices = [] if supporting else _photo_choices(qs, results, place, region, country)
        detail_queries = context if supporting else details.get(beat["beat_index"], [])
        if not alternate:
            closeups = [(0, c, "detail") for query in detail_queries
                        for c in results.get(query, []) if _detail_matches(query, c)]
            closeups.sort(key=lambda item: (item[1].get("license") == "pdm",
                                             len(_tokenize(item[1]["title"]))))
            choices.extend(closeups)
        if not alternate:
            counts.append(len(choices))
        pick = None
        for score, c, regional in choices:
            url = c["url"]
            if len(attempted) >= 22 or time.monotonic() >= deadline:
                break
            title = c["title"].casefold()
            if place:
                title = re.sub(r"[ _-]*[0-9]+$", "", title).strip()
            identity = (c["creator"].casefold(), title)
            urls = list(dict.fromkeys((url, c.get("original_url") or url)))
            if used_urls.intersection(urls + [c["foreign_landing_url"]]) or identity in titles:
                continue
            for candidate_url in urls:
                if candidate_url in attempted or len(attempted) >= 22 or time.monotonic() >= deadline:
                    continue
                attempted.add(candidate_url)
                try:
                    img, digest = _get_photo(candidate_url)
                    break
                except (OSError, ValueError, Image.DecompressionBombError) as exc:
                    code = str(getattr(exc, "code", type(exc).__name__))
                    failures[code] = failures.get(code, 0) + 1
            else:
                continue
            if digest in used_sha256:
                continue
            used_sha256.add(digest)
            titles.add(identity)
            used_urls.update(urls + [c["foreign_landing_url"]])
            query = next((q for q in detail_queries
                          if c in results.get(q, [])), qs[0]) if regional == "detail" else qs[0]
            credit = dict(_photo_credit(c), query=query, sha256=digest,
                          width=img.width, height=img.height, changes="Crop, paper texture and color grade")
            img.thumbnail((2100, 1920), Image.Resampling.LANCZOS)
            img = ImageEnhance.Color(img).enhance(.81)
            img = ImageEnhance.Contrast(img).enhance(1.14)
            path = directory / (digest + ".jpg")
            _atomic_save_jpeg(img, path)
            cfg["_job_photos"][digest] = path.resolve().as_uri()
            cfg.setdefault("_attributions", []).append(credit)
            pick = dict(id=digest, credit=credit, regional=bool(regional), scope=regional)
            break
        if alternate:
            if pick:
                beat["alternate_photo"] = pick
            continue
        if not pick:
            continue
        beat.pop("scene_design", None)
        beat["photo"] = pick
        beat["teaching_intent"].update(renderer="photo", skills=["comp.photo"])
        sc = cfg["scenes"][beat["scene_index"]]
        headline = sc.get("title") or beat["headline"]
        if not quantities_supported(headline, sc["narr"]):
            headline = beat["headline"]
        beat["headline"] = " ".join(headline.split()[:4])
    for beat, _ in requests:
        if "photo" in beat:
            first = beat["photo"]["id"]
            second = beat.get("alternate_photo", beat["photo"])["id"]
            ad = beat["art_direction"]
            ad["shot_assets"] = [second if i % 2 else first for i in range(len(ad["shot_starts"]))]
    if used_sha256:
        import collage
        texture = collage.catalog()[collage.TEXTURE]
        cfg["_attributions"].append(dict(texture, title="Paper texture", source_url=texture["source"]))
    prefix = "::notice::" if os.getenv("GITHUB_ACTIONS") == "true" and os.getenv("JOB_ID") else ""
    print(prefix + "[media] distinct photographs:", len(used_sha256), "of", len(requests), "requested beats",
          "choices", counts, "download errors", failures)
