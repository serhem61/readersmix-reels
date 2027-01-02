#!/usr/bin/env python3
"""Readers Mix Reels v4 — Continuous World Director & Storyboard Engine.

Responsibilities:
  1. Validate & normalize an optional LLM-generated `storyboard` produced inside
     the single existing `writer.py` call (zero extra AI calls).
  2. Provide a rich deterministic Arabic semantic fallback director (330+ whole-word
     Arabic/English lexicon entries -> 44 illustrated animated SVG metaphors) for
     mode=config, offline runs, or when the writer omits/malforms `storyboard`.
  3. Split long narration scenes (>4.2s or multi-clause) into 2-3.5s visual beats
     aligned to exact TTS word timestamps so the reel feels like a continuous
     motion-graphics journey, never a static 4-slide carousel.
  4. Enforce strict zero-invented-numbers and anti-repetition guarantees.
"""
from __future__ import annotations

import copy
import math
import unicodedata as _unicodedata
import re
from typing import Any

# ---------------------------------------------------------------------------
# 44 Curated Illustrated SVG Metaphors (exact match to templates/v4_metaphors.js)
# ---------------------------------------------------------------------------
METAPHOR_CATALOG: tuple[str, ...] = (
    "brain",
    "neurons",
    "clock_hourglass",
    "lens_target",
    "vault_lock",
    "knot_untangle",
    "book_open",
    "lightbulb",
    "gears",
    "seed_tree",
    "mountain_flag",
    "road_fork",
    "ladder_stairs",
    "scale_balance",
    "heart_pulse",
    "chain_break",
    "battery_charge",
    "shield",
    "magnet",
    "compass",
    "rocket",
    "maze_solved",
    "bridge",
    "puzzle_join",
    "dialogue_bubbles",
    "crowd_individual",
    "mirror",
    "eye_vision",
    "phone_distraction",
    "money_growth",
    "calendar_streak",
    "sleep_moon",
    "water_ripples",
    "fire_spark",
    "wall_break",
    "door_open",
    "crown",
    "trophy",
    "map_pin",
    "storm_to_sun",
    "weights_strength",
    "stat_callout",
    "quote_type",
    "memory_decay",
    "active_recall",
    "spaced_review",
    "cta_arcs",
)
VALID_METAPHORS = frozenset(METAPHOR_CATALOG)

VALID_CAMERA_MOVES: tuple[str, ...] = (
    "push_in",
    "pull_back",
    "drift_left",
    "drift_right",
    "zoom_into_center",
    "orbit_subtle",
    "rise_up",
    "settle",
)
VALID_CAMERA_SET = frozenset(VALID_CAMERA_MOVES)

VALID_CONTINUITY_TRANSITIONS: tuple[str, ...] = (
    "slam_in",
    "morph",
    "zoom_into",
    "match_cut",
    "draw_on",
    "pull_back",
    "dissolve_glow",
)
VALID_TRANSITION_SET = frozenset(VALID_CONTINUITY_TRANSITIONS)

VALID_SFX_EVENTS = frozenset({
    "whoosh", "riser", "click", "sparkle", "thud", "hit", "tick", "morph", "pop", "sonic_logo", "cta",
})

# Default SFX palette per metaphor for rich procedural sound design
METAPHOR_DEFAULT_SFX: dict[str, list[str]] = {
    "brain": ["whoosh", "sparkle"],
    "neurons": ["riser", "sparkle", "pop"],
    "clock_hourglass": ["tick", "tick", "click"],
    "lens_target": ["whoosh", "click"],
    "vault_lock": ["thud", "click"],
    "knot_untangle": ["morph", "sparkle"],
    "book_open": ["whoosh", "sparkle"],
    "lightbulb": ["click", "sparkle"],
    "gears": ["tick", "click"],
    "seed_tree": ["morph", "sparkle"],
    "mountain_flag": ["riser", "thud"],
    "road_fork": ["whoosh", "click"],
    "ladder_stairs": ["pop", "tick"],
    "scale_balance": ["morph", "click"],
    "heart_pulse": ["thud", "pop"],
    "chain_break": ["riser", "hit"],
    "battery_charge": ["tick", "sparkle"],
    "shield": ["thud", "click"],
    "magnet": ["morph", "sparkle"],
    "compass": ["whoosh", "click"],
    "rocket": ["riser", "whoosh"],
    "maze_solved": ["morph", "sparkle"],
    "bridge": ["morph", "click"],
    "puzzle_join": ["whoosh", "click"],
    "dialogue_bubbles": ["pop", "pop"],
    "crowd_individual": ["riser", "sparkle"],
    "mirror": ["morph", "sparkle"],
    "eye_vision": ["whoosh", "click"],
    "phone_distraction": ["pop", "tick", "click"],
    "money_growth": ["tick", "sparkle"],
    "calendar_streak": ["tick", "pop", "click"],
    "sleep_moon": ["morph", "sparkle"],
    "water_ripples": ["pop", "morph"],
    "fire_spark": ["riser", "hit"],
    "wall_break": ["riser", "hit"],
    "door_open": ["whoosh", "sparkle"],
    "crown": ["riser", "sparkle"],
    "trophy": ["thud", "sparkle"],
    "map_pin": ["whoosh", "pop"],
    "storm_to_sun": ["thud", "sparkle"],
    "weights_strength": ["thud", "hit"],
    "stat_callout": ["hit", "tick"],
    "quote_type": ["morph", "sparkle"],
    "cta_arcs": ["morph", "sonic_logo", "click"],
}

# Continuity transition pairs: (prev_metaphor, next_metaphor) -> transition
CONTINUITY_PAIRS: dict[tuple[str, str], str] = {
    ("brain", "neurons"): "zoom_into",
    ("book_open", "brain"): "morph",
    ("book_open", "neurons"): "zoom_into",
    ("clock_hourglass", "brain"): "morph",
    ("eye_vision", "lens_target"): "match_cut",
    ("lens_target", "vault_lock"): "match_cut",
    ("vault_lock", "knot_untangle"): "morph",
    ("maze_solved", "knot_untangle"): "morph",
    ("seed_tree", "mountain_flag"): "pull_back",
    ("chain_break", "door_open"): "zoom_into",
    ("wall_break", "door_open"): "zoom_into",
    ("phone_distraction", "lens_target"): "match_cut",
    ("storm_to_sun", "compass"): "dissolve_glow",
    ("money_growth", "trophy"): "morph",
    ("calendar_streak", "ladder_stairs"): "morph",
}

# ---------------------------------------------------------------------------
# Arabic Normalization & Whole-Word Semantic Lexicon (330+ entries)
# ---------------------------------------------------------------------------
_AR_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_NON_WORD_RE = re.compile(r"[^\w\u0600-\u06FF]+", re.UNICODE)

# Ordered longest-first Arabic proclitics and common pronominal suffixes
_AR_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "و", "ف", "ب", "ل", "ك")
_AR_SUFFIXES = ("كما", "هما", "كم", "هم", "هن", "ها", "نا", "ون", "ين", "ات", "ان", "ك", "ه", "ي")


def normalize_ar(text: str) -> str:
    """Normalize Arabic text for deterministic whole-word matching."""
    if not text:
        return ""
    s = str(text).translate(_AR_DIGITS)
    s = _AR_DIACRITICS_RE.sub("", s)
    s = (
        s.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ٱ", "ا")
        .replace("ة", "ه")
        .replace("ى", "ي")
        .replace("ؤ", "و")
        .replace("ئ", "ي")
    )
    return s.lower().strip()


def tokenize_normalized(text: str) -> list[str]:
    """Return normalized whole-word tokens plus light-stemmed Arabic forms."""
    norm = normalize_ar(text)
    raw_tokens = [t for t in _NON_WORD_RE.split(norm) if t]
    expanded: list[str] = []
    for tok in raw_tokens:
        expanded.append(tok)
        # Only strip Arabic affixes on Arabic words of length >= 4
        if any("\u0600" <= ch <= "\u06FF" for ch in tok) and len(tok) >= 4:
            stems = {tok}
            for pre in _AR_PREFIXES:
                if tok.startswith(pre) and len(tok) - len(pre) >= 3:
                    stems.add(tok[len(pre):])
            for base in list(stems):
                for suf in _AR_SUFFIXES:
                    if base.endswith(suf) and len(base) - len(suf) >= 3:
                        stems.add(base[:-len(suf)])
            for st in stems:
                if st != tok:
                    expanded.append(st)
    return expanded


