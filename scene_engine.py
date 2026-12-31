"""Intelligent Cinematic Scene Engine for Readers Mix Reels.

Analyzes each Arabic script segment and produces a meaning-driven visual plan
(_scene_plan) covering:
  - Four scene categories: hook, story, comparison_explanation, impact_ending
  - Retention arc stage: attention -> curiosity -> information -> development -> payoff -> ending
  - Content-matched layout selection (no random template alternation)
  - Camera motion, text entrance, and transition choreography with anti-repetition
  - Emphasis keyword extraction and synchronization with narration word timings
  - Visual asset strategy (photo vs procedural) with image-reuse prevention

Zero extra AI API calls: uses deterministic Arabic semantic heuristics over the
existing script/metadata, plus optional validated per-scene hints from the single
existing writer call.
"""

from __future__ import annotations

import hashlib
import random
import re
from typing import Any

SCENE_CATEGORIES = (
    "hook",
    "story",
    "comparison_explanation",
    "impact_ending",
)

RETENTION_STAGES = (
    "attention",
    "curiosity",
    "information",
    "development",
    "payoff",
    "ending",
)

CATEGORY_LAYOUTS: dict[str, tuple[str, ...]] = {
    "hook": (
        "hook_kinetic_slam",
        "hook_question_spotlight",
        "hook_editorial_split",
    ),
    "story": (
        "story_parallax_frame",
        "story_editorial_lower",
        "story_typographic_stage",
        "story_quote_cinema",
    ),
    "comparison_explanation": (
        "cmp_before_after",
        "cmp_right_wrong",
        "cmp_two_column",
        "exp_numbered_points",
        "exp_visual_diagram",
        "exp_stat_dashboard",
        "exp_keyword_spotlight",
    ),
    "impact_ending": (
        "ending_signature_statement",
        "ending_editorial_seal",
        "ending_kinetic_takeaway",
    ),
}

ALL_LAYOUTS: set[str] = {
    lay for lays in CATEGORY_LAYOUTS.values() for lay in lays
}

CONCEPTS = (
    "hook_collision",
    "phone_mockup",
    "counter_flip",
    "steps_podium",
    "glass_cards",
    "stamp_wrong",
    "progress_ring",
    "checklist",
    "compare_split",
    "cta_follow",
    "icon_glyph",
)

_PHONE_RE = re.compile(r"هاتف|تطبيق|جوال|موبايل|شاشة|تصفح|تطبيقات")
_STEP_RE = re.compile(r"الخطوة\s*[0-9\u0660-\u0669]+|الخطوة\s+(?:الاولي|الاولى|الثانية|الثالثة|الرابعة|الاخيرة)")
_PERCENT_RE = re.compile(r"%|٪|بالمئة|بالمائة")
_PHONE_FALLBACKS = ("glass_cards", "icon_glyph", "counter_flip", "phone_mockup")

CAMERA_MOTIONS = (
    "push_in",
    "pull_out",
    "pan_rtl",
    "pan_ltr",
    "drift_up",
    "parallax_float",
)

TEXT_ENTRANCES = (
    "word_rise",
    "mask_reveal",
    "split_slide",
    "scale_punch",
)

SCENE_TRANSITIONS = (
    "zoom_blur",
    "whip_left",
    "whip_right",
    "light_leak",
    "fade_color",
    "mask_wipe",
    "zoom_punch",
    "flash",
)

# Transitions that read clearly on a phone screen. Subtle fades / light leaks made
# consecutive cuts look like the same slide, so the planner cycles strong, distinct types.
STRONG_TRANSITIONS = (
    "whip_left",
    "zoom_blur",
    "mask_wipe",
    "flash",
    "whip_right",
    "zoom_punch",
)

PHOTO_FRIENDLY_LAYOUTS = {
    "hook_editorial_split",
    "hook_question_spotlight",
    "hook_kinetic_slam",
    "story_parallax_frame",
    "story_editorial_lower",
    "story_quote_cinema",
}

PROCEDURAL_PREFERRED_LAYOUTS = {
    "cmp_before_after",
    "cmp_right_wrong",
    "cmp_two_column",
    "exp_numbered_points",
    "exp_visual_diagram",
    "exp_stat_dashboard",
    "ending_signature_statement",
    "ending_editorial_seal",
    "ending_kinetic_takeaway",
}

# Layouts that draw their own rich procedural graphic (panels, rows, nodes, ring).
GRAPHIC_LAYOUTS = {
    "cmp_before_after",
    "cmp_right_wrong",
    "cmp_two_column",
    "exp_numbered_points",
    "exp_visual_diagram",
    "exp_stat_dashboard",
}

