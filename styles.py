"""Readers Mix visual style packs — 6 distinct pro reel aesthetics, font caching,
auto-selection by topic/goal/tone, and controlled randomness."""
from __future__ import annotations

import hashlib
import os
import random
import re
import urllib.request

import scene_engine
from pathlib import Path
from typing import Any

# Free Google Fonts only (all RTL Arabic supported)
GOOGLE_FONT_SPECS: dict[str, str] = {
    "El Messiri": "El+Messiri:wght@600;700",
    "Tajawal": "Tajawal:wght@500;700;800",
    "Lalezar": "Lalezar",
    "Almarai": "Almarai:wght@400;700;800",
    "Amiri": "Amiri:wght@400;700",
    "Changa": "Changa:wght@600;700;800",
    "Reem Kufi": "Reem+Kufi:wght@600;700",
}

# Bundled local fonts in repo/fonts/
LOCAL_BUNDLED_FONTS: dict[str, str] = {
    "Cairo": "Cairo.ttf",
    "PlaypenSansArabic": "PlaypenSansArabic.ttf",
    "Montserrat": "Montserrat.ttf",
}

STYLE_PACKS: dict[str, dict[str, Any]] = {
    "cinematic_dark": {
        "id": "cinematic_dark",
        "name_ar": "سينمائي داكن",
        "name_en": "Cinematic Dark",
        "description_ar": "إطار سينمائي عريض، إضاءة درامية داكنة، وخطوط فخمة للغموض وعلم النفس والقصص العميقة.",
        "theme": "dark",
        "display_font": "El Messiri",
        "body_font": "Tajawal",
        "google_fonts": ["El Messiri", "Tajawal"],
        "bg": "#07090D",
        "bg2": "#10141C",
        "surface": "rgba(12, 16, 24, 0.78)",
        "text": "#F5F2EA",
        "muted": "#C9C4B8",
        "accents": [
            {"accent": "#F5B942", "accent2": "#FFE08A", "accent_ink": "#0B0D12"},
            {"accent": "#E76F51", "accent2": "#F4A261", "accent_ink": "#0B0D12"},
            {"accent": "#4ECDC4", "accent2": "#A8F0EA", "accent_ink": "#071314"},
        ],
        "caption_anims": ["karaoke", "slide_up"],
        "transitions": ["fade_color", "zoom_blur", "light_leak", "cut"],
        "scene_layouts": ["full_bleed", "letterbox_focus", "editorial_offset"],
        "hook_variant": "cinema_letterbox",
        "cta_variant": "cinema_slate",
        "media_grade": "cinema_dark",
        "suggested_music": "cinematic",
        "radius": "18px",
        "best_for_goals": ["story", "educational", "book"],
        "keywords": [
            "نفس", "نفسي", "علم النفس", "غموض", "سر", "أسرار", "فراسة", "لغة الجسد",
            "خفي", "عقل", "لاوعي", "تاريخ", "حقيقة صادمة", "قصة", "ظلام", "تأثير",
            "psychology", "mystery", "dark", "secret", "mind", "story", "documentary",
        ],
    },
    "bold_kinetic": {
        "id": "bold_kinetic",
        "name_ar": "حركي جريء",
        "name_en": "Bold Kinetic",
        "description_ar": "ألوان جريئة، تايبوغرافي ضخم، وقفزات سريعة للنصائح العملية والقوائم والتحفيز.",
        "theme": "dark",
        "display_font": "Lalezar",
        "body_font": "Cairo",
        "google_fonts": ["Lalezar"],
        "bg": "#0F1024",
        "bg2": "#1A183B",
        "surface": "rgba(22, 22, 48, 0.92)",
        "text": "#FFFFFF",
        "muted": "#D8DCFF",
        "accents": [
            {"accent": "#B8FF3B", "accent2": "#E4FF9E", "accent_ink": "#0D1105"},
            {"accent": "#FF4D6D", "accent2": "#FF9EB0", "accent_ink": "#FFFFFF"},
            {"accent": "#FFE600", "accent2": "#FFF38A", "accent_ink": "#141200"},
        ],
        "caption_anims": ["word_pop", "boxed_highlight"],
        "transitions": ["whip_left", "zoom_punch", "whip_right", "cut"],
        "scene_layouts": ["kinetic_solid", "polaroid_tilted", "kinetic_banner"],
        "hook_variant": "kinetic_slam",
        "cta_variant": "pop_action",
        "media_grade": "vivid_pop",
        "suggested_music": "upbeat",
        "radius": "26px",
        "best_for_goals": ["tips", "motivational"],
        "keywords": [
            "نصائح", "نصيحة", "عادات", "عادة", "إنتاجية", "نجاح", "تحفيز", "انضباط",
            "خطوات", "طرق", "قواعد", "سريعة", "غيّر حياتك", "تطوير الذات", "تركيز",
            "tips", "habits", "productivity", "motivation", "list", "hacks", "discipline",
        ],
    },
    "minimal_editorial": {
        "id": "minimal_editorial",
        "name_ar": "تحريري هادئ",
        "name_en": "Minimal Editorial",
        "description_ar": "طابع مجلة راقية بخلفية ورقية دافئة وخط أميري كلاسيكي للاقتباسات والكتب والحكم.",
        "theme": "light",
        "display_font": "Amiri",
        "body_font": "Almarai",
        "google_fonts": ["Amiri", "Almarai"],
        "bg": "#EFE9DC",
        "bg2": "#E5DDD0",
        "surface": "rgba(255, 252, 245, 0.90)",
        "text": "#181A17",
        "muted": "#52524A",
        "accents": [
            {"accent": "#236443", "accent2": "#3D8C63", "accent_ink": "#FAF7F0"},
            {"accent": "#B44C34", "accent2": "#D8735B", "accent_ink": "#FAF7F0"},
            {"accent": "#8C6226", "accent2": "#B88943", "accent_ink": "#FAF7F0"},
        ],
        "caption_anims": ["slide_up", "karaoke"],
        "transitions": ["fade_color", "mask_wipe", "cut"],
        "scene_layouts": ["editorial_framed", "editorial_quote_spread", "editorial_clean"],
        "hook_variant": "magazine_cover",
        "cta_variant": "book_colophon",
        "media_grade": "editorial_warm",
        "suggested_music": "ambient",
        "radius": "10px",
        "best_for_goals": ["book"],
        "keywords": [
            "كتاب", "كتب", "قراءة", "اقتباس", "حكمة", "فلسفة", "تأمل", "هدوء",
            "معنى", "أدب", "رواية", "ملخص كتاب", "فكرة", "سلام داخلي", "صمت",
            "quote", "book", "philosophy", "minimal", "calm", "wisdom", "reading",
        ],
    },
    "split_story": {
        "id": "split_story",
        "name_ar": "قصصي مقسّم",
        "name_en": "Split Story",
        "description_ar": "شاشة مقسّمة بين صورة مؤطّرة بالأعلى وسرد منظم بالأسفل للقصص والمقارنات.",
        "theme": "dark",
        "display_font": "Changa",
        "body_font": "Tajawal",
        "google_fonts": ["Changa", "Tajawal"],
        "bg": "#0B1320",
        "bg2": "#132033",
        "surface": "rgba(18, 30, 48, 0.90)",
        "text": "#F4F7FB",
        "muted": "#B5C5DA",
        "accents": [
            {"accent": "#FF8C42", "accent2": "#FFC08A", "accent_ink": "#160B02"},
            {"accent": "#2EC4B6", "accent2": "#8CE8DF", "accent_ink": "#041A18"},
            {"accent": "#E56B6F", "accent2": "#F7AEB1", "accent_ink": "#1A0708"},
        ],
        "caption_anims": ["boxed_highlight", "karaoke"],
        "transitions": ["mask_wipe", "whip_left", "whip_right", "zoom_punch"],
        "scene_layouts": ["split_top_photo", "split_card_deck", "full_bleed"],
        "hook_variant": "split_opener",
        "cta_variant": "split_outro",
        "media_grade": "slate_story",
        "suggested_music": "lofi",
        "radius": "22px",
        "best_for_goals": ["comparison", "story"],
        "keywords": [
            "مقارنة", "الفرق", "بين", "قبل وبعد", "سيرة", "رحلة", "تجربة", "حدث",
            "حكاية", "موقف", "لماذا ينجح", "لماذا يفشل", "الناجحون", "الفارق",
            "compare", "versus", "vs", "biography", "journey", "case study",
        ],
    },
    "notebook_card": {
        "id": "notebook_card",
        "name_ar": "بطاقات ودفتر",
        "name_en": "Notebook Card",
        "description_ar": "لوح شبكي مع بطاقات ملاحظات ورقية وتظليل ماركر للشرح الدراسي والملخصات.",
        "theme": "dark",
        "display_font": "Cairo",
        "body_font": "Cairo",
        "accent_font": "PlaypenSansArabic",
        "google_fonts": [],
        "bg": "#0F1916",
        "bg2": "#162420",
        "surface": "#FAF6EC",
        "card_ink": "#151D19",
        "card_muted": "#4B5952",
        "text": "#F4F7F2",
        "muted": "#BDD1C6",
        "accents": [
            {"accent": "#7FE35A", "accent2": "#C3F5AE", "accent_ink": "#0A1707"},
            {"accent": "#FFD166", "accent2": "#FFE8AD", "accent_ink": "#1C1400"},
            {"accent": "#56CFE1", "accent2": "#A8EBF5", "accent_ink": "#05191D"},
        ],
        "caption_anims": ["boxed_highlight", "word_pop"],
        "transitions": ["whip_right", "mask_wipe", "whip_left", "cut"],
        "scene_layouts": ["flashcard_center", "notebook_pinned", "flashcard_split"],
        "hook_variant": "pinned_flashcard",
        "cta_variant": "bookmark_card",
        "media_grade": "notebook_soft",
        "suggested_music": "pad",
        "radius": "24px",
        "best_for_goals": ["educational"],
        "keywords": [
            "تعلم", "تعلّم", "دراسة", "مذاكرة", "شرح", "دليل", "ملخص", "كيف تتعلم",
            "قاعدة", "مبدأ", "مفاهيم", "تنظيم", "تخطيط", "مهارة", "مهارات", "إدارة الوقت",
            "study", "learn", "guide", "framework", "checklist", "notes", "summary",
        ],
    },
    "news_tech": {
        "id": "news_tech",
        "name_ar": "أخبار وتقنية",
        "name_en": "News & Tech",
        "description_ar": "واجهة بث تقنية حادة بزوايا رقمية وتأثير غليتش للذكاء الاصطناعي والخرافات والحقائق.",
        "theme": "dark",
        "display_font": "Reem Kufi",
        "body_font": "Almarai",
        "google_fonts": ["Reem Kufi", "Almarai"],
        "bg": "#060A14",
        "bg2": "#0D1528",
        "surface": "rgba(10, 18, 36, 0.88)",
        "text": "#F0F6FF",
        "muted": "#9BB4D8",
        "accents": [
            {"accent": "#00E5FF", "accent2": "#8CF5FF", "accent_ink": "#03131A"},
            {"accent": "#00FF9D", "accent2": "#99FFD6", "accent_ink": "#031A10"},
            {"accent": "#FF2E5B", "accent2": "#FF8AA3", "accent_ink": "#FFFFFF"},
        ],
        "caption_anims": ["typewriter", "boxed_highlight"],
        "transitions": ["glitch", "flash", "zoom_punch", "mask_wipe"],
        "scene_layouts": ["hud_lower_third", "hud_framed", "hud_data_center"],
        "hook_variant": "breaking_hud",
        "cta_variant": "broadcast_outro",
        "media_grade": "cyber_cool",
        "suggested_music": "tension",
        "radius": "6px",
        "best_for_goals": ["myth"],
        "keywords": [
            "ذكاء اصطناعي", "تقنية", "تكنولوجيا", "مستقبل", "خرافة", "خرافات", "حقيقة",
            "علم", "علماء", "اكتشاف", "أخبار", "إنترنت", "تطبيق", "خوارزمية", "مال", "اقتصاد",
            "ai", "tech", "science", "myth", "fact", "breaking", "news", "future", "glitch",
        ],
    },
    "animated_characters": {
        "id": "animated_characters",
        "name_ar": "رسوم متحركة",
        "name_en": "Animated Characters",
        "description_ar": "شخصيات كرتونية ثنائية الأبعاد بمفاصل متحركة وتعابير وجه وخلفيات مرسومة بالكود للقصص والطرائف والشرح القصصي.",
        "theme": "dark",
        "display_font": "PlaypenSansArabic",
        "body_font": "Cairo",
        "accent_font": "PlaypenSansArabic",
        "google_fonts": [],
        "bg": "#151B26",
        "bg2": "#1F2A3A",
        "surface": "rgba(18, 24, 34, 0.84)",
        "text": "#FFFFFF",
        "muted": "#E5ECF5",
        "accents": [
            {"accent": "#FFD166", "accent2": "#FFE8A3", "accent_ink": "#161205"},
            {"accent": "#7FE35A", "accent2": "#C3F5AE", "accent_ink": "#0A1707"},
            {"accent": "#FF6B6B", "accent2": "#FFA8A8", "accent_ink": "#1E0606"},
        ],
        "caption_anims": ["boxed_highlight", "word_pop"],
        "transitions": ["zoom_punch", "whip_left", "whip_right", "cut"],
        "scene_layouts": ["anim_stage", "anim_stage_wide", "anim_stage_focus"],
        "hook_variant": "cartoon_title",
        "cta_variant": "cartoon_outro",
        "media_grade": "notebook_soft",
        "suggested_music": "upbeat",
        "radius": "22px",
        "best_for_goals": ["story", "educational"],
        "keywords": [
            "مضحك", "طريف", "سخرية", "أنا و", "بداية كل سنة", "أهدافي", "مواقف",
            "حياة يومية", "تنسى", "نسيان", "لماذا ننسى", "كرتون", "رسوم متحركة",
            "humor", "funny", "relatable", "meme", "cartoon", "daily life", "animated",
        ],
    },
}