# Curated 340+ whole-word Arabic/English semantic entries mapped to metaphors.
# Every key is normalized via normalize_ar() at import time.
_RAW_METAPHOR_KEYWORDS: dict[str, list[str]] = {
    "brain": [
        "عقل", "عقلك", "دماغ", "دماغك", "مخ", "ذهن", "ذهني", "ذهنيه", "تفكير", "يفكر",
        "ادراك", "وعي", "نفسي", "نفسيه", "سيكولوجيا", "نفس", "ذكاء", "عبقري", "معرفه",
        "brain", "mind", "mental", "psychology", "cognitive",
    ],
    "neurons": [
        "خلايا", "خليه", "عصبيه", "عصبي", "وصلات", "وصله", "شبكه", "شبكات", "اعصاب",
        "ترابط", "مسارات", "مسار", "تنشط", "ينشط", "تنشيط", "نبضات", "اشارات", "دوائر",
        "neurons", "neural", "synapse", "synapses", "wiring",
    ],
    "clock_hourglass": [
        "ساعه", "دقيقه", "دقائق", "ثانيه", "ثواني", "جدول", "مهله", "وقت", "وقتك", "زمن", "عمر", "مبكر",
        "تأخير", "تسويف", "مماطله", "انتظار", "سرعه", "سريع", "لحظه", "جدول", "مهله",
        "clock", "time", "minute", "minutes", "hour", "hourglass", "deadline",
    ],
    "lens_target": [
        "تركيز", "تركيزك", "يركز", "هدف", "اهداف", "دقه", "دقيق", "وضوح", "واضح", "بؤره",
        "انتباه", "تشتت", "انضباط", "تصويب", "اصابه", "محدد", "اولويه", "اولويات",
        "focus", "target", "precision", "clarity", "aim", "attention",
    ],
    "vault_lock": [
        "ذاكره", "ذاكرتك", "حفظ", "تذكر", "حديديه", "سر", "اسرار", "خزنه", "قفل", "امان",
        "خصوصيه", "كتمان", "مغلق", "حمايه", "تخزين", "راسخ", "ثابت", "لاينسي", "نسيان",
        "memory", "vault", "lock", "secret", "secure", "retention",
    ],
    "knot_untangle": [
        "مشكلات", "مشكله", "حل", "حلول", "عقده", "معقد", "معقده", "تشابك", "صعب", "اصعب",
        "ازمه", "تحليل", "تفكيك", "بسيط", "تبسيط", "فهم", "استيعاب", "توضيح", "ارتباك",
        "problem", "problems", "solve", "solving", "knot", "complex", "untangle",
    ],
    "book_open": [
        "قراءه", "قرات", "تقرأ", "يقرا", "كتاب", "كتب", "صفحه", "صفحات", "مكتبه", "مؤلف",
        "قارئ", "قراء", "روايه", "علم", "تعلم", "دراسه", "معلومه", "معلومات", "ثقافه",
        "book", "books", "read", "reading", "pages", "study", "learn",
    ],
    "lightbulb": [
        "فكره", "افكار", "ابداع", "ابتكار", "الهام", "ذكيه", "اكتشاف", "اختراع", "بصيره",
        "نور", "اضاءه", "فجاه", "عبقريه", "مبدع", "جديد", "جديده", "تخيل", "خيال",
        "idea", "ideas", "creative", "insight", "lightbulb", "innovation",
    ],
    "gears": [
        "نظام", "انظمه", "اليه", "تنظيم", "عمليه", "اداء", "كفاءه", "تطوير", "محرك", "تشغيل",
        "انتاجيه", "انتاج", "عمل", "روتين", "تلقائي", "تكامل", "مهاره", "مهارات", "تقنيه",
        "system", "gears", "process", "workflow", "productivity", "engine",
    ],
    "seed_tree": [
        "بذره", "شجره", "جذور", "ثمره", "ثمار", "نمو", "ينمو", "تطور", "ثمره", "ثمار", "جذور", "تراكم", "استمرار",
        "صبر", "بدايه", "تاسيس", "حياه", "ازدهار", "تربيه", "تغذيه", "استدامه", "نضج",
        "growth", "seed", "tree", "roots", "compound", "bloom",
    ],
    "mountain_flag": [
        "قمه", "جبل", "تحدي", "تحديات", "طموح", "انجاز", "صعود", "رحله", "نجاح", "وصول",
        "اصرار", "عزيمه", "كفاح", "مثابره", "مغامره", "ارتقاء", "تجاوز", "عقبه",
        "mountain", "summit", "peak", "challenge", "ambition", "climb",
    ],
    "road_fork": [
        "قرار", "قرارات", "اختيار", "خيار", "طريق", "مسار", "مفترق", "اتجاه", "تحول",
        "تغيير", "مصير", "مستقبل", "بديل", "مقارنه", "فرق", "مختلف", "خطوه",
        "choice", "decision", "fork", "road", "path", "crossroads",
    ],
    "ladder_stairs": [
        "خطوات", "درجه", "درجات", "سلم", "مرحله", "مراحل", "مستوي", "مستويات", "تدرج",
        "ترقيه", "تقدم", "صاعد", "تصاعد", "اولي", "ثانيه", "ثالثه", "بناء", "ارتفع",
        "steps", "stairs", "ladder", "level", "levels", "progress",
    ],
    "scale_balance": [
        "توازن", "ميزان", "عدل", "عداله", "موازنه", "قيمه", "مقابل", "حكم", "تقييم",
        "منطق", "حكمه", "اعتدال", "استقرار", "مساواه", "انصاف", "معادله", "وزن",
        "balance", "scale", "fair", "logic", "equilibrium", "weigh",
    ],
    "heart_pulse": [
        "قلب", "حب", "شغف", "مشاعر", "عاطفه", "عاطفي", "نبض", "صحه", "سعاده", "راحه",
        "طمأنينه", "امتنان", "علاقه", "علاقات", "انسان", "تعاطف", "دفء", "حماس",
        "heart", "love", "passion", "health", "emotion", "pulse", "feeling",
    ],
    "chain_break": [
        "تحرر", "حريه", "قيد", "قيود", "كسر", "عادات", "ادمان", "تخلص", "انطلاق", "استقلال",
        "تحطيم", "سلاسل", "مقيد", "تجاوز", "خروج", "فك", "تمرد", "شجاعه",
        "freedom", "break", "chain", "chains", "habit", "addiction", "escape",
    ],
    "battery_charge": [
        "طاقه", "شحن", "استنزاف", "ارهاق", "تعب", "نشاط", "حيويه", "قوه", "بطاريه",
        "استعاده", "انتعاش", "خمول", "كسل", "دافع", "دافعيه", "حافز", "وقود", "همه",
        "energy", "battery", "charge", "burnout", "fatigue", "recharge", "vitality",
    ],
    "shield": [
        "حمايه", "درع", "دفاع", "حدود", "احترام", "ثقه", "مناعه", "تجاهل", "وقايه",
        "صمود", "قوي", "حصن", "امان", "هيبه", "وقار", "ردع", "ضد", "سلبيه",
        "shield", "protect", "defense", "boundaries", "resilience", "guard",
    ],
    "magnet": [
        "جذب", "جاذبيه", "كاريزما", "تاثير", "مغناطيس", "فرص", "يلفت", "اهتمام", "حضور",
        "اقناع", "سحر", "انجذاب", "تواصل", "شخصيه", "مؤثر", "استقطاب",
        "magnet", "attract", "charisma", "influence", "persuasion",
    ],
    "compass": [
        "بوصله", "وجهه", "رؤيه", "دليل", "توجيه", "معني", "غايه", "رساله", "هويه",
        "مبادئ", "قيم", "استراتيجيه", "خطه", "تخطيط", "خارطه", "ضائع", "تائه",
        "compass", "direction", "vision", "purpose", "strategy", "guide",
    ],
    "rocket": [
        "انطلاق", "صاروخ", "قفزه", "تضاعف", "مضاعفه", "تسارع", "نمو", "اطلاق", "مشروع",
        "رياده", "استثمار", "سريع", "انطلاقه", "ارتفاع", "طيران", "تقدم", "فائقه",
        "rocket", "launch", "scale", "accelerate", "boost", "multiply",
    ],
    "maze_solved": [
        "متاهه", "تشتت", "حيره", "مخرج", "استكشاف", "لغز", "خوارزميه", "بحث", "ايجاد",
        "فوضي", "تيه", "ارشاد", "اختصار", "طريقه", "اسلوب", "منهج",
        "maze", "labyrinth", "lost", "shortcut", "puzzle", "clarity",
    ],
    "bridge": [
        "جسر", "ربط", "تواصل", "عبور", "انتقال", "ثقه", "تعاون", "شراكه", "تفاهم",
        "فجوه", "وصل", "تقارب", "علاقه", "انسجام", "ترابط",
        "bridge", "connect", "gap", "trust", "partnership", "link",
    ],
    "puzzle_join": [
        "قطعه", "قطع", "تكامل", "توافق", "تركيب", "اكتمال", "مفقوده", "اجزاء", "دمج",
        "فريق", "تنظيم", "تناسق", "حلقه", "مكمل",
        "puzzle", "fit", "integrate", "combine", "team", "piece",
    ],
    "dialogue_bubbles": [
        "حديث", "كلام", "حوار", "نقاش", "رد", "تحدث", "استماع", "انصات", "سؤال", "جواب",
        "رساله", "تفاوض", "اقناع", "اسلوب", "لسان", "نطق", "كلمه", "كلمات", "محادثه",
        "talk", "speak", "speech", "dialogue", "conversation", "reply", "listen",
    ],
    "crowd_individual": [
        "الناس", "اغلبيه", "قطيع", "مختلف", "تميز", "فريد", "وحيد", "شخص", "قائد", "قياده",
        "استثنائي", "نادر", "جمهور", "مجتمع", "اخرين", "قله", "ناجحين", "ناجحون",
        "crowd", "standout", "unique", "leader", "minority", "everyone",
    ],
    "mirror": [
        "مراه", "نفسك", "ذاتك", "ذات", "تامل", "مراجعه", "صدق", "حقيقه", "انعكاس",
        "عيوب", "تقدير", "ثقه", "شخصيتك", "داخلك", "داخلي", "صوره",
        "mirror", "self", "reflection", "identity", "introspection",
    ],
    "eye_vision": [
        "عين", "نظر", "نظره", "رؤيه", "ملاحظه", "فراسه", "لغة الجسد", "جسد", "انتباه",
        "تري", "تشاهد", "مراقبه", "كشف", "خفي", "اشارات", "ملامح", "قراءه",
        "eye", "vision", "observe", "body", "signal", "see", "spot",
    ],
    "phone_distraction": [
        "هاتف", "جوال", "موبايل", "شاشه", "اشعارات", "اشعار", "تطبيق", "تطبيقات", "سوشيال",
        "تصفح", "ادمان", "تشتيت", "مقاطعه", "انترنت", "هاتفك", "رسائل",
        "phone", "mobile", "screen", "notifications", "distraction", "scroll",
    ],
    "money_growth": [
        "مال", "اموال", "فلوس", "ثروه", "دخل", "راتب", "استثمار", "ادخار", "ارباح", "ربح",
        "توفير", "ميزانيه", "مالي", "ماليه", "تجاره", "اعمال", "غني", "ثري", "حريه ماليه",
        "اقتصاد", "اصول", "عائد", "فائده", "دولار", "ريال", "مشروع", "مبيعات",
        "money", "wealth", "income", "invest", "saving", "profit", "finance", "business",
    ],
    "calendar_streak": [
        "يومي", "يوميا", "كل يوم", "اسبوع", "شهر", "سنه", "استمراريه", "التزام", "عاده",
        "تقويم", "مواظبه", "انضباط", "سلسله", "تحدي", "تكرار", "بانتظام", "مستمر",
        "daily", "streak", "calendar", "consistent", "consistency", "routine",
    ],
    "sleep_moon": [
        "نوم", "ليل", "سهر", "راحه", "هدوء", "قمر", "استرخاء", "سكينه", "صباح", "استيقاظ",
        "احلام", "حلم", "عميق", "تنفس", "تامل",
        "sleep", "night", "rest", "calm", "moon", "peace",
    ],
    "water_ripples": [
        "صمت", "سكوت", "هدوء", "عمق", "تأثير", "موجات", "ماء", "صفاء", "اتزان", "رزانه",
        "ثقل", "وقار", "رد", "لا ترد", "صامت", "تريث", "رويه", "انسياب",
        "silence", "silent", "quiet", "calm", "ripple", "ripples", "stillness",
    ],
    "fire_spark": [
        "حماس", "شراره", "نار", "اشتعال", "غضب", "انفعال", "شغف", "اندفاع", "حراره",
        "احتراق", "طوح", "قوه", "توهج", "شعله",
        "fire", "spark", "flame", "anger", "ignite", "burn",
    ],
    "wall_break": [
        "حاجز", "جدار", "عقبه", "خوف", "مخاوف", "شك", "فشل", "تردد", "عائق", "صعوبه",
        "اختراق", "تحدي", "تجاوز", "تحطيم", "مقاومه", "كسر",
        "wall", "barrier", "obstacle", "fear", "breakthrough", "block",
    ],
    "door_open": [
        "باب", "ابواب", "فرصه", "فرص", "بدايه", "جديد", "مستقبل", "انفتاح", "مدخل",
        "امكانيه", "افق", "افاق", "تغيير", "دخول", "خطوه",
        "door", "opportunity", "open", "portal", "new", "begin",
    ],
    "crown": [
        "ملك", "تاج", "سيطره", "هيمنه", "سياده", "قوه", "نخبه", "قيمه", "شرف", "مكانه",
        "هيبه", "احترام", "سيد", "قياده", "عظمه", "تفوق",
        "crown", "king", "mastery", "power", "authority", "elite",
    ],
    "trophy": [
        "فوز", "انتصار", "بطل", "جائزه", "كاس", "انجاز", "نجاح", "تفوق", "نتيجه", "نتائج",
        "مكافاه", "ثمره", "قمه", "افضل", "امتياز",
        "trophy", "win", "winner", "success", "achievement", "award",
    ],
    "map_pin": [
        "موقع", "مكان", "خريطه", "نقطه", "وصول", "رحله", "محطه", "وجهه", "مسافه",
        "تحديد", "طريق", "مسار", "مقصد",
        "map", "pin", "location", "destination", "journey", "route",
    ],
    "storm_to_sun": [
        "ازمه", "عاصفه", "ضغط", "قلق", "توتر", "حزن", "امل", "تفاؤل", "فجر", "شمس",
        "تجاوز", "فرج", "اشراق", "بعد", "ظلام", "نور", "صعاب",
        "storm", "sun", "hope", "anxiety", "stress", "overcome",
    ],
    "weights_strength": [
        "قوه", "عضلات", "تمرين", "تدريب", "صلابه", "تحمل", "مجهود", "تعب", "بناء", "رياضه",
        "اقوي", "اصعب", "شديده", "متانه", "جهد", "ثقل", "ممارسه",
        "strength", "strong", "muscle", "train", "training", "discipline", "weights",
    ],
    "quote_type": [
        "مقوله", "حكمه", "اقتباس", "قاعده", "درس", "عبره", "سر", "خلاصه", "فلسفه",
        "تذكر", "دائما", "ابدا", "حقيقه",
        "quote", "rule", "lesson", "wisdom", "truth",
    ],
}

