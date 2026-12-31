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

import math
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
    norm = normalize_ar(text)
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    for m in _NUMBER_TOKEN_RE.finditer(norm):
        raw_num = m.group(1)
        suffix = m.group(2) or ""
        if not suffix and ("بالمئه" in norm or "في المئه" in norm or "بالميه" in norm):
            suffix = "%"
        key = raw_num + suffix
        if key not in seen:
            seen.add(key)
            found.append({"raw": raw_num, "suffix": suffix})
    return found


def extract_clock_minutes(text: str) -> int | None:
    """Return exact clock minutes ONLY if stated explicitly in the text (e.g. 'نصف ساعة' -> 30, '30 دقيقة' -> 30)."""
    norm = normalize_ar(text)
    for phrase, mins, _ in _ARABIC_CLOCK_PHRASES:
        if phrase in norm:
            return mins
    m = re.search(r"(\d{1,2})\s*(?:دقيقه|دقائق|دقايق|min|minutes)", norm)
    if m:
        val = int(m.group(1))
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
    total_dur = max(0.5, scene_end - scene_start)
    if n <= 1:
        return [(round(scene_start, 3), round(scene_end, 3))]

    word_counts = [max(1, len(c.split())) for c in clauses]
    total_words = sum(word_counts)

    if scene_words and len(scene_words) >= n:
        ranges: list[tuple[float, float]] = []
        cursor = 0
        w_total = len(scene_words)
        for idx, wc in enumerate(word_counts):
            if idx == n - 1:
                end_idx = w_total - 1
            else:
                share = max(1, int(round(w_total * (wc / total_words))))
                end_idx = min(w_total - (n - idx), cursor + share - 1)
            t0 = scene_start if idx == 0 else float(scene_words[cursor].get("start", scene_start))
            t1 = scene_end if idx == n - 1 else float(scene_words[end_idx].get("end", scene_end))
            t0 = max(scene_start, min(scene_end - 0.4, t0))
            t1 = max(t0 + 0.5, min(scene_end, t1))
            if ranges and t0 < ranges[-1][1]:
                t0 = ranges[-1][1]
            ranges.append((round(t0, 3), round(t1, 3)))
            cursor = min(w_total - 1, end_idx + 1)
        # Ensure contiguous coverage
        if ranges:
            ranges[0] = (round(scene_start, 3), ranges[0][1])
            ranges[-1] = (ranges[-1][0], round(scene_end, 3))
            for i in range(1, len(ranges)):
                if ranges[i][0] != ranges[i - 1][1]:
                    ranges[i] = (ranges[i - 1][1], max(ranges[i - 1][1] + 0.4, ranges[i][1]))
        return ranges

    # Proportional character/word fallback
    weights = [max(4, len(c)) for c in clauses]
    w_sum = sum(weights)
    ranges = []
    cur = scene_start
    for idx, w in enumerate(weights):
        nxt = scene_end if idx == n - 1 else cur + total_dur * (w / w_sum)
        ranges.append((round(cur, 3), round(nxt, 3)))
        cur = nxt
    return ranges


# ---------------------------------------------------------------------------
# Deterministic Semantic Metaphor Selector
# ---------------------------------------------------------------------------
def score_metaphors_for_text(text: str, scene_type: str = "") -> list[tuple[str, float]]:
    """Score all metaphors against an Arabic/English beat text using whole-word matching."""
    tokens = tokenize_normalized(text)
    norm_full = normalize_ar(text)
    scores: dict[str, float] = {}

    for tok in tokens:
        for meta, weight in ARABIC_METAPHOR_LEXICON.get(tok, ()):
            scores[meta] = scores.get(meta, 0.0) + weight

    # Check multi-word Arabic phrases in lexicon (e.g. 'لغة الجسد', 'كل يوم', 'حرية مالية')
    for phrase, entries in ARABIC_METAPHOR_LEXICON.items():
        if " " in phrase and phrase in norm_full:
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

    ranked = score_metaphors_for_text(text, scene_type=scene_type)
    # 1. Best unused semantic match
    for meta, _ in ranked:
        if meta != "cta_arcs" and meta not in used_metaphors:
            return meta
    # 2. Curated unused fallback pool (strict zero-repetition across the reel!)
    for offset in range(len(_FALLBACK_POOL)):
        cand = _FALLBACK_POOL[(beat_index + offset) % len(_FALLBACK_POOL)]
        if cand not in used_metaphors and cand != prev_metaphor:
            return cand
    # 3. Last resort only after pool exhaustion: best non-adjacent semantic match
    for meta, _ in ranked:
        if meta != "cta_arcs" and meta != prev_metaphor:
            return meta
    return "lightbulb" if prev_metaphor != "lightbulb" else "compass"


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