# =============================================================================
# Readers Mix brand lock — one palette for every visual style.
# Exact values from templates/brand.css / templates/brand.js (main branch).
# Variation between styles comes from design (layout, type, motion), never hue.
# =============================================================================
BRAND_COLORS: dict[str, str] = {
    "green": "#7FE35A",
    "green_mid": "#5EC93B",
    "green_dark": "#4BB42A",
    "bg_top": "#15311B",
    "bg_mid": "#0B1A0E",
    "bg_deep": "#050805",
    "chalk": "#EAF3E6",
    "ink": "#07140A",
    "grey": "#AEB9AE",
    "dim": "#C9D6C9",
}

for _sid, _pack in STYLE_PACKS.items():
    _pack["theme"] = "dark"
    _pack["bg"] = BRAND_COLORS["bg_deep"]
    _pack["bg2"] = BRAND_COLORS["bg_mid"]
    _pack["surface"] = "rgba(11, 26, 14, 0.84)"
    _pack["text"] = BRAND_COLORS["chalk"]
    _pack["muted"] = BRAND_COLORS["dim"]
    _pack["card_ink"] = BRAND_COLORS["chalk"]
    _pack["card_muted"] = BRAND_COLORS["grey"]
    _pack["accents"] = [{
        "accent": BRAND_COLORS["green"],
        "accent2": BRAND_COLORS["green_mid"],
        "accent_ink": BRAND_COLORS["ink"],
    }]
    _pack["media_grade"] = "emerald"

