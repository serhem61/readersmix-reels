"""Legacy visual input compatibility and scene tools for the V2 director."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import scene_engine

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

# Wire vocabulary only. These values never select a renderer or a palette.
VALID_STYLES = {"auto"}
LEGACY_STYLE_IDS = (
    "cinematic_dark", "bold_kinetic", "minimal_editorial", "split_story",
    "notebook_card", "news_tech", "animated_characters",
)
STYLE_ALIASES = {
    "auto", "تلقائي", "cinematic", "dark_cinematic", "سينمائي", "سينمائي داكن",
    "kinetic", "bold", "حركي", "حركي جريء", "minimal", "editorial", "تحريري", "تحريري هادئ",
    "split", "story", "قصصي", "قصصي مقسّم", "قصصي مقسم", "notebook", "card", "بطاقات",
    "دفتر", "بطاقات ودفتر", "news", "tech", "glitch", "تقني", "أخبار وتقنية", "اخبار وتقنية",
    "animated", "cartoon", "puppet", "رسوم متحركة", "رسوم", "كرتون", *LEGACY_STYLE_IDS,
}


def normalize_style(raw: Any) -> str:
    """Accept old Android choices while keeping unknown values visible to validation."""
    value = str(raw if raw is not None else "").strip().lower()
    key = re.sub(r"[\s-]+", "_", value)
    return "auto" if not value or value in STYLE_ALIASES or key in STYLE_ALIASES else key


def suggest_music(goal, tone=""):
    """Resolve an automatic bed independently of visual selection."""
    brief = f"{goal} {tone}".lower()
    if any(word in brief for word in ("myth", "خراف", "غموض")):
        return "tension"
    if any(word in brief for word in ("tips", "motivation", "تحفيز")):
        return "upbeat"
    return "ambient"


def resolve_style_runtime(
    cfg: dict[str, Any], cache_root: Path | str | None = None,
    root_dir: Path | str | None = None, download_fonts: bool = True,
) -> dict[str, Any]:
    """Use bundled brand fonts and the semantic planner for every production request."""
    from creative_brain import PROTECTED_TYPES, offline_animation, factual_topic, explicit_actor

    cfg["style"] = cfg["requested_style"] = cfg["resolved_style"] = "auto"
    cfg.pop("_style_pack", None)
    scenes = cfg.get("scenes") or []
    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        sc["_use_animation"] = False
        if sc.get("type") in PROTECTED_TYPES:
            continue
        if factual_topic(cfg) and not explicit_actor(sc):
            continue
        animation = sc.get("animation")
        characters = animation.get("characters") if isinstance(animation, dict) else None
        if not isinstance(characters, list) or not any(isinstance(ch, dict) for ch in characters):
            animation = offline_animation(sc)
            if not animation:
                continue
            sc["_auto_motion"] = True
            sc["animation"] = animation
        sc["animation"] = normalize_scene_animation(sc, idx)
        sc["_use_animation"] = True

    assign_scene_graphics(cfg)
    assign_scene_mascot(cfg)
    scene_engine.plan_scenes(cfg)
    cfg["_style"] = {
        "id": "auto", "theme": "dark", "bg": BRAND_COLORS["bg_deep"],
        "accent": BRAND_COLORS["green"], "media_grade": "emerald",
        "suggested_music": suggest_music(cfg.get("goal"), cfg.get("inferred_goal")),
        "scene_layouts": [sc.get("_layout") for sc in scenes if isinstance(sc, dict)],
        "transitions": [sc.get("transition") for sc in scenes if isinstance(sc, dict)],
    }
    return cfg["_style"]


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
    """Validate and normalize sc['animation'] for an individual directed scene.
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