_ROLE_ALIASES = {
    "hook": "hook",
    "opening": "hook",
    "attention": "hook",
    "story": "story",
    "narrative": "story",
    "quote": "story",
    "comparison": "comparison_explanation",
    "compare": "comparison_explanation",
    "explanation": "comparison_explanation",
    "explain": "comparison_explanation",
    "comparison_explanation": "comparison_explanation",
    "stat": "comparison_explanation",
    "checklist": "comparison_explanation",
    "impact": "impact_ending",
    "ending": "impact_ending",
    "conclusion": "impact_ending",
    "outro": "impact_ending",
    "cta": "impact_ending",
    "impact_ending": "impact_ending",
}

_QUESTION_CUES = (
    "؟", "?", "لماذا", "هل ", "كيف ", "ما هو", "ما هي", "ما سر", "هل تعلم", "هل تساءلت",
)
_BEFORE_CUES = ("قبل ", "سابقًا", "سابقا", "قديماً", "قديما", "الأمس", "في البداية")
_AFTER_CUES = ("بعد ", "وبعد", "بعدها", "لاحقًا", "لاحقا", "اليوم", "في النهاية", "النتيجة")
_RIGHT_WRONG_CUES = (
    "خطأ", "الخطأ", "خرافة", "تجنب", "لا تفعل", "صح", "الصحيح", "الصحيحة",
    "الصواب", "الحقيقة", "القاعدة", "افعل",
)
_TWO_COL_CUES = (
    "مقابل", "بينما", "الفرق", "بدلاً", "بدلا", "عكس", "على عكس", "أما ", "في المقابل",
)
_LIST_CUES = (
    "أولًا", "أولا", "ثانيًا", "ثانيا", "ثالثًا", "ثالثا", "خطوات", "طرق",
    "عادات", "قواعد", "أسرار", "نقاط", "أسباب",
)
_DIAGRAM_CUES = (
    "لأن", "بسبب", "يؤدي", "ينتج", "يعمل ك", "يعيد", "يحذف", "يثبت",
    "تبدأ بـ", "ثم ", "فتكون النتيجة", "الآلية", "كيف يعمل", "السر هو",
)
_STORY_CUES = ("القصة", "قصة ", "تخيّل", "تخيل", "حكاية", "تجربة", "ذات يوم", "شعور", "حياتك")
_CONCLUSION_CUES = (
    "الخلاصة", "تذكر", "تذكّر", "في النهاية", "ابدأ اليوم", "الرسالة", "تابعنا", "التعليقات",
)

_AR_STOPWORDS = {
    "في", "من", "على", "إلى", "الى", "عن", "مع", "هذا", "هذه", "ذلك", "تلك",
    "التي", "الذي", "الذين", "أن", "إن", "ان", "هو", "هي", "هم", "أنت", "انت",
    "كل", "أو", "او", "بل", "ثم", "لكن", "لا", "ما", "لم", "لن", "قد", "كان",
    "كانت", "يكون", "تكون", "عند", "بين", "حتى", "فقط", "إذا", "اذا", "لو",
    "كما", "أكثر", "اكثر", "هنا", "هناك", "لها", "له", "لهم", "لك", "بك",
    "فيها", "فيه", "منها", "منه", "التي", "الذي", "دون", "بلا", "نحو",
}

_AR_DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_PUNCT_RE = re.compile(r'[؟?!.,،؛:«»"\'()\[\]{}\-–—…]')
_NUMBER_RE = re.compile(r"\d+[\d.,]*\s*(?:%|٪|×|ساعة|ساعات|دقيقة|دقائق|أيام|يوم|أسابيع|أضعاف|مرات)?")


def normalize_ar(text: str) -> str:
    """Normalize Arabic text for robust matching (strip diacritics, punctuation, unify alef/taa)."""
    s = _AR_DIACRITICS_RE.sub("", str(text or ""))
    s = _PUNCT_RE.sub(" ", s)
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return " ".join(s.lower().split())


def _scene_text(sc: dict[str, Any]) -> str:
    parts = [
        sc.get("badge"),
        sc.get("title"),
        sc.get("subtitle"),
        sc.get("narr"),
        sc.get("bad_label"),
        sc.get("bad"),
        sc.get("good_label"),
        sc.get("good"),
        sc.get("cta_text"),
    ]
    if isinstance(sc.get("items"), list):
        parts.extend(sc["items"])
    return " ".join(str(p or "").strip() for p in parts if p)