STYLE_ORDER: list[str] = [
    "cinematic_dark",
    "bold_kinetic",
    "minimal_editorial",
    "split_story",
    "notebook_card",
    "news_tech",
    "animated_characters",
]

VALID_STYLES: set[str] = set(STYLE_PACKS.keys()) | {"auto"}

STYLE_ALIASES: dict[str, str] = {
    "auto": "auto",
    "تلقائي": "auto",
    "cinematic": "cinematic_dark",
    "cinematic_dark": "cinematic_dark",
    "سينمائي": "cinematic_dark",
    "سينمائي داكن": "cinematic_dark",
    "kinetic": "bold_kinetic",
    "bold": "bold_kinetic",
    "bold_kinetic": "bold_kinetic",
    "حركي": "bold_kinetic",
    "حركي جريء": "bold_kinetic",
    "minimal": "minimal_editorial",
    "editorial": "minimal_editorial",
    "minimal_editorial": "minimal_editorial",
    "تحريري": "minimal_editorial",
    "تحريري هادئ": "minimal_editorial",
    "split": "split_story",
    "story": "split_story",
    "split_story": "split_story",
    "قصصي": "split_story",
    "قصصي مقسّم": "split_story",
    "قصصي مقسم": "split_story",
    "notebook": "notebook_card",
    "card": "notebook_card",
    "notebook_card": "notebook_card",
    "بطاقات": "notebook_card",
    "دفتر": "notebook_card",
    "بطاقات ودفتر": "notebook_card",
    "news": "news_tech",
    "tech": "news_tech",
    "glitch": "news_tech",
    "news_tech": "news_tech",
    "تقني": "news_tech",
    "أخبار وتقنية": "news_tech",
    "اخبار وتقنية": "news_tech",
    "animated": "animated_characters",
    "animated_characters": "animated_characters",
    "cartoon": "animated_characters",
    "puppet": "animated_characters",
    "رسوم متحركة": "animated_characters",
    "رسوم": "animated_characters",
    "كرتون": "animated_characters",
}