# Build normalized lookup: normalized_keyword -> list[(metaphor, weight)]
ARABIC_METAPHOR_LEXICON: dict[str, list[tuple[str, float]]] = {}
for _meta, _words in _RAW_METAPHOR_KEYWORDS.items():
    for _idx, _w in enumerate(_words):
        _nw = normalize_ar(_w)
        if not _nw:
            continue
        _weight = 2.2 if _idx < 3 else (1.5 if _idx < 7 else 1.1)
        ARABIC_METAPHOR_LEXICON.setdefault(_nw, []).append((_meta, _weight))

# ---------------------------------------------------------------------------
# Strict Zero-Invented-Numbers Extraction & Validation
# ---------------------------------------------------------------------------
_NUMBER_TOKEN_RE = re.compile(r"(?<!\w)(\d+(?:[.,]\d+)?)(%?|\+?)(?!\w)")

# Unambiguous Arabic time expressions that correspond to exact clock minutes
_ARABIC_CLOCK_PHRASES: list[tuple[str, int, str]] = [
    ("نصف ساعه", 30, "دقيقة"),
    ("نص ساعه", 30, "دقيقة"),
    ("ربع ساعه", 15, "دقيقة"),
    ("ثلث ساعه", 20, "دقيقة"),
    ("ساعه كامله", 60, "دقيقة"),
]


def extract_script_numbers(text: str) -> list[dict[str, str]]:
    """Return ONLY numbers explicitly present in the script text (never invented)."""
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    for context in _numeric_contexts(text):
        key = context["raw"] + context["suffix"]
        if key not in seen:
            seen.add(key)
            found.append({"raw": context["raw"], "suffix": context["suffix"]})
    return found


def extract_clock_minutes(text: str) -> int | None:
    """Return exact clock minutes ONLY if stated explicitly in the text."""
    norm = _canonical_text(text)
    for phrase, mins, _ in _ARABIC_CLOCK_PHRASES:
        if _is_narration_span(phrase, norm):
            return mins
    for context in _numeric_contexts(text):
        if context["raw"].isdigit() and normalize_ar(context["unit"]) in {
            normalize_ar(x) for x in ("دقيقة", "دقائق", "دقايق", "min", "minutes", "minute")
        } and not context["suffix"]:
            val = int(context["raw"])
            if 1 <= val <= 60:
                return val
    return None


def _number_exists_in_text(candidate: Any, text: str) -> bool:
    """Verify that a numeric param genuinely appears in the scene/beat text."""
    if candidate is None:
        return False
    s = normalize_ar(str(candidate)).strip()
    if not s:
        return False
    m = re.search(r"\d+(?:[.,]\d+)?", s)
    if not m:
        return False
    digits = m.group(0)
    script_nums = extract_script_numbers(text)
    if any(n["raw"] == digits for n in script_nums):
        return True
    # Allow exact clock-minute conversion ONLY for unambiguous clock phrases like 'نصف ساعة' -> 30
    clk = extract_clock_minutes(text)
    if clk is not None and str(clk) == digits:
        return True
    return False


# ---------------------------------------------------------------------------
# Clause / Sub-beat Splitter (2-3.5s per visual beat)
# ---------------------------------------------------------------------------
_CLAUSE_SPLIT_RE = re.compile(r"\s*[،؛.!؟]\s*")
_CONJ_SPLIT_RE = re.compile(r"\s+(?=(?:و(?:تضاعف|تبني|تقوي|ترفع|تفتح|تكسر|تحول|تجعل|تمنح|تصنع|تزيد|تصل|تغير|تراقب|تملك|تكسب|الوقار|الهيبه)|ثم|لكن|بينما)\b)")


def split_scene_into_clauses(narr: str, dur: float, scene_type: str = "") -> list[str]:
    """Split a long narration scene into 2-3.5s visual sub-beats on natural Arabic clauses."""
    text = (narr or "").strip()
    if not text or scene_type == "cta" or dur < 3.4:
        return [text] if text else [""]

    parts = [p.strip() for p in _CLAUSE_SPLIT_RE.split(text) if p.strip()]
    # Further split any long clause (>7 words) on strong Arabic coordinating verbs
    refined: list[str] = []
    for p in parts:
        if len(p.split()) >= 5:
            sub = [x.strip() for x in _CONJ_SPLIT_RE.split(p) if x.strip()]
            refined.extend(sub)
        else:
            refined.append(p)

    # Merge tiny fragments (<2 words) with neighbors
    merged: list[str] = []
    for p in refined:
        if merged and len(p.split()) < 2:
            merged[-1] = (merged[-1] + " " + p).strip()
        else:
            merged.append(p)
    if len(merged) >= 2 and len(merged[0].split()) < 2:
        merged[1] = (merged[0] + " " + merged[1]).strip()
        merged.pop(0)

    # Target at most 3 sub-beats per scene, each >= ~1.5s
    max_beats = max(1, min(3, int(round(dur / 2.1))))
    while len(merged) > max_beats and len(merged) > 1:
        # Merge the two shortest adjacent clauses
        best_i = min(range(len(merged) - 1), key=lambda i: len(merged[i]) + len(merged[i + 1]))
        merged[best_i] = (merged[best_i] + "، " + merged[best_i + 1]).strip()
        merged.pop(best_i + 1)

    return merged if merged else [text]