def _derive_seed(cfg: dict[str, Any]) -> int:
    key = "|".join(
        str(cfg.get(k) or "")
        for k in ("job_id", "name", "title", "topic", "resolved_style", "style")
    )
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big")


def has_question_cue(sc: dict[str, Any]) -> bool:
    txt = f"{sc.get('title', '')} {sc.get('narr', '')}"
    return any(cue in txt for cue in _QUESTION_CUES)


def has_before_after_cue(sc: dict[str, Any]) -> bool:
    txt = _scene_text(sc)
    return any(c in txt for c in _BEFORE_CUES) and any(c in txt for c in _AFTER_CUES)


def has_right_wrong_cue(sc: dict[str, Any]) -> bool:
    txt = _scene_text(sc)
    hits = sum(1 for c in _RIGHT_WRONG_CUES if c in txt)
    return hits >= 2 or (sc.get("type") == "compare" and hits >= 1)


def has_two_column_cue(sc: dict[str, Any]) -> bool:
    txt = _scene_text(sc)
    return any(c in txt for c in _TWO_COL_CUES)


def has_list_cue(sc: dict[str, Any]) -> bool:
    if sc.get("type") == "checklist" or (isinstance(sc.get("items"), list) and len(sc["items"]) >= 2):
        return True
    txt = _scene_text(sc)
    return any(c in txt for c in _LIST_CUES)


def has_diagram_cue(sc: dict[str, Any]) -> bool:
    txt = _scene_text(sc)
    return any(c in txt for c in _DIAGRAM_CUES)


def classify_scene(sc: dict[str, Any], index: int, total: int) -> str:
    """Classify a scene into one of the four intelligent categories."""
    st = str(sc.get("type") or "image").strip().lower()

    # 1. Explicit structural types take priority for opening and closing
    if index == 0 or st == "hook":
        return "hook"
    if st == "cta":
        return "impact_ending"

    # 2. Validated optional LLM hint
    hint = str(sc.get("scene_role") or "").strip().lower()
    if hint in _ROLE_ALIASES:
        mapped = _ROLE_ALIASES[hint]
        # Never classify a mid-video scene as hook
        if mapped != "hook" or index == 0:
            return mapped

    # 3. Final scene (when no separate CTA follows) -> impact_ending
    if index == total - 1:
        return "impact_ending"

    # 4. Explicit analytical scene types
    if st in ("compare", "checklist", "stat"):
        return "comparison_explanation"

    # 5. Semantic Arabic cues on image/icon/quote scenes
    if st == "quote":
        # A closing quote right before CTA is payoff/story
        return "story"

    if has_before_after_cue(sc) or has_right_wrong_cue(sc) or has_two_column_cue(sc):
        return "comparison_explanation"
    if has_list_cue(sc):
        return "comparison_explanation"
    if any(c in _scene_text(sc) for c in _STORY_CUES):
        return "story"
    if has_diagram_cue(sc) and index >= 1:
        return "comparison_explanation"

    return "story"


def assign_retention_stage(index: int, total: int, category: str, sc: dict[str, Any]) -> str:
    """Map each scene onto the 6-step retention arc:
    attention -> curiosity -> information -> development -> payoff -> ending.
    """
    if index == 0 or category == "hook":
        return "attention"
    if category == "impact_ending" or sc.get("type") == "cta" or index == total - 1:
        return "ending"
    if index == 1:
        return "curiosity"
    # Second-to-last scene (before CTA) is the memorable payoff
    if total >= 4 and index == total - 2:
        return "payoff"
    ratio = index / max(1, total - 1)
    if ratio < 0.50:
        return "information"
    if ratio < 0.80:
        return "development"
    return "payoff"


def extract_before_after_pair(sc: dict[str, Any]) -> tuple[str, str, str, str]:
    """Extract (before_label, before_text, after_label, after_text) from actual scene text."""
    if sc.get("bad") and sc.get("good"):
        return (
            str(sc.get("bad_label") or "قبل"),
            str(sc["bad"]).strip(),
            str(sc.get("good_label") or "بعد"),
            str(sc["good"]).strip(),
        )
    title = str(sc.get("title") or "").strip()
    narr = str(sc.get("narr") or "").strip()
    source = title if ("قبل" in title and "بعد" in title) else narr
    # Split cleanly around 'وبعد' or 'بعد'
    m = re.split(r"[،,]?\s*(?:وبعده|وبعدها|وبعد|بعدها|بعده|بعد)\s+", source, maxsplit=1)
    if len(m) == 2 and m[0].strip() and m[1].strip():
        raw_left = m[0].strip(" ،,.")
        left = raw_left if len(raw_left.split()) <= 4 else re.sub(r"^قبل\s+", "", raw_left).strip(" ،,.")
        right = m[1].strip(" ،,.")
        if left and right:
            return ("قبل", left[:75], "بعد", right[:75])
    # Safe fallback using actual title and subtitle without inventing text
    return (
        "قبل",
        title[:75] or "الوضع الحالي",
        "بعد",
        str(sc.get("subtitle") or narr)[:75] or title[:75],
    )