APP_STYLE_OPTIONS: list[dict[str, str]] = [
    {"id": "auto", "label_ar": "تلقائي", "label_en": "Auto"},
] + [
    {
        "id": sid,
        "label_ar": STYLE_PACKS[sid]["name_ar"],
        "label_en": STYLE_PACKS[sid]["name_en"],
    }
    for sid in STYLE_ORDER
]


def normalize_style(raw: Any) -> str:
    """Normalize a style name or Arabic alias to a canonical style id or 'auto'."""
    if raw is None:
        return "auto"
    s = str(raw).strip().lower()
    if not s:
        return "auto"
    if s in STYLE_ALIASES:
        return STYLE_ALIASES[s]
    s_under = re.sub(r"[\s\-]+", "_", s)
    if s_under in STYLE_ALIASES:
        return STYLE_ALIASES[s_under]
    return s_under


def select_style(
    topic: str = "",
    goal: str = "auto",
    tone: str = "",
    cfg: dict[str, Any] | None = None,
    requested: str = "auto",
) -> str:
    """Pick the best visual style pack for a topic, goal, and tone."""
    req = normalize_style(requested)
    if req in STYLE_PACKS:
        return req

    parts = [topic or "", tone or ""]
    g = (goal or "auto").strip().lower()
    if cfg and isinstance(cfg, dict):
        parts.append(str(cfg.get("title") or ""))
        parts.append(str(cfg.get("inferred_goal") or ""))
        parts.append(str(cfg.get("summary") or ""))
        if cfg.get("scenes") and isinstance(cfg["scenes"], list):
            parts.append(str(cfg["scenes"][0].get("title") or ""))
    haystack = " ".join(parts).lower()

    scores: dict[str, float] = {sid: 0.0 for sid in STYLE_ORDER}

    for sid in STYLE_ORDER:
        pack = STYLE_PACKS[sid]
        for kw in pack.get("keywords", []):
            if kw.lower() in haystack:
                scores[sid] += 3.0

    goal_map = {
        "tips": "bold_kinetic",
        "motivational": "bold_kinetic",
        "story": "cinematic_dark",
        "comparison": "split_story",
        "educational": "notebook_card",
        "book": "minimal_editorial",
        "myth": "news_tech",
    }
    if g in goal_map:
        scores[goal_map[g]] += 4.5
    for sid in STYLE_ORDER:
        if g in STYLE_PACKS[sid].get("best_for_goals", []):
            scores[sid] += 1.5

    if any(w in haystack for w in ("مقارنة", "الفرق", "vs")):
        scores["split_story"] += 2.5
    if any(w in haystack for w in ("خرافة", "صادم", "ذكاء اصطناعي", "تقنية")):
        scores["news_tech"] += 2.5
    if any(w in haystack for w in ("اقتباس", "حكمة", "كتاب", "فلسفة")):
        scores["minimal_editorial"] += 2.5
    if any(w in haystack for w in ("نفسي", "غموض", "فراسة", "سر")):
        scores["cinematic_dark"] += 2.5
    if any(w in haystack for w in ("أنا و", "أهدافي", "مضحك", "مواقف", "طريف", "كرتون", "رسوم")):
        scores["animated_characters"] += 3.5

    best_score = max(scores.values())
    if best_score > 0:
        tied = [sid for sid, sc in scores.items() if sc == best_score]
        if len(tied) == 1:
            return tied[0]
        h = int(hashlib.sha256(haystack.encode("utf-8")).hexdigest()[:8], 16)
        return tied[h % len(tied)]

    h = int(hashlib.sha256((haystack or "readersmix").encode("utf-8")).hexdigest()[:8], 16)
    return STYLE_ORDER[h % len(STYLE_ORDER)]


def _download_google_font_family(family: str, spec: str, font_dir: Path) -> str:
    """Download a Google Font family woff2 files into font_dir and return local @font-face CSS."""
    safe_slug = re.sub(r"[^a-zA-Z0-9]+", "_", family).strip("_").lower()
    css_cache = font_dir / f"{safe_slug}.local.css"
    if css_cache.exists():
        text = css_cache.read_text(encoding="utf-8")
        paths = re.findall(r"url\(file://([^)]+)\)", text)
        if paths and all(Path(p).exists() for p in paths):
            return text

    url = f"https://fonts.googleapis.com/css2?family={spec}&display=swap"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            )
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        css = resp.read().decode("utf-8")

    urls = sorted(set(re.findall(r"https://fonts\.gstatic\.com/[^\s)'\"]+\.woff2", css)))
    for idx, u in enumerate(urls):
        h = hashlib.sha256(u.encode("utf-8")).hexdigest()[:12]
        local_f = font_dir / f"{safe_slug}_{idx}_{h}.woff2"
        if not local_f.exists():
            f_req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(f_req, timeout=15) as fr:
                local_f.write_bytes(fr.read())
        css = css.replace(u, f"file://{local_f.resolve()}")

    css_cache.write_text(css, encoding="utf-8")
    return css


def ensure_style_fonts(pack: dict[str, Any], cache_root: Path | str | None, root_dir: Path | str | None = None) -> str:
    """Ensure required Google Fonts for pack are cached locally and return @font-face CSS.
    Never raises on network errors; falls back smoothly to bundled Cairo / PlaypenSansArabic."""
    font_dir = Path(cache_root) / "fonts" if cache_root else Path(__file__).resolve().parent / ".cache" / "fonts"
    font_dir.mkdir(parents=True, exist_ok=True)
    chunks: list[str] = []

    root = Path(root_dir) if root_dir else Path(__file__).resolve().parent
    playpen = root / "fonts" / "PlaypenSansArabic.ttf"
    if playpen.exists():
        chunks.append(
            f"@font-face {{ font-family: 'PlaypenSansArabic'; src: url('file://{playpen.resolve()}') format('truetype'); "
            "font-weight: 400 800; font-display: swap; }"
        )

    for fam in pack.get("google_fonts", []):
        spec = GOOGLE_FONT_SPECS.get(fam)
        if not spec:
            continue
        try:
            chunks.append(_download_google_font_family(fam, spec, font_dir))
        except Exception as exc:
            print(f"[WARN] Could not cache Google Font '{fam}' ({exc}); falling back to local Arabic fonts.")

    return "\n".join(chunks)