def _align_clauses_to_time(
    clauses: list[str],
    scene_start: float,
    scene_end: float,
    scene_words: list[dict[str, Any]] | None = None,
) -> list[tuple[float, float]]:
    """Map each clause to [start, end] using exact TTS word timestamps when available."""
    n = len(clauses)
    if n == 0:
        return []
    if n == 1:
        return [(round(scene_start, 3), round(scene_end, 3))]

    total_dur = max(0.0, scene_end - scene_start)
    # Reserve a positive share for every beat, even in very short scenes.
    min_dur = min(0.5, total_dur / n)
    word_counts = [max(1, len(c.split())) for c in clauses]
    total_words = sum(word_counts)
    weights = [max(4, len(c)) for c in clauses]
    w_sum = sum(weights)
    boundaries = [scene_start]
    # Prefer a complete, ordered lexical alignment over estimated word counts.
    # Flatten tokens while retaining the source TTS word index (some providers
    # return several words per timestamp). Require full agreement rather than
    # guessing when a provider paraphrases, expands numbers, or omits words.
    spoken_tokens: list[str] = []
    spoken_indices: list[int] = []
    for index, word in enumerate(scene_words or []):
        tokens = _phrase_key(word.get("text") or word.get("word") or "").split() if isinstance(word, dict) else []
        spoken_tokens.extend(tokens)
        spoken_indices.extend([index] * len(tokens))
    clause_tokens = [_phrase_key(clause).split() for clause in clauses]
    exact_alignment = (
        all(clause_tokens)
        and bool(spoken_tokens)
        and spoken_tokens == [token for tokens in clause_tokens for token in tokens]
    )
    cumulative_tokens = 0
    cumulative_words = 0
    cumulative_weight = 0
    for i in range(n - 1):
        cumulative_words += word_counts[i]
        cumulative_tokens += len(clause_tokens[i])
        cumulative_weight += weights[i]
        target = scene_start + total_dur * cumulative_weight / w_sum
        if scene_words and (exact_alignment or len(scene_words) >= n):
            # Cut at the actual next spoken clause when its tokens agree.
            if exact_alignment:
                idx = spoken_indices[cumulative_tokens]
            else:
                idx = min(len(scene_words) - 1, max(1, round(len(scene_words) * cumulative_words / total_words)))
            try:
                timestamp = float(scene_words[idx]["start"])
                if math.isfinite(timestamp) and scene_start <= timestamp <= scene_end:
                    target = timestamp
            except (KeyError, TypeError, ValueError, OverflowError):
                pass
        earliest = boundaries[-1] + min_dur
        latest = scene_end - min_dur * (n - i - 1)
        boundaries.append(min(latest, max(earliest, target)))
    boundaries.append(scene_end)
    # Round each shared boundary once to preserve contiguous coverage.
    rounded = [round(t, 3) for t in boundaries]
    return list(zip(rounded, rounded[1:]))


# ---------------------------------------------------------------------------
# Deterministic Semantic Metaphor Selector
# ---------------------------------------------------------------------------
def score_metaphors_for_text(text: str, scene_type: str = "") -> list[tuple[str, float]]:
    """Score all metaphors against an Arabic/English beat text using whole-word matching."""
    norm_full = normalize_ar(text)
    scores: dict[str, float] = {}

    # Count each spoken word once per metaphor, even if several Arabic
    # morphological variants match the same concept. Repetition is capped.
    occurrences: dict[tuple[str, str], int] = {}
    raw_tokens = [t for t in _NON_WORD_RE.split(norm_full) if t]
    for tok in raw_tokens:
        per_word: dict[str, float] = {}
        for variant in set(tokenize_normalized(tok)):
            for meta, weight in ARABIC_METAPHOR_LEXICON.get(variant, ()):
                effective = weight if variant == tok else weight * 0.8
                per_word[meta] = max(per_word.get(meta, 0.0), effective)
        for meta, weight in per_word.items():
            key = (tok, meta)
            count = occurrences.get(key, 0)
            if count < 2:
                scores[meta] = scores.get(meta, 0.0) + weight * (1.0 if count == 0 else 0.4)
            occurrences[key] = count + 1

    # Match complete multiword phrases, not accidental substrings.
    phrase_text = " " + " ".join(raw_tokens) + " "
    for phrase, entries in ARABIC_METAPHOR_LEXICON.items():
        if " " in phrase and (" " + phrase + " ") in phrase_text:
            for meta, weight in entries:
                scores[meta] = scores.get(meta, 0.0) + weight * 1.8

    # Exact numeric scene bonus ONLY when real digits exist in text
    nums = extract_script_numbers(text)
    if scene_type == "stat" and nums:
        scores["stat_callout"] = scores.get("stat_callout", 0.0) + 2.4
    elif scene_type == "quote":
        scores["quote_type"] = scores.get("quote_type", 0.0) + 1.5
    elif scene_type == "compare":
        scores["scale_balance"] = scores.get("scale_balance", 0.0) + 1.4
        scores["road_fork"] = scores.get("road_fork", 0.0) + 1.2

    # Never allow stat_callout without a verified script number
    if not nums and "stat_callout" in scores:
        del scores["stat_callout"]

    # Sort deterministically by (-score, catalog_index)
    cat_idx = {m: i for i, m in enumerate(METAPHOR_CATALOG)}
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], cat_idx.get(kv[0], 999)))
    return ranked


_FALLBACK_POOL: tuple[str, ...] = (
    "brain", "lightbulb", "compass", "lens_target", "ladder_stairs",
    "seed_tree", "mountain_flag", "road_fork", "bridge", "door_open",
    "gears", "book_open", "eye_vision", "water_ripples", "shield",
    "rocket", "maze_solved", "scale_balance",
)


def narrative_scene(text: str) -> str | None:
    """Specific educational processes outrank generic object metaphors."""
    words = set(tokenize_normalized(text))
    norm = normalize_ar(text)
    if any(p in norm for p in ("مراجعه متباعد", "فترات متباعد", "توزع اوقات المراجعه", "spaced repetition", "spaced review")):
        return "spaced_review"
    if any(p in norm for p in ("استرجاع نشط", "الاسترجاع النشط", "تختبر نفسك", "اختبر نفسك", "active recall", "retrieval practice")):
        return "active_recall"
    if words.intersection({"نسيان", "نسي", "تنسى", "تنسي", "ينسي", "نسيت", "forgetting", "forget"}) or any(p in norm for p in ("فقدان المعلومات", "تفقد المعلومات", "يتبخر كل شيء")):
        return "memory_decay"
    return None


def pick_metaphor_deterministic(
    text: str,
    scene_type: str,
    used_metaphors: set[str],
    prev_metaphor: str | None = None,
    beat_index: int = 0,
) -> str:
    """Pick the best topic-fitting metaphor while avoiding repetition."""
    if scene_type == "cta":
        return "cta_arcs"

    process = narrative_scene(text)
    if process:
        return process
    ranked = score_metaphors_for_text(text, scene_type=scene_type)
    # Meaning outranks novelty. A related repeat is preferable to an unrelated icon.
    ranked = [(m, s) for m, s in ranked if m != "cta_arcs"]
    if ranked:
        best = ranked[0][1]
        close = [(m, s) for m, s in ranked if s >= best * 0.65]
        for meta, _ in close:
            if meta not in used_metaphors:
                return meta
        for meta, _ in close:
            if meta != prev_metaphor:
                return meta
        return ranked[0][0]
    # An editorial text stage is a neutral fallback, not a fabricated visual claim.
    return "quote_type"


def direct_metaphor(text: str, scene_type: str, proposed: str,
                    used: set[str], previous: str | None, index: int) -> str:
    """Keep plausible model choices; override strong contradictory lexical evidence."""
    if scene_type == "cta":
        return "cta_arcs"
    process = narrative_scene(text)
    if process:
        return process
    ranked = dict(score_metaphors_for_text(text, scene_type))
    if proposed == "cta_arcs" or (proposed == "stat_callout" and not extract_script_numbers(text)):
        return pick_metaphor_deterministic(text, scene_type, used, previous, index)
    best = max(ranked.values(), default=0)
    # Lexical evidence is not a full semantic model. Preserve an authored
    # abstract metaphor unless an explicit factual visual would mislead.
    literal = {"stat_callout", "map_pin", "money_growth", "weights_strength",
               "vault_lock", "rocket", "clock_hourglass", "calendar_streak"}
    if proposed in literal and best >= 3.0 and ranked.get(proposed, 0) < best * 0.35:
        return pick_metaphor_deterministic(text, scene_type, used, previous, index)
    if proposed == previous and ranked and ranked.get(proposed, 0) >= best * 0.65:
        return pick_metaphor_deterministic(text, scene_type, used, previous, index)
    return proposed


def choose_continuity_transition(prev_meta: str | None, next_meta: str, beat_index: int) -> str:
    """Select a continuous-world camera/shape transition (never a carousel swipe)."""
    if beat_index == 0 or prev_meta is None:
        return "slam_in"
    if next_meta == "cta_arcs":
        return "draw_on"
    if (prev_meta, next_meta) in CONTINUITY_PAIRS:
        return CONTINUITY_PAIRS[(prev_meta, next_meta)]
    cycle = ("morph", "zoom_into", "match_cut", "draw_on", "pull_back", "dissolve_glow")
    return cycle[beat_index % len(cycle)]