def extract_diagram_nodes(sc: dict[str, Any]) -> list[dict[str, str]]:
    """Build 2-3 concise Arabic diagram nodes derived strictly from the scene's own text."""
    title = str(sc.get("title") or "").strip()
    subtitle = str(sc.get("subtitle") or "").strip()
    narr = str(sc.get("narr") or "").strip()
    badge = str(sc.get("badge") or "").strip()

    nodes: list[dict[str, str]] = []
    if badge:
        nodes.append({"step": "01", "label": badge[:28]})
    if title:
        # If title splits on punctuation/connector, use its clauses
        parts = [p.strip(" ،,.") for p in re.split(r"[،,:]|\s+ثم\s+|\s+وبالتالي\s+", title) if p.strip(" ،,.")]
        for p in parts[:2]:
            if not any(n["label"] == p[:48] for n in nodes):
                nodes.append({"step": f"0{len(nodes)+1}", "label": p[:48]})
    if subtitle and len(nodes) < 3:
        nodes.append({"step": f"0{len(nodes)+1}", "label": subtitle[:54]})
    if len(nodes) < 2 and narr:
        clauses = [c.strip(" ،,.") for c in re.split(r"[،,.]", narr) if len(c.strip()) > 6]
        for c in clauses[: 3 - len(nodes)]:
            nodes.append({"step": f"0{len(nodes)+1}", "label": c[:50]})
    return nodes[:3]


def extract_emphasis_words(sc: dict[str, Any], max_words: int = 3) -> list[str]:
    """Extract 1..max_words high-salience emphasis terms from the actual scene text."""
    candidates: list[str] = []

    # 1. Optional validated LLM emphasis hint (must appear in scene text)
    full_norm = normalize_ar(_scene_text(sc))
    raw_emph = sc.get("emphasis")
    if isinstance(raw_emph, list):
        for w in raw_emph:
            ws = str(w or "").strip()
            if ws and normalize_ar(ws) in full_norm and ws not in candidates:
                candidates.append(ws)
    elif isinstance(raw_emph, str) and raw_emph.strip():
        ws = raw_emph.strip()
        if normalize_ar(ws) in full_norm:
            candidates.append(ws)

    # 2. Existing highlight field
    hl = sc.get("highlight")
    if isinstance(hl, str) and hl.strip():
        if hl.strip() not in candidates:
            candidates.append(hl.strip())
    elif isinstance(hl, list):
        for h in hl:
            hs = str(h or "").strip()
            if hs and hs not in candidates:
                candidates.append(hs)

    # 3. Numeric expressions in title/narr
    title = str(sc.get("title") or "")
    for m in _NUMBER_RE.findall(title):
        ms = m.strip()
        if ms and ms not in candidates:
            candidates.append(ms)

    # 4. Strongest non-stopword Arabic tokens in title
    tokens = [t.strip('؟?!.,،؛:«»"\'()') for t in title.split()]
    for tok in sorted(tokens, key=len, reverse=True):
        if len(candidates) >= max_words:
            break
        if len(tok) >= 4 and normalize_ar(tok) not in _AR_STOPWORDS:
            if not any(tok in c or c in tok for c in candidates):
                candidates.append(tok)

    return candidates[:max_words]