def _derive_seed(cfg: dict[str, Any]) -> int:
    """Controlled randomness seed: deterministic if style_seed is set, otherwise varied per reel."""
    explicit = cfg.get("style_seed")
    if explicit is not None and str(explicit).strip() != "":
        h = hashlib.sha256(str(explicit).encode("utf-8")).hexdigest()[:12]
        return int(h, 16)
    salt = os.environ.get("RMR_STYLE_SEED") or os.urandom(8).hex()
    raw = f"{cfg.get('name', '')}|{cfg.get('title', '')}|{salt}"
    return int(hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12], 16)


def resolve_style_runtime(
    cfg: dict[str, Any],
    cache_root: Path | str | None = None,
    root_dir: Path | str | None = None,
    download_fonts: bool = True,
) -> dict[str, Any]:
    """Resolve cfg['style'] into a concrete runtime style spec with controlled randomness
    and per-scene layout variation. Mutates cfg['_style'] and cfg['resolved_style']."""
    requested = normalize_style(cfg.get("style", "auto"))
    style_id = select_style(
        topic=str(cfg.get("title") or cfg.get("name") or ""),
        goal=str(cfg.get("goal") or "auto"),
        tone=str(cfg.get("inferred_goal") or ""),
        cfg=cfg,
        requested=requested,
    )
    pack = STYLE_PACKS[style_id]
    seed = _derive_seed(cfg)
    rng = random.Random(seed)

    # Brand lock: the accent is always the brand neon green (no hue variation).
    accent_choice = pack["accents"][0]
    caption_anim = rng.choice(pack["caption_anims"])
    transitions = list(pack["transitions"])
    rng.shuffle(transitions)

    layouts_pool = list(pack["scene_layouts"])
    scenes = cfg.get("scenes") or []
    scene_layout_plan: list[str] = []
    prev_layout = ""
    for idx, sc in enumerate(scenes):
        if isinstance(sc, dict) and sc.get("layout"):
            chosen = str(sc["layout"])
        else:
            candidates = [l for l in layouts_pool if l != prev_layout] or layouts_pool
            chosen = candidates[(idx + rng.randint(0, len(candidates) - 1)) % len(candidates)]
        scene_layout_plan.append(chosen)
        prev_layout = chosen
        if isinstance(sc, dict):
            sc["_layout"] = chosen
            if idx > 0 and not sc.get("transition"):
                sc["transition"] = transitions[idx % len(transitions)]
            auto_direction = cfg.get("requested_style", requested) == "auto"
            raw_anim = sc.get("animation")
            authored = isinstance(raw_anim, dict) and isinstance(raw_anim.get("characters"), list) and any(isinstance(ch, dict) for ch in raw_anim["characters"])
            if auto_direction:
                # Local fallback only for an explicitly narrated physical action.
                if not authored:
                    from creative_brain import offline_animation
                    local = offline_animation(sc)
                    if local is not None:
                        sc["animation"] = local
                        authored = True
                # Auto is a per-scene choice, not a forced character fallback.
                sc["_use_animation"] = bool(authored and sc.get("type") not in {"stat", "compare", "quote", "checklist", "cta"})
                if sc["_use_animation"]:
                    sc["animation"] = normalize_scene_animation(sc, idx)
            elif style_id == "animated_characters" and sc.get("type") != "cta":
                sc["animation"] = normalize_scene_animation(sc, idx)
                sc["_use_animation"] = True
            else:
                sc["_use_animation"] = False
    assign_scene_graphics(cfg)
    assign_scene_mascot(cfg)
    scene_engine.plan_scenes(cfg)
    scene_layout_plan = [str(sc.get("_layout") or "") for sc in scenes if isinstance(sc, dict)]

    font_css = ensure_style_fonts(pack, cache_root, root_dir) if download_fonts else ""

    resolved = {
        "id": style_id,
        "name_ar": pack["name_ar"],
        "name_en": pack["name_en"],
        "theme": pack["theme"],
        "seed": seed,
        "display_font": pack["display_font"],
        "body_font": pack["body_font"],
        "accent_font": pack.get("accent_font", pack["display_font"]),
        "bg": pack["bg"],
        "bg2": pack["bg2"],
        "surface": pack["surface"],
        "card_ink": pack.get("card_ink", pack["text"]),
        "card_muted": pack.get("card_muted", pack["muted"]),
        "text": pack["text"],
        "muted": pack["muted"],
        "accent": accent_choice["accent"],
        "accent2": accent_choice["accent2"],
        "accent_ink": accent_choice["accent_ink"],
        "caption_anim": caption_anim,
        "transitions": transitions,
        "scene_layouts": scene_layout_plan,
        "hook_variant": pack["hook_variant"],
        "cta_variant": pack["cta_variant"],
        "media_grade": pack["media_grade"],
        "suggested_music": pack["suggested_music"],
        "radius": pack["radius"],
        "font_css": font_css,
    }
    cfg["_style"] = resolved
    cfg["resolved_style"] = style_id
    return resolved