def sanitize_metaphor_params(
    metaphor: str,
    raw_params: dict[str, Any] | None,
    beat_text: str,
    scene: dict[str, Any],
) -> dict[str, Any]:
    """Strictly sanitize metaphor parameters: NEVER invent numbers or facts."""
    params: dict[str, Any] = {}
    src = raw_params if isinstance(raw_params, dict) else {}
    full_text = f"{beat_text} {scene.get('title', '')} {scene.get('narr', '')} {scene.get('value', '')}"

    # 1. Numbers: only allow verified numbers present in the script
    cand_num = src.get("number") if src.get("number") is not None else src.get("value")
    if cand_num is not None and _number_exists_in_text(cand_num, full_text):
        params["number"] = str(cand_num).strip()
        if src.get("unit"):
            params["unit"] = str(src["unit"]).strip()[:24]
    else:
        script_nums = extract_script_numbers(beat_text)
        if script_nums:
            params["number"] = script_nums[0]["raw"] + script_nums[0]["suffix"]

    # 2. Clock minutes (only if explicitly stated in text, e.g., 'نصف ساعة' -> 30)
    clk = extract_clock_minutes(beat_text) or extract_clock_minutes(scene.get("narr", ""))
    if clk is not None and metaphor in ("brain", "clock_hourglass", "calendar_streak"):
        params["clock_minutes"] = clk
        params["show_clock"] = True

    # 3. Battery mode (drain vs charge)
    norm_b = normalize_ar(beat_text)
    if metaphor == "battery_charge":
        if any(w in norm_b for w in ("استنزاف", "ارهاق", "تعب", "خمول", "نفاد", "drain", "burnout")):
            params["mode"] = "drain"
        else:
            params["mode"] = "charge"

    # 4. Safe short label (only from provided param or beat text, max 36 chars)
    if isinstance(src.get("label"), str) and src["label"].strip():
        lbl = src["label"].strip()[:36]
        # Reject labels containing invented digits
        lbl_nums = extract_script_numbers(lbl)
        if not lbl_nums or all(_number_exists_in_text(n["raw"], full_text) for n in lbl_nums):
            params["label"] = lbl

    # 5. Items list (e.g. for puzzle/stairs/compare — sanitized, no invented numbers)
    if isinstance(src.get("items"), list):
        clean_items: list[str] = []
        for it in src["items"][:4]:
            s = str(it).strip()[:32]
            if not s:
                continue
            it_nums = extract_script_numbers(s)
            if not it_nums or all(_number_exists_in_text(n["raw"], full_text) for n in it_nums):
                clean_items.append(s)
        if clean_items:
            params["items"] = clean_items

    return params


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

    return {
        "scene_index": scene_index,
        "text_span": str(entry.get("text_span") or "").strip(),
        "headline": str(entry.get("headline") or "").strip()[:48],
        "metaphor": meta,
        "params": entry.get("params") if isinstance(entry.get("params"), dict) else {},
        "camera": cam,
        "transition": trans,
        "emphasis": emphasis,
        "sfx": sfx,
    }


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
    tts_words_all = (cfg.get("_tts") or {}).get("words") or []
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

        # Words belonging to this scene window
        sc_words = [
            w for w in tts_words_all
            if isinstance(w, dict) and float(w.get("start", -1)) >= t0 - 0.12 and float(w.get("start", 9999)) < t1 + 0.08
        ]

        llm_entries = llm_by_scene.get(si) or []
        if llm_entries:
            clauses = [e["text_span"] or narr for e in llm_entries]
            ranges = _align_clauses_to_time(clauses, t0, t1, sc_words)
            for bi, (entry, (bt0, bt1)) in enumerate(zip(llm_entries, ranges)):
                beat_text = entry["text_span"] or narr
                meta = "cta_arcs" if is_cta else entry["metaphor"]
                # Prevent stat_callout without a real script number
                if meta == "stat_callout" and not extract_script_numbers(f"{beat_text} {title} {sc.get('value', '')}"):
                    meta = pick_metaphor_deterministic(beat_text, sc_type, used_metaphors, prev_metaphor, global_beat_idx)
                # Prevent accidental repetition when LLM repeats the same metaphor back-to-back
                if meta != "cta_arcs" and meta == prev_metaphor:
                    meta = pick_metaphor_deterministic(beat_text, sc_type, used_metaphors, prev_metaphor, global_beat_idx)

                params = sanitize_metaphor_params(meta, entry["params"], beat_text, sc)
                trans = entry["transition"] or choose_continuity_transition(prev_metaphor, meta, global_beat_idx)
                cam = entry["camera"] or choose_camera_move(meta, global_beat_idx, is_cta=is_cta)
                if "zoom" not in cam:
                    cam = {**choose_camera_move(meta, global_beat_idx, is_cta=is_cta), **cam}
                sfx = entry["sfx"] or list(METAPHOR_DEFAULT_SFX.get(meta, ["whoosh"]))
                headline = entry["headline"] or _build_kinetic_headline(beat_text, title, bi == 0, is_cta)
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
                    "source": "llm",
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
                    f"{beat_text} {title if bi == 0 else ''}",
                    sc_type,
                    used_metaphors,
                    prev_metaphor,
                    global_beat_idx,
                )
                params = sanitize_metaphor_params(meta, None, beat_text, sc)
                trans = choose_continuity_transition(prev_metaphor, meta, global_beat_idx)
                cam = choose_camera_move(meta, global_beat_idx, is_cta=is_cta)
                sfx = list(METAPHOR_DEFAULT_SFX.get(meta, ["whoosh"]))
                headline = _build_kinetic_headline(beat_text, title, bi == 0, is_cta)
                emphasis = _extract_emphasis_words(headline + " " + beat_text, sc.get("emphasis"))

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

    source = "llm" if (valid_llm_count > 0 and all(b["source"] == "llm" for b in beats)) else (
        "hybrid" if valid_llm_count > 0 else "fallback"
    )
    sb = {
        "version": 4,
        "source": source,
        "beat_count": len(beats),
        "metaphors": [b["metaphor"] for b in beats],
        "beats": beats,
    }
    cfg["_v4_storyboard"] = sb
    return sb