def select_layout(
    sc: dict[str, Any],
    category: str,
    prev_layout: str,
    rng: random.Random,
    scene_idx: int,
    total_scenes: int,
) -> str:
    """Choose the best visual layout for a scene based on its meaning, with anti-repetition."""
    pool = list(CATEGORY_LAYOUTS[category])

    # Respect valid explicit LLM layout hint if compatible with category
    hint = str(sc.get("layout") or "").strip().lower()
    if hint in pool and hint != prev_layout:
        return hint

    st = str(sc.get("type") or "image").strip().lower()

    if category == "hook":
        if has_question_cue(sc):
            preferred = ["hook_question_spotlight", "hook_kinetic_slam", "hook_editorial_split"]
        elif sc.get("image_query") or sc.get("image"):
            preferred = ["hook_editorial_split", "hook_kinetic_slam", "hook_question_spotlight"]
        else:
            preferred = ["hook_kinetic_slam", "hook_editorial_split", "hook_question_spotlight"]
        # Seeded choice between top 2 strong fits so repeated videos vary
        top = [p for p in preferred[:2] if p != prev_layout] or preferred
        return top[0] if has_question_cue(sc) and rng.random() < 0.75 else rng.choice(top)

    if category == "comparison_explanation":
        if st == "stat":
            return "exp_stat_dashboard"
        if st == "checklist" or (isinstance(sc.get("items"), list) and len(sc["items"]) >= 2):
            return "exp_numbered_points"
        if has_before_after_cue(sc):
            return "cmp_before_after"
        if st == "compare":
            if has_two_column_cue(sc) and prev_layout != "cmp_two_column":
                return "cmp_two_column"
            if has_right_wrong_cue(sc) and prev_layout != "cmp_right_wrong":
                return "cmp_right_wrong"
            alts = [l for l in ("cmp_two_column", "cmp_right_wrong") if l != prev_layout]
            return rng.choice(alts) if alts else "cmp_two_column"
        if has_diagram_cue(sc) and prev_layout != "exp_visual_diagram":
            return "exp_visual_diagram"
        if has_right_wrong_cue(sc) and prev_layout != "cmp_right_wrong":
            return "cmp_right_wrong"
        if has_two_column_cue(sc) and prev_layout != "cmp_two_column":
            return "cmp_two_column"
        if has_list_cue(sc) and prev_layout != "exp_numbered_points":
            return "exp_numbered_points"
        alts = [l for l in ("exp_keyword_spotlight", "exp_visual_diagram") if l != prev_layout]
        return alts[0] if alts else "exp_keyword_spotlight"

    if category == "story":
        if st == "quote":
            return "story_quote_cinema" if prev_layout != "story_quote_cinema" else "story_typographic_stage"
        has_img = bool(sc.get("image_query") or sc.get("image") or sc.get("image_uri"))
        if has_img:
            candidates = [
                l for l in ("story_parallax_frame", "story_editorial_lower", "story_typographic_stage")
                if l != prev_layout
            ]
        else:
            candidates = [
                l for l in ("story_typographic_stage", "story_editorial_lower", "story_parallax_frame")
                if l != prev_layout
            ]
        return rng.choice(candidates) if candidates else "story_editorial_lower"

    # impact_ending: controlled variation so endings do not look identical across reels
    candidates = [l for l in pool if l != prev_layout] or pool
    return rng.choice(candidates)


def _step_meta(sc: dict[str, Any], idx: int, total: int, step_total: int) -> dict[str, Any]:
    badge = str(sc.get("badge") or "")
    m = re.search(r"[0-9\u0660-\u0669]+", badge)
    step = None
    if m:
        digits = m.group(0).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
        try:
            step = int(digits)
        except ValueError:
            step = None
    if step is None:
        step = max(1, min(4, idx))
    return {"step": max(1, min(4, step)), "total": max(1, min(4, step_total or 3))}