def choose_camera_move(metaphor: str, beat_index: int, is_cta: bool = False) -> dict[str, Any]:
    """Build deterministic virtual camera parameters for a beat."""
    if is_cta or metaphor == "cta_arcs":
        return {"move": "settle", "zoom": 1.04, "pan_x": 0, "pan_y": 0, "tilt": 0.0}
    if beat_index == 0:
        return {"move": "push_in", "zoom": 1.10, "pan_x": 0, "pan_y": -14, "tilt": 0.0}
    if metaphor == "neurons":
        return {"move": "zoom_into_center", "zoom": 1.16, "pan_x": 8, "pan_y": -10, "tilt": 0.6}
    presets = [
        {"move": "push_in", "zoom": 1.11, "pan_x": 14, "pan_y": -12, "tilt": 0.4},
        {"move": "drift_left", "zoom": 1.08, "pan_x": -18, "pan_y": 8, "tilt": -0.4},
        {"move": "rise_up", "zoom": 1.09, "pan_x": 10, "pan_y": -18, "tilt": 0.3},
        {"move": "pull_back", "zoom": 1.06, "pan_x": -12, "pan_y": 10, "tilt": -0.3},
        {"move": "orbit_subtle", "zoom": 1.10, "pan_x": 16, "pan_y": -8, "tilt": 0.5},
        {"move": "drift_right", "zoom": 1.08, "pan_x": 18, "pan_y": 10, "tilt": -0.35},
    ]
    return dict(presets[beat_index % len(presets)])


def _extract_emphasis_words(text: str, explicit: list[str] | None = None) -> list[str]:
    """Pick 1-3 meaningful Arabic keywords from the beat text for kinetic tracking."""
    raw_words = [w.strip("،؛.!؟«»()[]{}:\"'") for w in (text or "").split()]
    raw_words = [w for w in raw_words if w]
    if explicit:
        valid = [str(w).strip() for w in explicit if str(w).strip() in text]
        if valid:
            return valid[:3]
    stop = {
        "في", "من", "على", "عن", "إلى", "الى", "أن", "ان", "ما", "ماذا", "هل", "لو",
        "هذا", "هذه", "التي", "الذي", "كل", "مع", "هو", "هي", "أو", "او", "لا", "لم",
        "لن", "قد", "كان", "تكون", "يكون", "بين", "حتى", "عند", "لك", "بها", "فيها",
    }
    scored = [w for w in raw_words if normalize_ar(w) not in stop and len(w) >= 3]
    if not scored:
        scored = raw_words[:2]
    # Prefer longer, content-bearing words
    scored.sort(key=lambda w: -len(w))
    return scored[:2]


def _build_kinetic_headline(clause: str, scene_title: str, is_first_subbeat: bool, is_cta: bool) -> str:
    """Create a concise 2-5 word Arabic kinetic phrase integrated into the scene."""
    if is_cta:
        return (scene_title or "تابع ريدرز ميكس").strip()[:36]
    words = [w.strip("،؛.!؟") for w in (clause or "").split() if w.strip("،؛.!؟")]
    if is_first_subbeat and scene_title and len(scene_title.split()) <= 5 and len(words) > 6:
        return scene_title.strip()
    if len(words) <= 7:
        return " ".join(words)
    # Trim leading filler words for punchy kinetic display without cutting off noun phrases
    fillers = {"هل", "تعلم", "ماذا", "ان", "إن", "انها", "و", "ثم", "بل", "لكن"}
    dangling = {"علي", "في", "من", "عن", "الي", "كل", "مع", "ان", "لو", "حل", "ب", "ل", "اصعب", "اكثر", "اقوي"}
    trimmed = list(words)
    while len(trimmed) > 6 and normalize_ar(trimmed[0]) in fillers:
        trimmed.pop(0)
    out = trimmed[:6]
    if len(trimmed) > 6 and normalize_ar(out[-1]) in dangling:
        out = trimmed[:7]
    while len(out) > 2 and normalize_ar(out[-1]) in dangling:
        out.pop()
    return " ".join(out)



# ---------------------------------------------------------------------------
# Narration-grounded validation for every visible storyboard field
# ---------------------------------------------------------------------------

_QUANTITY_GROUPS: dict[str, str] = {
    "0": "صفر اصفار zero",
    "1": "واحد واحده احد احدي one",
    "2": "اثنان اثنتان اثنين اثنتين ثنتان ثنتين two",
    "3": "ثلاث ثلاثه three",
    "4": "اربع اربعه four",
    "5": "خمس خمسه five",
    "6": "ست سته six",
    "7": "سبع سبعه seven",
    "8": "ثمان ثماني ثمانيه eight",
    "9": "تسع تسعه nine",
    "10": "عشر عشره عشرات ten",
    "11": "eleven",
    "12": "twelve",
    "20": "عشرون عشرين twenty",
    "30": "ثلاثون ثلاثين thirty",
    "40": "اربعون اربعين forty",
    "50": "خمسون خمسين fifty",
    "60": "ستون ستين sixty",
    "70": "سبعون سبعين seventy",
    "80": "ثمانون ثمانين eighty",
    "90": "تسعون تسعين ninety",
    "100": "مئه ميه مئهً مئتان مئتين مائتان مائتين مئات مائات hundred hundreds",
    "200": "مئتي مائتي",
    "1000": "الف الفان الفين الفي الاف الوف thousands thousand",
    "1000000": "مليون مليونان مليونين ملايين million millions",
    "1000000000": "مليار ملياران مليارين مليارات بليون billion billions",
    "1000000000000": "تريليون تريليونات trillion",
    "1/2": "نصف نصفين نصفان نصفي انصاف half halves",
    "1/3": "ثلث ثلثان ثلثين ثلثي اثلاث",
    "1/4": "ربع ربعان ربعين ربعان ارباع quarter",
    "2x": "ضعفين ضعفان ضعف أضعاف ضعف double twice",
    "many-x": "اضعاف triple",
    "2-times": "مرتين مرتان",
    "2-days": "يومين يومان",
    "2-hours": "ساعتين ساعتان",
    "2-minutes": "دقيقتين دقيقتان",
    "2-years": "سنتين سنتان عامين عامان",
}
_QUANTITY_WORDS: dict[str, str] = {}
for _value, _words in _QUANTITY_GROUPS.items():
    for _word in _words.split():
        _QUANTITY_WORDS[normalize_ar(_word)] = _value
# "ضعف" commonly means weakness; only unambiguous multiplier forms are quantities.
_QUANTITY_WORDS.pop(normalize_ar("ضعف"), None)

for _i, _forms in {
    300: "ثلاثمئة ثلاثمائة",
    400: "اربعمئة اربعمائة",
    500: "خمسمئة خمسمائة",
    600: "ستمئة ستمائة",
    700: "سبعمئة سبعمائة",
    800: "ثمانمئة ثمانمائة",
    900: "تسعمائة تسعمائة",
}.items():
    for _word in _forms.split():
        _QUANTITY_WORDS[normalize_ar(_word)] = str(_i)
_QUANTITY_WORDS[normalize_ar("تسعمئة")] = "900"

_QUANTITY_PREFIXES = ("وبال", "وال", "بال", "فال", "كال", "لل", "ال", "ول", "وب", "و", "ف", "ب", "ل", "ك")

_UNIT_GROUPS = [
    "%|٪|بالمئه|بالميه|بالمية|بالمئة|بالمئة|percent|percentage",
    "يوم|يوما|يوميا|ايام|day|days",
    "ليله|ليال|ليالي|night|nights",
    "اسبوع|اسابيع|week|weeks",
    "شهر|اشهر|شهور|month|months",
    "سنه|سنوات|سنين|عام|عاما|اعوام|year|years",
    "ساعه|ساعات|hour|hours|hr",
    "دقيقه|دقائق|دقايق|minute|minutes|min",
    "ثانيه|ثوان|ثواني|second|seconds|sec",
    "دولار|دولارات|dollar|dollars|usd|$",
    "دينار|دنانير",
    "درهم|دراهم",
    "ريال|ريالات",
    "جنيه|جنيهات",
    "يورو|euro|euros|€",
    "kilo|kg|كيلو|كيلوغرام|كيلوجرام|كغم",
    "متر|امتار|meter|meters",
    "كيلومتر|كم|km",
    "خطوه|خطوات|step|steps",
    "مره|مرات|time|times",
    "كتاب|كتب|book|books",
    "صفحه|صفحات|page|pages",
    "شخص|اشخاص|people|person",
    "درجه|درجات|degree|degrees|°",
    "الف", "الاف", "مليون", "ملايين", "مليار", "مليارات",
]
_UNIT_ALIASES: dict[str, str] = {}
for _group in _UNIT_GROUPS:
    _parts = [normalize_ar(x) for x in _group.split("|")]
    for _part in _parts:
        _UNIT_ALIASES[_part] = _parts[0]

_NON_UNITS = {normalize_ar(w) for w in (
    "من في على الى عن مع ثم او و هو هي هذا هذه هذه ذلك التي الذي حتى عندما "
    "اذا ان لا لم لن قد كان كانت يكون تكون ايضا فقط تقريبا تقريباً لك لي لنا "
    "and or of in on to the a an is are for with from then"
).split()}