# =============================================================================
# Animated Characters (2D Puppet Rig) Action-Script Normalizer & Fallback
# =============================================================================
VALID_ANIM_BGS = {"studio", "forest", "room", "street", "night_sky", "office", "desert"}
VALID_ANIM_CHARS = {"stickman", "skeleton", "man", "woman", "cat", "dog", "bird", "robot"}
VALID_ANIM_ACTIONS = {
    "idle", "walk", "run", "jump", "hug", "punch", "push", "hit",
    "fall", "fall_flat", "point", "think", "celebrate", "facepalm",
    "shrug", "sit", "talk", "fly", "land",
}
VALID_ANIM_EXPRS = {"normal", "happy", "sad", "shocked", "angry", "thinking"}
VALID_ANIM_PROPS = {"speech", "thought", "icon", "arrow", "desk"}


def _clamp_float(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        v = float(val)
        return max(lo, min(hi, v))
    except (TypeError, ValueError):
        return default


def normalize_scene_animation(sc: dict[str, Any], scene_idx: int = 0) -> dict[str, Any]:
    """Validate and normalize sc['animation'] for animated_characters style.
    Produces a clean, lively fallback mini-scene if LLM output is missing or malformed."""
    raw = sc.get("animation") if isinstance(sc, dict) else None
    sc_type = str((sc or {}).get("type") or "image").lower()

    if not isinstance(raw, dict) or not raw.get("characters"):
        # Sensible, varied fallback animation tailored to scene type
        default_bgs = ["forest", "room", "street", "office", "night_sky", "desert"]
        bg = default_bgs[scene_idx % len(default_bgs)]
        if sc_type == "hook":
            return {
                "bg": bg,
                "characters": [
                    {"id": "c1", "kind": "man", "label": "القارئ", "x": 0.32, "facing": 1, "speaks": True},
                    {"id": "c2", "kind": "woman", "label": "الواقع", "x": 0.72, "facing": -1},
                ],
                "actions": [
                    {"char": "c1", "action": "run", "from_x": 0.22, "to_x": 0.50, "start": 0.0, "end": 0.55, "expr": "happy"},
                    {"char": "c2", "action": "point", "start": 0.2, "end": 1.0, "expr": "normal"},
                    {"char": "c1", "action": "think", "start": 0.55, "end": 1.0, "expr": "shocked"},
                ],
                "props": [{"kind": "icon", "text": "💡", "x": 0.50, "y": 0.34, "start": 0.45, "end": 1.0}],
            }
        if sc_type == "cta":
            return {
                "bg": "forest",
                "characters": [
                    {"id": "c1", "kind": "man", "label": "Readers Mix", "x": 0.36, "facing": 1},
                    {"id": "c2", "kind": "cat", "label": "أنت", "x": 0.66, "facing": -1},
                ],
                "actions": [
                    {"char": "c1", "action": "celebrate", "start": 0.0, "end": 1.0, "expr": "happy"},
                    {"char": "c2", "action": "jump", "start": 0.15, "end": 0.95, "expr": "happy"},
                ],
                "props": [{"kind": "icon", "text": "💚", "x": 0.50, "y": 0.36, "start": 0.1, "end": 1.0}],
            }
        return {
            "bg": bg,
            "characters": [
                {"id": "c1", "kind": "man", "label": "الراوي", "x": 0.36, "facing": 1, "speaks": True},
                {"id": "c2", "kind": "robot" if scene_idx % 2 == 0 else "cat", "label": "الفكرة", "x": 0.68, "facing": -1},
            ],
            "actions": [
                {"char": "c1", "action": "talk", "start": 0.0, "end": 0.65, "expr": "happy"},
                {"char": "c1", "action": "point", "start": 0.65, "end": 1.0, "expr": "happy"},
                {"char": "c2", "action": "think" if sc_type != "stat" else "celebrate", "start": 0.1, "end": 1.0, "expr": "thinking"},
            ],
            "props": [],
        }

    bg = str(raw.get("bg") or "forest").strip().lower()
    if bg not in VALID_ANIM_BGS:
        bg = "forest"

    chars: list[dict[str, Any]] = []
    valid_ids: set[str] = set()
    for i, ch in enumerate(raw.get("characters", [])[:3]):
        if not isinstance(ch, dict):
            continue
        cid = str(ch.get("id") or f"c{i+1}").strip() or f"c{i+1}"
        kind = str(ch.get("kind") or "skeleton").strip().lower()
        if kind == "person":
            kind = "man"
        if kind == "mascot":
            # The headphones mascot is retired: never render it as a character.
            kind = "man"
        if kind not in VALID_ANIM_CHARS:
            kind = "skeleton"
        c_obj: dict[str, Any] = {
            "id": cid,
            "kind": kind,
            "label": str(ch.get("label") or "").strip()[:28],
            "x": _clamp_float(ch.get("x"), 0.14, 0.86, 0.32 + i * 0.34),
            "facing": -1 if str(ch.get("facing", 1)).strip() in ("-1", "left") else 1,
        }
        if ch.get("color") and isinstance(ch.get("color"), str) and ch["color"].startswith("#"):
            c_obj["color"] = ch["color"]
        if ch.get("scale") is not None:
            c_obj["scale"] = _clamp_float(ch.get("scale"), 0.65, 1.35, 1.0)
        if ch.get("speaks"):
            c_obj["speaks"] = True
        chars.append(c_obj)
        valid_ids.add(cid)

    if not chars:
        return normalize_scene_animation({"type": sc_type}, scene_idx)

    actions: list[dict[str, Any]] = []
    for a in (raw.get("actions") or [])[:12]:
        if not isinstance(a, dict):
            continue
        cid = str(a.get("char") or chars[0]["id"]).strip()
        if cid not in valid_ids:
            cid = chars[0]["id"]
        act = str(a.get("action") or "idle").strip().lower()
        kind = next(ch["kind"] for ch in chars if ch["id"] == cid)
        animal_actions = {"idle", "walk", "run", "jump", "sit"}
        if kind == "bird":
            animal_actions = {"idle", "walk", "run", "jump", "fly", "land"}
        if (act not in VALID_ANIM_ACTIONS or (act in {"fly","land"} and kind != "bird")
                or (kind in {"cat", "dog", "bird"} and act not in animal_actions)):
            act = "idle"
        st = _clamp_float(a.get("start"), 0.0, 0.95, 0.0)
        en = _clamp_float(a.get("end"), st + 0.05, 1.0, 1.0)
        a_obj: dict[str, Any] = {"char": cid, "action": act, "start": st, "end": en}
        if a.get("from_x") is not None:
            a_obj["from_x"] = _clamp_float(a.get("from_x"), 0.10, 0.90, 0.3)
        if a.get("to_x") is not None:
            a_obj["to_x"] = _clamp_float(a.get("to_x"), 0.10, 0.90, 0.6)
        expr = str(a.get("expr") or "").strip().lower()
        if expr in VALID_ANIM_EXPRS:
            a_obj["expr"] = expr
        if a.get("impact"):
            a_obj["impact"] = True
        actions.append(a_obj)

    props: list[dict[str, Any]] = []
    for pr in (raw.get("props") or [])[:6]:
        if not isinstance(pr, dict):
            continue
        pkind = str(pr.get("kind") or "icon").strip().lower()
        if pkind not in VALID_ANIM_PROPS:
            pkind = "icon"
        st = _clamp_float(pr.get("start"), 0.0, 0.95, 0.0)
        en = _clamp_float(pr.get("end"), st + 0.05, 1.0, 1.0)
        props.append({
            "kind": pkind,
            "text": str(pr.get("text") or "").strip()[:36],
            "x": _clamp_float(pr.get("x"), 0.18, 0.82, 0.5),
            "y": _clamp_float(pr.get("y"), 0.28, 0.65, 0.36),
            "start": st,
            "end": en,
        })

    return {"bg": bg, "characters": chars, "actions": actions, "props": props}


# =============================================================================
# Topic-driven graphics: neon line-art motifs + infographic pieces
# =============================================================================
MOTIF_KEYWORDS: dict[str, list[str]] = {
    "brain": ["دماغ", "عقل", "تفكير", "نفسي", "نفس", "ذكاء", "brain", "mind", "think"],
    "memory": ["ذاكرة", "تنسى", "نسيان", "حفظ", "تذكر", "memory", "forget"],
    "book": ["كتاب", "كتب", "قراءة", "تقرأ", "اقرأ", "رواية", "ملخص", "book", "read"],
    "clock": ["وقت", "ساعة", "دقائق", "متأخر", "إدارة الوقت", "time", "clock"],
    "money": ["مال", "أموال", "ثروة", "ادخار", "استثمار", "اقتصاد", "دخل", "money", "wealth"],
    "heart": ["قلب", "حب", "مشاعر", "علاقات", "heart", "love", "emotion"],
    "chip": ["ذكاء اصطناعي", "الذكاء الاصطناعي", "اصطناعي", "روبوت", "تقنية", "تكنولوجيا", "خوارزمية", "تطبيق", "ai", "tech", "chip"],
    "chart": ["إنتاجية", "نمو", "تطور", "إحصاء", "نتائج", "تقدم", "chart", "growth", "progress"],
    "target": ["هدف", "أهداف", "أهدافي", "غاية", "goal", "target"],
    "lightbulb": ["فكرة", "أفكار", "إلهام", "حل", "ابتكار", "idea", "insight"],
    "eye": ["فراسة", "لغة الجسد", "نظرة", "عين", "انتبه", "eye", "body language"],
    "moon": ["نوم", "ليل", "سهر", "أحلام", "sleep", "night"],
    "sun": ["صباح", "فجر", "استيقاظ", "طاقة", "morning", "sunrise"],
    "key": ["سر", "أسرار", "مفتاح", "secret", "key"],
    "lock": ["انضباط", "التزام", "أمان", "سيطرة", "discipline", "control"],
    "ladder": ["خطوات", "خطوة", "تدرج", "سلم", "steps", "ladder"],
    "mountain": ["نجاح", "قمة", "تحدي", "صعب", "success", "challenge"],
    "path": ["طريق", "رحلة", "مسار", "journey", "path"],
    "hourglass": ["صبر", "انتظار", "عمر", "patience"],
    "calendar": ["سنة", "عام", "أسبوع", "يوم", "بداية", "يناير", "year", "calendar"],
    "pen": ["اكتب", "كتابة", "دوّن", "ملاحظات", "write", "notes"],
    "speech": ["كلام", "حديث", "تواصل", "حوار", "talk", "communication"],
    "people": ["الناس", "أشخاص", "مجتمع", "أصدقاء", "people", "social"],
    "scale": ["مقارنة", "الفرق", "توازن", "عدل", "compare", "balance"],
    "flame": ["حماس", "شغف", "تحفيز", "motivation", "passion"],
    "leaf": ["هدوء", "سلام", "صحة", "طبيعة", "calm", "health"],
    "globe": ["عالم", "مستقبل", "سفر", "world", "future"],
    "rocket": ["انطلاق", "ابدأ", "طموح", "start", "launch"],
    "shield": ["خوف", "حماية", "ثقة", "شجاعة", "fear", "confidence"],
    "puzzle": ["مشكلة", "لغز", "حل المشكلة", "problem", "puzzle"],
    "headphones": ["استماع", "بودكاست", "listen", "podcast"],
    "microphone": ["تحدث", "صوت", "خطاب", "speak", "voice"],
    "star": ["تميز", "موهبة", "أفضل", "star", "best"],
    "compass": ["قرار", "اتجاه", "اختيار", "decision", "direction"],
    "battery": ["تعب", "إرهاق", "طاقة", "احتراق", "tired", "burnout", "energy"],
    "checklist": ["قائمة", "مهام", "عادات", "نصائح", "checklist", "habits", "tips"],
}
MOTIF_IDS: list[str] = list(MOTIF_KEYWORDS.keys())
INFOGRAPHIC_KINDS = {"counter", "ring", "bars", "timeline", "checklist", "versus", "motif"}


def pick_motif(text: str, fallback_idx: int = 0) -> str:
    """Choose the neon line-art motif whose keywords best match the scene/topic text."""
    hay = str(text or "").lower()
    best, best_score = "", 0
    for mid, kws in MOTIF_KEYWORDS.items():
        # Longer, more specific phrases weigh more ("ذكاء اصطناعي" beats "ذكاء").
        score = sum(len(kw) for kw in kws if kw.lower() in hay)
        if score > best_score:
            best, best_score = mid, score
    if best:
        return best
    order = ["lightbulb", "book", "star", "compass", "rocket", "leaf"]
    return order[fallback_idx % len(order)]


def _motif_scores(text: str) -> dict[str, int]:
    hay = str(text or "").lower()
    return {mid: sum(len(kw) for kw in kws if kw.lower() in hay) for mid, kws in MOTIF_KEYWORDS.items()}


def pick_motif_weighted(scene_text: str, topic_text: str, fallback_idx: int = 0) -> str:
    """Pick a motif from scene keywords (weight 1.0) plus topic keywords (weight 0.6)."""
    ss = _motif_scores(scene_text)
    ts = _motif_scores(topic_text)
    best, best_score = "", 0.0
    for mid in MOTIF_KEYWORDS:
        score = ss[mid] + 0.6 * ts[mid]
        if score > best_score:
            best, best_score = mid, score
    if best:
        return best
    return pick_motif("", fallback_idx)

def assign_scene_graphics(cfg: dict[str, Any]) -> None:
    """Attach per-scene topic graphics (_motif, _infographic) using LLM hints when valid,
    otherwise topic/scene keyword matching, with a safe fallback."""
    topic_text = " ".join(str(cfg.get(k) or "") for k in ("title", "topic", "inferred_goal", "summary"))
    for idx, sc in enumerate(cfg.get("scenes") or []):
        if not isinstance(sc, dict):
            continue
        hint = str(sc.get("motif") or "").strip().lower()
        scene_text = " ".join(
            str(sc.get(k) or "") for k in ("title", "subtitle", "badge", "narr", "good", "bad")
        )
        if hint in MOTIF_KEYWORDS:
            motif = hint
        else:
            # Scene wording leads; the overall topic adds context so a generic
            # scene word (e.g. "مهام") does not override the subject (e.g. AI).
            motif = pick_motif_weighted(scene_text, topic_text, idx)
        sc["_motif"] = motif

        g_hint = str(sc.get("graphic") or "").strip().lower()
        st = str(sc.get("type") or "").lower()
        if g_hint in INFOGRAPHIC_KINDS:
            graphic = g_hint
        elif st == "stat":
            graphic = "ring" if sc.get("ring_pct") is not None else "counter"
        elif st == "checklist":
            graphic = "checklist"
        elif st == "compare":
            graphic = "versus"
        elif st in ("image", "icon") and idx % 3 == 2:
            graphic = "bars" if motif in ("chart", "money", "target") else "motif"
        else:
            graphic = "motif"
        sc["_infographic"] = graphic


# =============================================================================
# Brand Mascot ("Mixie"): per-scene expression, gesture & visibility planner
# =============================================================================
VALID_MASCOT_EXPRS = {"happy", "shocked", "thinking", "sad", "talking"}
VALID_MASCOT_GESTURES = {"wave", "point", "think", "celebrate", "shrug", "react"}


def assign_scene_mascot(cfg: dict[str, Any]) -> None:
    """Attach validated per-scene mascot reactions (_mascot) with smart fallbacks.
    Mascot appears on the hook, key beats, and outro without crowding every single frame."""
    scenes = cfg.get("scenes") or []
    total = len(scenes)
    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        raw = sc.get("mascot")
        st_type = str(sc.get("type") or "").lower()
        title_txt = str(sc.get("title") or "")

        # Smart scene-type default
        if idx == 0 or st_type == "hook":
            def_show = True
            def_expr = "shocked" if ("!" in title_txt or "؟" in title_txt or "لماذا" in title_txt) else "happy"
            def_gest = "react" if def_expr == "shocked" else "wave"
        elif st_type == "cta":
            def_show = True
            def_expr = "happy"
            def_gest = "celebrate"
        elif st_type == "stat":
            def_show = True
            def_expr = "shocked"
            def_gest = "point"
        elif st_type == "compare":
            def_show = True
            def_expr = "thinking"
            def_gest = "shrug"
        elif st_type == "checklist":
            def_show = True
            def_expr = "happy"
            def_gest = "point"
        elif st_type == "quote":
            def_show = (total <= 5 or idx % 2 == 1)
            def_expr = "thinking"
            def_gest = "think"
        else:
            # Show on key beats (e.g. beat 2 or alternating beats)
            def_show = (idx == 1 or idx % 2 == 0)
            def_expr = "talking" if idx % 2 == 1 else "happy"
            def_gest = "point" if idx % 2 == 1 else "react"

        expr, gest, show = def_expr, def_gest, def_show
        if isinstance(raw, bool):
            show = raw
        elif isinstance(raw, str):
            tok = raw.strip().lower()
            if tok in ("off", "none", "false", "hide"):
                show = False
            elif tok in VALID_MASCOT_EXPRS:
                show, expr = True, tok
            elif tok in VALID_MASCOT_GESTURES:
                show, gest = True, tok
        elif isinstance(raw, dict):
            if "show" in raw:
                show = bool(raw["show"])
            re_expr = str(raw.get("expr") or raw.get("expression") or "").strip().lower()
            re_gest = str(raw.get("gesture") or "").strip().lower()
            if re_expr in VALID_MASCOT_EXPRS:
                expr = re_expr
            if re_gest in VALID_MASCOT_GESTURES:
                gest = re_gest

        # Owner decision: the mascot head is removed from every video.
        sc["_mascot"] = {
            "show": False,
            "expr": expr,
            "gesture": gest,
        }