def select_concept(
    sc: dict[str, Any],
    category: str,
    layout: str,
    prev_concept: str,
    rng: random.Random,
    scene_idx: int,
    total_scenes: int,
    step_total: int = 0,
) -> tuple[str, dict[str, Any]]:
    """Map scene meaning onto one of the 11 concept motion-graphics layouts.

    Deterministic Arabic semantic heuristics + optional validated per-scene hint
    (sc['concept']); avoids repeating the previous scene's concept.
    Returns (concept, concept_meta).
    """
    st = str(sc.get("type") or "image").strip().lower()
    text = _scene_text(sc)
    title = str(sc.get("title") or "")

    def alt(*options: str, avoid: str = "") -> str:
        for opt in options:
            if opt in CONCEPTS and opt != prev_concept and opt != avoid:
                return opt
        return options[0]

    # 1) Validated optional writer hint
    hint = str(sc.get("concept") or "").strip().lower()
    if hint in CONCEPTS and hint != prev_concept:
        if hint == "hook_collision" and category != "hook":
            hint = ""
        elif hint == "cta_follow" and category != "impact_ending" and not sc.get("cta_text"):
            hint = ""
        elif hint == "steps_podium" and category == "impact_ending":
            hint = ""
        if hint:
            meta = _step_meta(sc, scene_idx, total_scenes, step_total) if hint == "steps_podium" else {}
            return hint, meta

    # 2) Hook: always open with a high-conflict collision
    if category == "hook":
        if prev_concept != "hook_collision":
            return "hook_collision", {}
        return alt("icon_glyph", "counter_flip", "phone_mockup"), {}

    # 3) Ending / CTA
    if category == "impact_ending":
        if st == "cta" or sc.get("cta_text") or (scene_idx == total_scenes - 1 and layout and layout.startswith("ending_")):
            if prev_concept != "cta_follow":
                return "cta_follow", {}
            return alt("icon_glyph", "glass_cards"), {}
        return alt("icon_glyph", "glass_cards"), {}

    # 4) Step badges ("الخطوة 01" ...): a numbered series keeps the podium and moves
    #    the active step; standalone step scenes alternate away from the podium.
    badge_txt = str(sc.get("badge") or "")
    if _STEP_RE.search(badge_txt) and (prev_concept != "steps_podium" or step_total >= 2):
        return "steps_podium", _step_meta(sc, scene_idx, total_scenes, step_total)

    # 5) Explicit analytical types
    if st == "checklist" or (isinstance(sc.get("items"), list) and len(sc.get("items") or []) >= 2):
        if prev_concept != "checklist":
            return "checklist", {}
        return alt("glass_cards", "steps_podium", "icon_glyph"), {}

    if st == "compare":
        rw = layout == "cmp_right_wrong" or (
            has_right_wrong_cue(sc) and not has_two_column_cue(sc) and not has_before_after_cue(sc)
        )
        if rw and not has_before_after_cue(sc):
            if prev_concept != "stamp_wrong":
                return "stamp_wrong", {}
            return alt("compare_split", "glass_cards"), {}
        if prev_concept != "compare_split":
            return "compare_split", {}
        if rw and prev_concept != "stamp_wrong":
            return "stamp_wrong", {}
        return alt("glass_cards", "icon_glyph"), {}

    if st == "stat":
        numeric = bool(_NUMBER_RE.search(text)) or sc.get("value") is not None or sc.get("ring_pct") is not None
        wants_ring = bool(sc.get("ring_pct") is not None or _PERCENT_RE.search(text))
        if numeric:
            first = "progress_ring" if wants_ring else "counter_flip"
            second = "counter_flip" if wants_ring else "progress_ring"
            if prev_concept != first:
                return first, {}
            return alt(second, "glass_cards"), {}
        return alt("glass_cards", "icon_glyph"), {}

    # 6) Phone / app / screen cues
    if _PHONE_RE.search(text):
        if prev_concept != "phone_mockup":
            return "phone_mockup", {}
        return alt("glass_cards", "icon_glyph", "counter_flip"), {}

    # 7) Right/wrong, before/after, comparison splits
    if category != "story" and (has_right_wrong_cue(sc) or layout == "cmp_right_wrong"):
        if prev_concept != "stamp_wrong":
            return "stamp_wrong", {}
        return alt("compare_split", "glass_cards"), {}
    if category != "story" and (has_before_after_cue(sc) or has_two_column_cue(sc) or layout in ("cmp_before_after", "cmp_two_column")):
        if prev_concept != "compare_split":
            return "compare_split", {}
        return alt("stamp_wrong", "glass_cards"), {}

    # 8) Numeric title in a story/explanation scene
    if _NUMBER_RE.search(title) or sc.get("value") is not None:
        if _PERCENT_RE.search(text):
            if prev_concept != "progress_ring":
                return "progress_ring", {}
        elif prev_concept != "counter_flip":
            return "counter_flip", {}

    # 9) Story / quote: concept glyph first, then list/diagram cues
    if category == "story":
        if st == "quote" or layout in ("story_quote_cinema", "story_typographic_stage"):
            return alt("icon_glyph", "glass_cards", "stamp_wrong"), {}
        hints = [c for c in ("glass_cards", "icon_glyph", "phone_mockup", "counter_flip") if c != prev_concept]
        return (rng.choice(hints[:2]) if hints else "icon_glyph"), {}
    if has_list_cue(sc) and prev_concept != "checklist":
        return "checklist", {}
    if has_diagram_cue(sc) and prev_concept != "glass_cards":
        return "glass_cards", {}

    # 10) Explanation fallback: alternate glass cards and spotlight glyph
    return alt("glass_cards", "icon_glyph", "phone_mockup", "counter_flip"), {}


def _pick_non_repeating(options: tuple[str, ...], prev: str, rng: random.Random) -> str:
    cands = [o for o in options if o != prev] or list(options)
    return rng.choice(cands)