def _canonical_text(text: Any) -> str:
    s = _unicodedata.normalize("NFKC", str(text if text is not None else ""))
    s = "".join(str(_unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in s)
    s = s.replace("٪", "%").replace("﹪", "%").replace("٫", ".").replace("٬", ",")
    s = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", s)
    return normalize_ar(s)


def _phrase_key(text: Any) -> str:
    s = _canonical_text(text)
    # Preserve numeric punctuation that changes meaning, while ignoring sentence punctuation.
    tokens = re.findall(r"[-+−]?\d+(?:[.,]\d+)*|[%$€£‰]|\+|[^\W_]+", s, flags=re.UNICODE)
    return " ".join(tokens).replace("−", "-")


def _is_narration_span(span: Any, narration: str) -> bool:
    key = _phrase_key(span)
    return bool(key) and (" " + key + " ") in (" " + _phrase_key(narration) + " ")


def _lookup_quantity_word(word: str) -> str | None:
    if word in _QUANTITY_WORDS:
        return _QUANTITY_WORDS[word]
    for prefix in _QUANTITY_PREFIXES:
        p = normalize_ar(prefix)
        if word.startswith(p) and word[len(p):] in _QUANTITY_WORDS:
            return _QUANTITY_WORDS[word[len(p):]]
    return None


def _quantity_tokens(text: Any) -> list[dict[str, Any]]:
    """Locate written and numeric quantities, associating each with its adjacent unit."""
    s = _canonical_text(text)
    # Normalize multiword percentage expressions while retaining positions? Use a
    # separate normalized string; adjacent units are read from that same string.
    s = re.sub(r"(?:في|ب)\s+(?:ال)?(?:مئه|ميه|ماءه)(?!\w)", "%", s)
    s = re.sub(r"(?<!\w)(?:بالمئه|بالميه|بالماءه|بالمائه|فيالمئه|per\s+cent|percent|percentage)(?!\w)", "%", s)

    pattern = re.compile(r"(?:[-−](?=\d))?\d+(?:[.,]\d+)*|[%‰$€£]|[^\W\d_]+", flags=re.UNICODE)
    raw = list(pattern.finditer(s))
    out: list[dict[str, Any]] = []
    for i, m in enumerate(raw):
        token = m.group(0)
        value = None
        kind = ""
        numeric = token.lstrip("-−")
        if numeric and numeric[0].isdigit():
            value = token.replace("−", "-")
            kind = "number"
        elif token in ("%", "‰"):
            value = "percent"
            kind = "percent"
        else:
            value = _lookup_quantity_word(token)
            if token == normalize_ar("نص") and i + 1 < len(raw) and raw[i + 1].group(0) == normalize_ar("ساعة"):
                value = "1/2"
            if value is not None:
                kind = "number"

        if kind == "number":
            unit = ""
            if i + 1 < len(raw):
                nxt = raw[i + 1]
                between = s[m.end():nxt.start()]
                if not re.search(r"[،؛.!؟,;!?\n]", between):
                    candidate = nxt.group(0)
                    if candidate in _UNIT_ALIASES:
                        unit = _UNIT_ALIASES[candidate]
            prefix_currency = ""
            if i > 0 and raw[i - 1].group(0) in ("$", "€", "£") and not s[raw[i - 1].end():m.start()].strip():
                prefix_currency = _UNIT_ALIASES.get(raw[i - 1].group(0), raw[i - 1].group(0))
            out.append({
                "value": value,
                "kind": kind,
                "unit": prefix_currency or unit,
                "percent": unit == "%",
            })
        elif kind == "percent":
            # A percent mark immediately attached to a quantity is already recorded above.
            attached = bool(out and out[-1]["kind"] == "number" and out[-1].get("percent")
                            and i > 0 and raw[i - 1].end() <= m.start()
                            and not s[raw[i - 1].end():m.start()].strip()
                            and (raw[i - 1].group(0).lstrip("-−")[:1].isdigit()
                                 or _lookup_quantity_word(raw[i - 1].group(0)) is not None))
            if not attached:
                out.append({"value": "percent", "kind": "percent", "unit": "", "percent": True})
    return out


def quantities_supported(candidate: Any, narration: str) -> bool:
    """True only when every quantity in candidate is supported by this narration."""
    if candidate is None:
        return True
    wanted = _quantity_tokens(candidate)
    source = _quantity_tokens(narration)
    # Unicode numeric characters that are not decimal digits, e.g. superscripts.
    src_raw = _canonical_text(narration)
    for ch in _canonical_text(candidate):
        if _unicodedata.category(ch) in ("No", "Nl") and ch not in src_raw:
            return False
    for q in wanted:
        matches = [x for x in source if x["kind"] == q["kind"] and x["value"] == q["value"]]
        if q["kind"] == "percent":
            if not any(x.get("percent") for x in source):
                return False
            continue
        if not matches:
            return False
        if q["unit"] and not any(x["unit"] == q["unit"] for x in matches):
            return False
        if q["percent"] and not any(x["percent"] for x in matches):
            return False
    return True


_DIGIT_CONTEXT_RE = re.compile(r"(?:[-−](?=\d))?\d+(?:[.,]\d+)*")


def _numeric_contexts(text: str) -> list[dict[str, str]]:
    """Extract numeric occurrences and the unit immediately following each occurrence."""
    # Use original text for displaying units, normalizing one character at a time
    # through a translated string that preserves offsets.
    raw = str(text or "")
    chars = []
    for ch in raw:
        if ch.isdecimal():
            chars.append(str(_unicodedata.decimal(ch)))
        else:
            chars.append("" if _AR_DIACRITICS_RE.fullmatch(ch) else ch)
    raw = "".join(chars)
    translated = raw.replace("٪", "%").replace("٫", ".").replace("٬", ",")
    results: list[dict[str, str]] = []
    for m in _DIGIT_CONTEXT_RE.finditer(translated):
        # Allow attached Arabic prefixes (بـ20), but not fragments of Latin identifiers.
        if m.start() > 0 and translated[m.start() - 1].isascii() and (
            translated[m.start() - 1].isalnum() or translated[m.start() - 1] == "_"
        ):
            continue
        tail = raw[m.end():]
        unit = ""
        suffix = ""
        pct = re.match(
            r"\s*(?:[%٪]|بالمئة|بالميه|بالمية|بالمائة|بالمئه|في\s+المئة|في\s+المائة|في\s+الميه|per\s+cent\b|percent\b)",
            tail, flags=re.IGNORECASE,
        )
        if pct:
            suffix = "%"
            unit = "%"
        else:
            plus = re.match(r"\+", tail)
            if plus:
                suffix = "+"
            word = re.match(r"\s+([^\W_]+)|([^\W\d_]+)", tail, flags=re.UNICODE)
            if word and not plus:
                first = word.group(1) or word.group(2) or ""
                if normalize_ar(first) not in _NON_UNITS and not re.search(r"\d", first):
                    # Only treat a following word as a unit if it is a known unit,
                    # quantity multiplier, or a noun. Check the remaining caller logic.
                    unit = first
                    if _lookup_quantity_word(normalize_ar(first)) in (
                        "100", "1000", "1000000", "1000000000", "1000000000000"
                    ) or normalize_ar(first) in {normalize_ar(x) for x in ("الف", "مليون", "مليار", "الاف", "ملايين")}:
                        more = re.match(r"\s+([^\W\d_]+)", tail[word.end():])
                        if more and normalize_ar(more.group(1)) in _UNIT_ALIASES:
                            unit += " " + more.group(1)
            before = raw[:m.start()].rstrip()
            if not unit and before and before[-1] in "$€£":
                unit = before[-1]
        results.append({"raw": m.group(0).replace("−", "-"), "suffix": suffix, "unit": unit})
    return results


def _narration_of(scene: dict[str, Any]) -> str:
    return str(scene.get("narr") or scene.get("title") or "").strip()


def _narration_headline(beat_text: str) -> str:
    return _build_kinetic_headline(beat_text, "", False, False)


def _verified_headline(headline: Any, beat_text: str, narration: str) -> str:
    h = str(headline or "").strip()
    if h and quantities_supported(h, narration):
        return h
    return _narration_headline(beat_text)


def sanitize_metaphor_params(
    metaphor: str,
    raw_params: dict[str, Any] | None,
    beat_text: str,
    scene: dict[str, Any],
) -> dict[str, Any]:
    """Strictly sanitize metaphor parameters against this scene's narration."""
    params: dict[str, Any] = {}
    src = raw_params if isinstance(raw_params, dict) else {}
    narration = _narration_of(scene)
    local_text = beat_text if _is_narration_span(beat_text, narration) else narration

    cand_num = src.get("number") if src.get("number") is not None else src.get("value")
    contexts = _numeric_contexts(local_text)
    all_contexts = contexts + [c for c in _numeric_contexts(narration) if c not in contexts]
    selected: dict[str, str] | None = None

    if cand_num is not None and not isinstance(cand_num, (bool, dict, list, tuple)):
        cand = _canonical_text(cand_num)
        m = re.fullmatch(r"([-+]?\d+(?:[.,]\d+)?)(?:\s*([%+]))?(?:\s+(.+))?", cand)
        if m:
            number, suffix, extra_unit = m.group(1), m.group(2) or "", (m.group(3) or "").strip()
            matching = [c for c in all_contexts if c["raw"] == number and c["suffix"] == suffix]
            requested_unit = _canonical_text(src.get("unit") or extra_unit or "")
            if requested_unit:
                exact = [c for c in matching if _unit_key(c["unit"]) == _unit_key(requested_unit)]
            else:
                exact = []
            if matching and (not extra_unit or any(_unit_key(c["unit"]) == _unit_key(extra_unit) for c in matching)):
                pool = exact or matching
                if extra_unit:
                    pool = [c for c in pool if _unit_key(c["unit"]) == _unit_key(extra_unit)] or matching
                selected = pool[0]
                params["number"] = str(cand_num).strip() if not extra_unit else number + suffix
            else:
                # Preserve explicit clock conversions such as "نصف ساعة" -> 30.
                clock = extract_clock_minutes(narration)
                if clock is not None and number == str(clock) and not suffix and not extra_unit and not _numeric_contexts(narration):
                    params["number"] = str(clock)
                    if src.get("unit"):
                        params["unit"] = "دقيقة"

    if "number" not in params and contexts:
        selected = contexts[0]
        params["number"] = selected["raw"] + selected["suffix"]

    # Never copy a model-provided unit: derive it from the verified occurrence.
    if selected is not None and src.get("unit") and selected["unit"]:
        params["unit"] = selected["unit"][:24]

    clock = extract_clock_minutes(local_text) or extract_clock_minutes(narration)
    if clock is not None and metaphor in ("brain", "clock_hourglass", "calendar_streak"):
        params["clock_minutes"] = clock
        params["show_clock"] = True

    norm_b = normalize_ar(local_text)
    if metaphor == "battery_charge":
        if any(w in norm_b for w in ("استنزاف", "ارهاق", "تعب", "خمول", "نفاد", "drain", "burnout")):
            params["mode"] = "drain"
        else:
            params["mode"] = "charge"

    if isinstance(src.get("label"), str) and src["label"].strip():
        lbl = src["label"].strip()
        if quantities_supported(lbl, narration) and quantities_supported(lbl[:36], narration):
            params["label"] = lbl[:36]

    if isinstance(src.get("items"), list):
        clean_items: list[str] = []
        for it in src["items"][:4]:
            if not isinstance(it, (str, int, float)) or isinstance(it, bool):
                continue
            item = str(it).strip()
            if item and quantities_supported(item, narration) and quantities_supported(item[:32], narration):
                clean_items.append(item[:32])
        if clean_items:
            params["items"] = clean_items

    return params


def _unit_key(unit: Any) -> str:
    key = _canonical_text(unit)
    return _UNIT_ALIASES.get(key, key)


# ---------------------------------------------------------------------------
# Public Storyboard Planner (LLM Storyboard Validator + Deterministic Fallback)
# ---------------------------------------------------------------------------
def validate_storyboard_entry(entry: Any) -> dict[str, Any] | None:
    """Validate a single raw storyboard entry from LLM JSON. Returns normalized dict or None."""
    if not isinstance(entry, dict):
        return None
    meta = str(entry.get("metaphor") or "").strip().lower()
    if meta not in VALID_METAPHORS:
        return None

    cam_raw = entry.get("camera")
    if isinstance(cam_raw, str):
        cam_move = cam_raw.strip().lower()
        cam = {"move": cam_move if cam_move in VALID_CAMERA_SET else "push_in"}
    elif isinstance(cam_raw, dict):
        cam_move = str(cam_raw.get("move") or "push_in").strip().lower()
        cam = {
            "move": cam_move if cam_move in VALID_CAMERA_SET else "push_in",
            "zoom": float(cam_raw.get("zoom", 1.10)) if isinstance(cam_raw.get("zoom"), (int, float)) else 1.10,
            "pan_x": float(cam_raw.get("pan_x", 0)) if isinstance(cam_raw.get("pan_x"), (int, float)) else 0.0,
            "pan_y": float(cam_raw.get("pan_y", -10)) if isinstance(cam_raw.get("pan_y"), (int, float)) else -10.0,
            "tilt": float(cam_raw.get("tilt", 0)) if isinstance(cam_raw.get("tilt"), (int, float)) else 0.0,
        }
        cam["zoom"] = max(1.0, min(1.22, cam["zoom"]))
        cam["pan_x"] = max(-36.0, min(36.0, cam["pan_x"]))
        cam["pan_y"] = max(-36.0, min(36.0, cam["pan_y"]))
        cam["tilt"] = max(-2.5, min(2.5, cam["tilt"]))
    else:
        cam = {"move": "push_in", "zoom": 1.10, "pan_x": 0.0, "pan_y": -10.0, "tilt": 0.0}

    trans = str(entry.get("transition") or "").strip().lower()
    if trans not in VALID_TRANSITION_SET:
        trans = ""

    sfx_raw = entry.get("sfx")
    sfx: list[str] = []
    if isinstance(sfx_raw, list):
        sfx = [str(x).strip().lower() for x in sfx_raw if str(x).strip().lower() in VALID_SFX_EVENTS][:4]

    emph_raw = entry.get("emphasis")
    emphasis = [str(x).strip() for x in emph_raw if str(x).strip()][:3] if isinstance(emph_raw, list) else []

    si = entry.get("scene_index")
    scene_index = int(si) if isinstance(si, int) and si >= 0 else None

    from editorial_scene import validate_hint
    return {
        "scene_index": scene_index,
        "text_span": str(entry.get("text_span") or "").strip(),
        "headline": str(entry.get("headline") or "").strip()[:48],
        "metaphor": meta,
        "params": entry.get("params") if isinstance(entry.get("params"), dict) else {},
        "scene_design_hint": validate_hint(entry.get("scene_design", entry.get("scene_design_hint"))),
        "camera": cam,
        "transition": trans,
        "emphasis": emphasis,
        "sfx": sfx,
    }


def _caption_text(caption: dict[str, Any]) -> str:
    words = caption.get("words") if isinstance(caption.get("words"), list) else []
    return str(caption.get("text") or " ".join(
        str(w) if isinstance(w, str) else str(w.get("text") or w.get("word") or "")
        for w in words if isinstance(w, (str, dict))
    )).strip()


def _sanitize_other_visible_text(cfg: dict[str, Any], beats: list[dict[str, Any]]) -> None:
    """Validate subtitles and optional animated-character text against scene narration."""
    scenes = cfg.get("scenes") or []
    windows = []
    for i, sc in enumerate(scenes):
        matching = [b for b in beats if b["scene_index"] == i]
        if matching:
            windows.append((float(matching[0]["start"]), float(matching[-1]["end"]), sc))

    def locate(item):
        try:
            start = float(item.get("start", item.get("t0", 0)) or 0)
            end = float(item.get("end", item.get("t1", start)) or start)
        except (TypeError, ValueError):
            start = end = 0.0
        mid = (start + end) / 2
        for t0, t1, sc in windows:
            if t0 <= mid <= t1:
                return t0, t1, sc, start, end
        if windows:
            t0, t1, sc = min(windows, key=lambda w: abs(mid - max(w[0], min(w[1], mid))))
            return t0, t1, sc, start, end
        return None

    def replacement(location):
        t0, t1, sc, start, end = location
        words = _narration_of(sc).split()
        if not words:
            return ""
        duration = max(0.001, t1 - t0)
        a = int(max(0.0, min(1.0, (start - t0) / duration)) * len(words))
        a = min(a, len(words) - 1)
        b = int(round(max(0.0, min(1.0, (end - t0) / duration)) * len(words)))
        b = max(a + 1, min(len(words), b))
        return " ".join(words[a:min(b, a + 6)])

    if isinstance(cfg.get("captions"), list):
        clean = []
        for caption in cfg["captions"]:
            if not isinstance(caption, dict):
                continue
            location = locate(caption)
            text = _caption_text(caption)
            if location and not quantities_supported(text, _narration_of(location[2])):
                caption = dict(caption)
                caption["text"] = replacement(location)
                caption["words"] = []
            clean.append(caption)
        cfg["captions"] = clean

    tts_data = cfg.get("_tts")
    if isinstance(tts_data, dict) and isinstance(tts_data.get("words"), list):
        words = []
        changed = False
        for word in tts_data["words"]:
            if isinstance(word, dict):
                location = locate(word)
                text = str(word.get("word") or word.get("text") or "")
                if location and not quantities_supported(text, _narration_of(location[2])):
                    word = dict(word)
                    safe = replacement(location)
                    word["word"] = safe
                    word["text"] = safe
                    changed = True
            words.append(word)
        if changed:
            cfg["_tts"] = dict(tts_data)
            cfg["_tts"]["words"] = words

    for i, sc in enumerate(scenes):
        anim = sc.get("animation")
        if not isinstance(anim, dict):
            continue
        narr = _narration_of(sc)
        anim_copy = None
        for group, field in (("characters", "label"), ("props", "text")):
            entries = anim.get(group)
            if not isinstance(entries, list):
                continue
            for j, entry in enumerate(entries):
                if isinstance(entry, dict) and entry.get(field) and not quantities_supported(entry[field], narr):
                    if anim_copy is None:
                        anim_copy = copy.deepcopy(anim)
                    anim_copy[group][j][field] = ""
        if anim_copy is not None:
            scenes[i] = dict(sc)
            scenes[i]["animation"] = anim_copy


def plan_storyboard(cfg: dict[str, Any]) -> dict[str, Any]:
    """Build the validated, time-aligned v4 continuous-world storyboard for a reel config.

    - Uses `cfg["storyboard"]` from the single Gemini writer call when valid.
    - Falls back seamlessly (per scene or full reel) to the deterministic Arabic
      semantic director so `mode=config` and offline runs also get topic-fitting visuals.
    - Attaches `cfg["_v4_storyboard"]` and returns a summary dict.
    """
    scenes = cfg.get("scenes") or []
    if not scenes:
        cfg["_v4_storyboard"] = {"version": 4, "source": "empty", "beats": []}
        return cfg["_v4_storyboard"]

    # Collect per-scene time windows (already synced by scene_engine.sync_scene_timings or fallback)
    from timeline_audit import timeline_words
    tts_words_all = timeline_words(cfg.get("_tts"))
    scene_windows: list[tuple[float, float]] = []
    cursor = 0.0
    for sc in scenes:
        if "start" in sc and "end" in sc and float(sc["end"]) > float(sc["start"]):
            t0, t1 = float(sc["start"]), float(sc["end"])
        else:
            d = float(sc.get("dur") or 4.5)
            t0, t1 = cursor, cursor + d
        scene_windows.append((t0, t1))
        cursor = t1

    # Index any valid LLM-provided storyboard entries by scene_index
    raw_sb = cfg.get("storyboard")
    llm_by_scene: dict[int, list[dict[str, Any]]] = {}
    valid_llm_count = 0
    if isinstance(raw_sb, list):
        for idx, raw_entry in enumerate(raw_sb):
            v = validate_storyboard_entry(raw_entry)
            if v is None:
                continue
            si = v["scene_index"] if v["scene_index"] is not None else min(idx, len(scenes) - 1)
            if 0 <= si < len(scenes):
                llm_by_scene.setdefault(si, []).append(v)
                valid_llm_count += 1

    beats: list[dict[str, Any]] = []
    used_metaphors: set[str] = set()
    prev_metaphor: str | None = None
    global_beat_idx = 0

    for si, sc in enumerate(scenes):
        t0, t1 = scene_windows[si]
        dur = max(0.8, t1 - t0)
        sc_type = str(sc.get("type") or "hook").strip().lower()
        is_cta = (sc_type == "cta") or (si == len(scenes) - 1 and sc_type == "cta")
        narr = str(sc.get("narr") or sc.get("title") or "").strip()
        title = str(sc.get("title") or "").strip()

        # A word belongs to exactly one adjacent scene; malformed timestamps
        # must not crash storyboard construction before the timing fallback.
        sc_words = []
        for w in tts_words_all:
            if not isinstance(w, dict):
                continue
            try:
                start = float(w["start"])
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            if math.isfinite(start) and t0 <= start < t1:
                sc_words.append(w)
        sc_words.sort(key=lambda w: float(w["start"]))

        llm_entries = llm_by_scene.get(si) or []
        # Multiple authored beats must cover the sentence once, in order.
        # A single entry may describe a focal phrase; its full-scene timing
        # and existing narration-grounded parameter validation remain valid.
        if len(llm_entries) > 1:
            proposed_tokens = [token for entry in llm_entries
                               for token in _phrase_key(entry["text_span"]).split()]
            max_beats = 1 if is_cta else max(1, min(3, int(round(dur / 2.1))))
            if (len(llm_entries) > max_beats
                    or any(not _is_narration_span(e["text_span"], narr)
                           or not quantities_supported(e["text_span"], narr)
                           for e in llm_entries)
                    or proposed_tokens != _phrase_key(narr).split()):
                llm_entries = []
        if llm_entries:
            words = narr.split()
            clauses = []
            for bi, e in enumerate(llm_entries):
                requested = e["text_span"]
                if requested and _is_narration_span(requested, narr) and quantities_supported(requested, narr):
                    clauses.append(requested)
                else:
                    count = len(llm_entries)
                    start, end = bi * len(words) // count, (bi + 1) * len(words) // count
                    clauses.append(" ".join(words[start:end]) or narr)
            ranges = _align_clauses_to_time(clauses, t0, t1, sc_words)
            for bi, (entry, (bt0, bt1)) in enumerate(zip(llm_entries, ranges)):
                beat_text = clauses[bi]
                meta = direct_metaphor(beat_text, sc_type, entry["metaphor"],
                                       used_metaphors, prev_metaphor, global_beat_idx)
                corrected = meta != entry["metaphor"]

                params = sanitize_metaphor_params(meta, None if corrected else entry["params"], beat_text, sc)
                trans = (None if corrected else entry["transition"]) or choose_continuity_transition(prev_metaphor, meta, global_beat_idx)
                cam = (None if corrected else entry["camera"]) or choose_camera_move(meta, global_beat_idx, is_cta=is_cta)
                if "zoom" not in cam:
                    cam = {**choose_camera_move(meta, global_beat_idx, is_cta=is_cta), **cam}
                sfx = (None if corrected else entry["sfx"]) or list(METAPHOR_DEFAULT_SFX.get(meta, ["whoosh"]))
                headline = _verified_headline(
                    entry["headline"] or _build_kinetic_headline(beat_text, title, bi == 0, is_cta),
                    beat_text, narr,
                )
                emphasis = _extract_emphasis_words(headline + " " + beat_text, entry["emphasis"])

                beats.append({
                    "id": f"b{global_beat_idx}",
                    "beat_index": global_beat_idx,
                    "scene_index": si,
                    "sub_index": bi,
                    "scene_type": sc_type,
                    "is_cta": is_cta,
                    "start": bt0,
                    "end": bt1,
                    "dur": round(bt1 - bt0, 3),
                    "text_span": beat_text,
                    "headline": headline,
                    "metaphor": meta,
                    "params": params,
                    "camera": cam,
                    "transition": trans,
                    "emphasis": emphasis,
                    "sfx": sfx,
                    "source": "corrected" if corrected else "llm",
                    "scene_design_hint": entry.get("scene_design_hint"),
                })
                used_metaphors.add(meta)
                prev_metaphor = meta
                global_beat_idx += 1
        else:
            clauses = split_scene_into_clauses(narr, dur, scene_type=sc_type)
            ranges = _align_clauses_to_time(clauses, t0, t1, sc_words)
            for bi, (clause, (bt0, bt1)) in enumerate(zip(clauses, ranges)):
                beat_text = clause or narr
                meta = pick_metaphor_deterministic(
                    beat_text,
                    sc_type,
                    used_metaphors,
                    prev_metaphor,
                    global_beat_idx,
                )
                params = sanitize_metaphor_params(meta, None, beat_text, sc)
                trans = choose_continuity_transition(prev_metaphor, meta, global_beat_idx)
                cam = choose_camera_move(meta, global_beat_idx, is_cta=is_cta)
                sfx = list(METAPHOR_DEFAULT_SFX.get(meta, ["whoosh"]))
                headline = _verified_headline(
                    _build_kinetic_headline(beat_text, title, bi == 0, is_cta), beat_text, narr
                )
                fallback_emphasis = sc.get("emphasis")
                emphasis = _extract_emphasis_words(
                    headline + " " + beat_text,
                    fallback_emphasis if isinstance(fallback_emphasis, list) else None,
                )

                beats.append({
                    "id": f"b{global_beat_idx}",
                    "beat_index": global_beat_idx,
                    "scene_index": si,
                    "sub_index": bi,
                    "scene_type": sc_type,
                    "is_cta": is_cta,
                    "start": bt0,
                    "end": bt1,
                    "dur": round(bt1 - bt0, 3),
                    "text_span": beat_text,
                    "headline": headline,
                    "metaphor": meta,
                    "params": params,
                    "camera": cam,
                    "transition": trans,
                    "emphasis": emphasis,
                    "sfx": sfx,
                    "source": "fallback",
                })
                used_metaphors.add(meta)
                prev_metaphor = meta
                global_beat_idx += 1

    # Editorial pacing uses actual narrated timing, never fabricated claims.
    for i, beat in enumerate(beats):
        # Sound and camera energy serve the editorial arc, not every cut.
        previous = beats[i - 1] if i else None
        if beat["is_cta"]:
            beat["camera"] = choose_camera_move("cta_arcs", i, is_cta=True)
            beat["transition"] = "draw_on" if i else "slam_in"
            beat["sfx"] = ["sonic_logo"]
        elif i:
            # A rapid beat gets a stable shot instead of a new camera flourish.
            if beat["dur"] < 1.5:
                beat["camera"] = {"move": "settle", "zoom": 1.04,
                                  "pan_x": 0, "pan_y": 0, "tilt": 0.0}
            if previous["metaphor"] == beat["metaphor"]:
                beat["transition"] = "match_cut"
                beat["sfx"] = []
            elif beat["dur"] < 1.5:
                beat["transition"] = "match_cut"
                beat["sfx"] = []
            else:
                beat["sfx"] = beat["sfx"][:1]
        # Attach observable pacing diagnostics for later quality evaluation;
        # these are internal metadata, not numbers shown on the video.
        beat["editorial_role"] = ("close" if beat["is_cta"] else
                                  "hook" if i == 0 else
                                  "hold" if previous and previous["metaphor"] == beat["metaphor"] else
                                  "develop")
        narr = _narration_of(scenes[beat["scene_index"]])
        beat["emphasis"] = [w for w in beat["emphasis"] if quantities_supported(w, narr)]

    # Phase 1: registry audit only. The proven renderer remains authoritative.
    # External providers cannot execute, and unresolved skills are never advertised.
    from creative_skills import load_registry, resolve_svg, select_composition, resolve_capability, composition_cue
    registry = load_registry()
    for beat in beats:
        narr = _narration_of(scenes[beat["scene_index"]])
        beat["composition_id"] = select_composition(
            beat["text_span"], beat["editorial_role"], beat["dur"],
        ) if beat["metaphor"] not in {"stat_callout", "cta_arcs"} else None
        if beat["composition_id"] and not resolve_capability(registry, "svg_composer", beat["composition_id"], beat["editorial_role"]):
            beat["composition_id"] = None
        cue = composition_cue(beat, tts_words_all)
        if cue:
            beat["composition_cue"] = cue
        beat["creative_skill_id"] = resolve_svg(
            registry, beat["metaphor"], role=beat["editorial_role"],
            valid_metaphors=VALID_METAPHORS,
            has_verified_quantity=bool(extract_script_numbers(narr)),
        )

    from creative_brain import educational_intent, plan_collage, route_art
    from editorial_scene import attach_editorial
    attach_editorial(cfg, beats)
    for index, beat in enumerate(beats):
        beat["teaching_intent"] = educational_intent(scenes[beat["scene_index"]], beat, index, registry)

    plan_collage(cfg, beats)
    video_style = route_art(cfg, beats)
    from smart_director import direct_beats
    art_direction_audit = direct_beats(beats)
    from creative_skills import plan_spoken_tools
    plan_spoken_tools(scenes, scene_windows, beats, tts_words_all)
    source = "llm" if (valid_llm_count > 0 and all(b["source"] == "llm" for b in beats)) else (
        "hybrid" if any(b["source"] in {"llm", "corrected"} for b in beats) else "fallback"
    )
    sb = {
        "version": 4,
        "source": source,
        "beat_count": len(beats),
        "metaphors": [b["metaphor"] for b in beats],
        "art_direction_audit": art_direction_audit,
        "visual_style": video_style,
        "beats": beats,
    }
    _sanitize_other_visible_text(cfg, beats)
    cfg["_v4_storyboard"] = sb
    return sb