def decide_visual_mode(
    sc: dict[str, Any],
    layout: str,
    used_queries: set[str],
) -> str:
    """Decide whether a scene uses a licensed photo or procedural graphics.
    Prevents excessive image reuse across scenes.
    """
    raw_q = str(sc.get("image_query") or "").strip().lower()
    has_local = isinstance(sc.get("image"), str) and bool(sc["image"].strip())
    if has_local:
        return "photo"
    if layout in PROCEDURAL_PREFERRED_LAYOUTS:
        return "procedural"
    if raw_q and (layout in PHOTO_FRIENDLY_LAYOUTS or layout in ("story_typographic_stage", "exp_keyword_spotlight")):
        if raw_q in used_queries:
            return "procedural"
        used_queries.add(raw_q)
        return "photo"
    return "procedural"


def balance_visuals(scenes: list[Any], used_queries: set[str]) -> None:
    """Avoid reels with a single photo: promote photo-capable scenes that carry their own
    image_query (distinct from already used queries) until at least ~40% of scenes use a photo.
    Never touches comparison/diagram/list/stat layouts, which already carry rich graphics,
    and never the ending. media.py still applies the license filter to every download."""
    dicts = [sc for sc in scenes if isinstance(sc, dict) and isinstance(sc.get("_scene_plan"), dict)]
    total = len(dicts)
    if total < 3:
        return
    target = max(2, (total * 2 + 4) // 5)
    photos = sum(1 for sc in dicts if sc["_scene_plan"].get("visual_mode") == "photo")
    if photos >= target:
        return
    for sc in dicts:
        if photos >= target:
            break
        plan = sc["_scene_plan"]
        if plan.get("visual_mode") == "photo":
            continue
        if plan.get("category") == "impact_ending" or plan.get("layout") in GRAPHIC_LAYOUTS:
            continue
        raw_q = str(sc.get("image_query") or "").strip().lower()
        if not raw_q or raw_q in used_queries:
            continue
        used_queries.add(raw_q)
        plan["visual_mode"] = "photo"
        photos += 1


def sync_emphasis_to_words(
    emphasis_words: list[str],
    words: list[dict[str, Any]],
    scene_start: float,
    scene_dur: float,
) -> tuple[list[dict[str, Any]], list[float]]:
    """Align emphasis keywords with TTS word timestamps and build visual pacing beats (~1.5-2.6s)."""
    beats: list[dict[str, Any]] = []
    seen_t: set[int] = set()

    if words and emphasis_words:
        for ew in emphasis_words:
            ew_tokens = [t for t in normalize_ar(ew).split() if len(t) >= 2]
            if not ew_tokens:
                continue
            target = ew_tokens[0]
            for w in words:
                w_text = str(w.get("text") or w.get("word") or "")
                w_norm = normalize_ar(w_text)
                if not w_norm:
                    continue
                if target == w_norm or (len(target) >= 3 and (target in w_norm or w_norm in target)):
                    t_global = float(w.get("start", scene_start))
                    t_local = max(0.05, min(scene_dur - 0.15, t_global - scene_start))
                    bucket = int(round(t_local * 4))
                    if bucket not in seen_t:
                        seen_t.add(bucket)
                        beats.append({
                            "word": ew,
                            "matched": w_text,
                            "t_local": round(t_local, 3),
                            "t_global": round(t_global, 3),
                        })
                    break

    # Build pacing beats so a visual change occurs every ~1.6-2.5s
    pacing: list[float] = [0.0]
    for b in sorted(beats, key=lambda x: x["t_local"]):
        if b["t_local"] - pacing[-1] >= 1.1:
            pacing.append(b["t_local"])

    cursor = 0.0
    step = 2.0
    while cursor + step < max(0.5, scene_dur - 0.45):
        cursor += step
        if all(abs(cursor - pt) >= 0.9 for pt in pacing):
            pacing.append(round(cursor, 2))
    pacing.sort()
    return beats, pacing


def plan_scenes(cfg: dict[str, Any]) -> dict[str, Any]:
    """Run the Intelligent Cinematic Scene Engine over cfg['scenes'].

    Mutates each scene dict in place with sc['_scene_plan'] and updates
    sc['_layout'] and sc['transition'] while preserving backward compatibility.
    Returns a summary dict stored at cfg['_scene_engine'].
    """
    scenes = cfg.get("scenes") or []
    total = len(scenes)
    seed = _derive_seed(cfg)
    rng = random.Random(seed)

    # Strong transitions only, in a seeded order, cycling so a reel uses >= 4 distinct types.
    tr_order = list(STRONG_TRANSITIONS)
    rng.shuffle(tr_order)
    tr_cursor = 0

    prev_layout = ""
    prev_cam = ""
    prev_entrance = ""
    prev_tr = ""
    prev_concept = ""
    step_total = sum(
        1 for sc in scenes
        if isinstance(sc, dict) and _STEP_RE.search(str(sc.get("badge") or ""))
    )
    used_queries: set[str] = set()
    category_counts: dict[str, int] = {c: 0 for c in SCENE_CATEGORIES}
    plans: list[dict[str, Any]] = []

    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue

        category = classify_scene(sc, idx, total)
        stage = assign_retention_stage(idx, total, category, sc)
        layout = select_layout(sc, category, prev_layout, rng, idx, total)
        cam_motion = _pick_non_repeating(CAMERA_MOTIONS, prev_cam, rng)
        text_entrance = _pick_non_repeating(TEXT_ENTRANCES, prev_entrance, rng)

        if idx == 0:
            transition = "none"
        else:
            transition = tr_order[tr_cursor % len(tr_order)]
            if transition == prev_tr:
                tr_cursor += 1
                transition = tr_order[tr_cursor % len(tr_order)]
            tr_cursor += 1

        emphasis = extract_emphasis_words(sc)
        concept, concept_meta = select_concept(
            sc, category, layout, prev_concept, rng, idx, total, step_total=step_total
        )
        visual_mode = decide_visual_mode(sc, layout, used_queries)

        extra: dict[str, Any] = {}
        if layout == "cmp_before_after":
            bl, bt, al, at = extract_before_after_pair(sc)
            extra["before_label"] = bl
            extra["before_text"] = bt
            extra["after_label"] = al
            extra["after_text"] = at
        elif layout == "exp_visual_diagram":
            extra["diagram_nodes"] = extract_diagram_nodes(sc)
        elif category == "hook":
            extra["is_question"] = has_question_cue(sc)
        elif category == "impact_ending":
            extra["prompt"] = str(sc.get("cta_text") or cfg.get("question") or "تابعنا للمزيد").strip()

        plan: dict[str, Any] = {
            "category": category,
            "retention_stage": stage,
            "layout": layout,
            "camera_motion": cam_motion,
            "text_entrance": text_entrance,
            "transition": transition,
            "emphasis": emphasis,
            "visual_mode": visual_mode,
            "concept": concept,
            "concept_meta": concept_meta,
            "emphasis_beats": [],
            "pacing_beats": [0.0],
            **extra,
        }

        sc["_scene_plan"] = plan
        sc["_layout"] = layout
        if idx > 0:
            sc["transition"] = transition
        if not sc.get("highlight") and emphasis:
            # Only set highlight if it actually appears in title
            sc_title = str(sc.get("title") or "")
            for ew in emphasis:
                if ew in sc_title:
                    sc["highlight"] = ew
                    break

        prev_layout = layout
        prev_concept = concept
        prev_cam = cam_motion
        prev_entrance = text_entrance
        if idx > 0:
            prev_tr = transition

        category_counts[category] = category_counts.get(category, 0) + 1
        plans.append({
            "index": idx,
            "category": category,
            "stage": stage,
            "layout": layout,
            "camera_motion": cam_motion,
            "visual_mode": visual_mode,
            "concept": concept,
        })

    balance_visuals(scenes, used_queries)
    for plan_row, sc in zip(plans, [x for x in scenes if isinstance(x, dict)]):
        plan_row["visual_mode"] = sc["_scene_plan"].get("visual_mode")
        plan_row["transition"] = sc["_scene_plan"].get("transition")

    summary = {
        "version": 1,
        "seed": seed,
        "scene_count": len(plans),
        "category_counts": category_counts,
        "scenes": plans,
    }
    cfg["_scene_engine"] = summary
    return summary


def sync_scene_timings(cfg: dict[str, Any]) -> None:
    """Enrich each scene's _scene_plan with word-synchronized emphasis_beats and pacing_beats
    once TTS synthesis has populated cfg['_tts']['scenes'].
    """
    scenes = cfg.get("scenes") or []
    tts_scenes = ((cfg.get("_tts") or {}).get("scenes")) or []
    cursor = 0.0

    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        plan = sc.get("_scene_plan")
        if not isinstance(plan, dict):
            continue
        td = tts_scenes[idx] if idx < len(tts_scenes) and isinstance(tts_scenes[idx], dict) else None
        dur = float(td.get("dur")) if td and td.get("dur") else float(sc.get("dur") or (1.85 if sc.get("type") == "cta" else 3.4))
        words = td.get("words") if td and isinstance(td.get("words"), list) else []
        beats, pacing = sync_emphasis_to_words(
            plan.get("emphasis") or [],
            words,
            scene_start=cursor,
            scene_dur=dur,
        )
        plan["emphasis_beats"] = beats
        plan["pacing_beats"] = pacing
        cursor += dur
