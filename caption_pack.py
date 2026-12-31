#!/usr/bin/env python3
"""Readers Mix — publishing pack (TITLE / CAPTION / HASHTAGS) for every reel.

The pack is written from the FINAL narration only (plus the topic title and goal),
following the owner's instructions stored verbatim in caption_prompt.txt.

Flow:
  1. One extra, cheap Gemini text call after the script is final.
  2. Strict parsing + validation (sections, hashtags, invented numbers, no prose).
  3. On failure: retry once, then a deterministic local fallback built only from
     the narration and the topic (invents nothing).

caption.txt is written in exactly this format:

    TITLE:
    ...

    CAPTION:
    ...

    HASHTAGS:
    #... #... #ReadersMix
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

import director

ROOT = Path(__file__).resolve().parent
PROMPT_FILE = ROOT / "caption_prompt.txt"
BRAND_TAG = "#ReadersMix"
MIN_TAGS = 7
MAX_TAGS = 10

_HEADER_RE = re.compile(
    r"^\s*(?:\*\*|#{1,6}\s*)?(TITLE|CAPTION|HASHTAGS)\s*(?:\*\*)?\s*[:：]\s*(?:\*\*)?\s*(.*)$",
    re.IGNORECASE,
)
_TAG_RE = re.compile(r"#[\w\u0600-\u06FF]+", re.UNICODE)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!؟?…])\s+|\n+")

_STOPWORDS = {director.normalize_ar(w) for w in (
    "من في على إلى الى عن مع ثم أو او و ف ب ل ك هو هي هذا هذه ذلك تلك التي الذي حتى عندما إذا اذا أن ان إن لا لم لن قد كان كانت يكون تكون "
    "أيضا أيضًا فقط لكن بل كل بعض غير عند لدى كما حيث لأن لان ماذا لماذا كيف هل ما يا أي اي نحن أنت انت أنا انا هم هن فيه فيها به بها له لها "
    "يمكن يجب أكثر اكثر أقل اقل جدا جدًا بين بعد قبل خلال دون بدون نفس شيء شئ أمر امر الذين كي لكي سوف "
    "ليس ليست هنا هناك الآن الان اليوم أولئك هؤلاء مثل مثلا مثلًا عبر نحو ضد رغم بينما لذلك لهذا إذن اذن كذلك "
    "ريدرز ميكس تابع تابعنا اكتب رأيك رايك بالتعليقات التعليقات شارك الفيديو"
).split()}


def owner_prompt() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8").strip()


# ---------------------------------------------------------------------------
# Source text
# ---------------------------------------------------------------------------

def narration_of(cfg: dict[str, Any]) -> str:
    parts = []
    for sc in cfg.get("scenes") or []:
        n = str(sc.get("narr") or "").strip()
        if n:
            parts.append(n)
    if not parts:
        # Older non-scene templates (countdown, quote, ...): use their visible text.
        for key in ("narration", "script", "text"):
            if cfg.get(key):
                parts.append(str(cfg[key]).replace("\n", " "))
                break
        if isinstance(cfg.get("items"), list):
            parts.extend(str(x).strip().rstrip(".") + "." for x in cfg["items"] if str(x).strip())
        if cfg.get("summary"):
            parts.append(str(cfg["summary"]))
    return "\n".join(parts).strip()


def topic_of(cfg: dict[str, Any]) -> str:
    topic = str(cfg.get("topic") or cfg.get("title") or cfg.get("text") or "").replace("\n", " ")
    if not topic.strip():
        scenes = cfg.get("scenes") or []
        if scenes:
            topic = str(scenes[0].get("title") or "")
    return re.sub(r"\s+", " ", topic).strip()


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT_RE.split(text or "") if s.strip()]


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def parse_pack(text: str | None) -> dict[str, Any] | None:
    """Parse the owner's format. Returns {title, caption, hashtags_text, prose} or None."""
    if not text or not str(text).strip():
        return None
    raw = str(text).replace("\r\n", "\n").replace("\r", "\n").strip()
    fence = re.fullmatch(r"```[a-zA-Z]*\n(.*)\n```", raw, flags=re.DOTALL)
    if fence:
        raw = fence.group(1).strip()
    sections: dict[str, list[str]] = {}
    order: list[str] = []
    current: str | None = None
    prose = False
    for line in raw.split("\n"):
        m = _HEADER_RE.match(line)
        if m:
            name = m.group(1).upper()
            if name in sections:
                return None
            sections[name] = []
            order.append(name)
            current = name
            rest = m.group(2).strip()
            if rest:
                sections[name].append(rest)
            continue
        if current is None:
            if line.strip():
                prose = True
            continue
        sections[current].append(line.rstrip())
    if not all(k in sections for k in ("TITLE", "CAPTION", "HASHTAGS")):
        return None
    if order != ["TITLE", "CAPTION", "HASHTAGS"]:
        return None
    title = " ".join(l.strip() for l in sections["TITLE"] if l.strip()).strip()
    caption = re.sub(r"\n{3,}", "\n\n", "\n".join(sections["CAPTION"]).strip())
    tag_text = " ".join(l.strip() for l in sections["HASHTAGS"] if l.strip()).strip()
    return {"title": title, "caption": caption, "hashtags_text": tag_text, "prose": prose}


def is_pack_format(text: str | None) -> bool:
    p = parse_pack(text or "")
    return bool(p and not p["prose"])


# ---------------------------------------------------------------------------
# Hashtags
# ---------------------------------------------------------------------------

def _tag_key(tag: str) -> str:
    return director.normalize_ar(tag.lstrip("#")).replace("_", "")


def _split_tags(tag_text: str) -> list[str]:
    found = _TAG_RE.findall(tag_text or "")
    return found


def _words(text: str) -> set[str]:
    return {director.normalize_ar(w) for w in text.split()}


_WEAK_TAG_WORDS = _words(
    "كامل كاملة بالكامل كاملًا أيام يوم يومك يوميا يوميًا مساء صباحا صباحًا أولا ثانيا ثالثا "
    "تصنعه تصنع تنسى تقرأه تقرأ تقرأه تقرأ يتقرأ تحتاج يحتاج تريد يريد تجعل يجعل "
    "صغير صغيرة صغيرةً كبير كبيرة كثير كثيرة قليل قليلة أهم أكثر أغلب كل جديد جديدة "
    "تغيّر تغير يغير تبدأ يبدأ بدء أمر أمور شيء أشياء الأشياء الطريقة طريقة طرق "
    "أخير أخيرًا الآن دائما دائمًا أحيانا أحيانًا فقط جدا حقيقة فعلًا فعلا فعلاً "
    "كانت كان يصبح تصبح يصبحون يجب يمكن يستطيع تستطيع حاول حاولوا ابدأ ابدئي "
    "ابدأ اجعل اكتب اقرأ توقف توقف تابع تابعنا تابعونا اشترك شارك احفظ "
    "الناس أحد أحدًا أحدهم نفسه نفسك نفسك نفسها نفسي "
    "جيد جيدة سيء سيئة حقيقي حقيقية عملية عملي مستمر مستمرة "
    "رائج ترند تريند viral trending reels "
    "the and for with from your this that are was you how what why"
)

# Meaningful nouns (and their common inflections) used as hashtags.
# Entries: canonical=variant variant ...
_NOUN_GROUPS = """
قراءة=قراءة قراءات قرأ يقرأ تقرأ اقرأ يقرؤون قراءته قراءتك قرأته تقرأه تقرأون قراءة
كتب=كتاب كتب كتابك كتبي كتبهم كتبنا للكتب
أفكار=فكرة أفكار أفكارك أفكاره
ذاكرة=ذاكرة ذاكرتك ذاكرتي ذكريات
تلخيص=تلخيص لخص لخصه تلخيصك
عادات=عادة عادات عاداتك عاداتي عادتنا
حياة=حياة حياتك حياتي حياتنا حياته
أهداف=هدف أهداف أهدافك
وقت=وقت وقتك وقته أوقات زمن الزمني
انضباط=انضباط انضباطك
إنتاجية=إنتاجية إنتاجيتك إنجاز إنجازات
نجاح=نجاح نجاحك
فشل=فشل فشلك
مثابرة=مثابرة إصرار
حافز=حافز تحفيز دافع الحافز
تركيز=تركيز تركيزك
نوم=نوم نومك سهر
مال=مال مالك أموال مالية مالية
ادخار=ادخار ادخر توفير وفر
استثمار=استثمار استثمارات مستثمر مستثمرين
راتب=راتب راتبك
عمل=عمل عملك وظيفة عمل توظيف
أعمال=أعمال مشروع مشاريع مشروعك
ريادة_أعمال=ريادة ريادي رواد
تجارة=تجارة
ميزانية=ميزانية ميزانيتك
ديون=دين ديون ديونك
نفس=نفسية علم_النفس
قلق=قلق قلقك
خوف=خوف مخاوف
مشاعر=مشاعر مشاعرك عاطفة عواطف
سعادة=سعادة سعادتك
ثقة_بالنفس=ثقة
علاقات=علاقة علاقات علاقاتك
صداقة=صديق صداقة أصدقاء أصدقائك
أسرة=أسرة أسرتك عائلة عائلتك أم أب
طفل=طفل طفلك أطفال أطفالك أبناء
تربية=تربية
تواصل=تواصل حوار جدال
غضب=غضب استفزاز
هدوء=هدوء هدوءك
معرفة=معرفة معارف
ثقافة=ثقافة
تعلم=تعلم تعليم دراسة تعليمك
علوم=علم علوم
تفكير=تفكير تفكيرك تأمل تأملات
ذكاء=ذكاء
إبداع=إبداع
كتابة=كتابة
لغة=لغة لغات الإنجليزية عربية العربية
تقنية=تقنية تكنولوجيا تكنولوجيا برمجة
ذكاء_اصطناعي=ذكاءاصطناعي
هاتف=هاتف هاتفك جوال جوالك
إنترنت=إنترنت مواقع
صحة=صحة صحتك
رياضة=رياضة تمرين تمارين
غذاء=غذاء غذائك طعام تغذية
طبيعة=طبيعة بيئة
ماء=ماء
سفر=سفر رحلة رحلات
سياحة=سياحة
تاريخ=تاريخ حضارة
قصص=قصة قصص حكاية حكايات
فن=فن فنون
موسيقى=موسيقى
سينما=سينما أفلام فيلم
إسلام=إسلام قرآن صلاة دعاء
حب=حب
صبر=صبر
اختيار=اختيار اختيارات
قرارات=قرار قرارات قراراتك
تغيير=تغيير تطوير
مستقبل=مستقبل مستقبلك
تنظيم=تنظيم ترتيب
تخطيط=تخطيط خطة خطط
اقتصاد=اقتصاد
مجتمع=مجتمع
جمال=جمال
طبخ=طبخ وصفات
حيوانات=حيوان حيوانات
زراعة=زراعة نباتات
فضاء=فضاء فلك كواكب
طاقة=طاقة طاقتك
إرهاق=إرهاق تعب
ضغوط=ضغط ضغوط
وحدة=عزلة
صدقة=صدقة
احترام=احترام
أمان=أمان
حرية=حرية
مسؤولية=مسؤولية
مهارات=مهارة مهارات مهارتك
اختبارات=اختبار اختبارات امتحان امتحانات
دراسة=طلاب طالب مدرسة جامعة
أخطاء=خطأ أخطاء
أسرار=سر أسرار
نصائح=نصيحة نصائح
أسئلة=سؤال أسئلة
معلومات=معلومة معلومات
إشعارات=إشعار إشعارات
مهام=مهمة مهام مهامك
ملل=ملل
صراخ=صراخ
هدوء=هدوء
فوضى=فوضى
خرافات=خرافة خرافات
"""

_NO_DIRECT_VERB_TAGS = _words("قرأ يقرأ تقرأ اقرأ يقرؤون ادخر وفر لخص لخصه")

_NOUN_MAP: dict[str, str] = {}
for _line in _NOUN_GROUPS.strip().splitlines():
    _canon, _, _variants = _line.partition("=")
    for _v in (_canon + " " + _variants).split():
        _NOUN_MAP.setdefault(director.normalize_ar(_v), _canon)

# (category, keywords, curated related tags). Order breaks ties deterministically.
_CATEGORIES: list[tuple[str, str, list[str]]] = [
    ("reading", "قراءة قراءات كتاب كتب مكتبة رواية روايات مؤلف مؤلفين مطالعة قرأ يقرأ تقرأ اقرأ قرأته تقرأه قراءته قراءتك "
                "reading read book books library",
     ["#قراءة", "#كتب", "#تطوير_الذات", "#معرفة", "#ثقافة", "#عشاق_الكتب"]),
    ("habits", "عادة عادات عاداتك انضباط إنتاجية إنتاجيتك روتين أهداف هدف هدوء توقيت "
               "habit habits productivity discipline routine goals",
     ["#عادات", "#تطوير_الذات", "#إنتاجية", "#نجاح", "#انضباط", "#تغيير_إيجابي"]),
    ("morning", "صباح صباحية صباحك استيقظ صحو morning",
     ["#روتين_صباحي", "#عادات", "#تنظيم_الوقت", "#إنتاجية", "#تطوير_الذات"]),
    ("success", "نجاح فشل مثابرة حافز تحفيز إنجاز طموح أمل "
                "success failure motivation ambition",
     ["#نجاح", "#تحفيز", "#تطوير_الذات", "#مثابرة", "#طموح", "#إلهام"]),
    ("money", "مال مالك أموال مالية ادخار ادخر توفير استثمار استثمارات راتب راتبك ميزانية ديون اقتصاد تجارة أعمال ريادة "
              "money saving savings finance financial investment business budget",
     ["#مال", "#ادخار", "#استثمار", "#ريادة_أعمال", "#إدارة_المال", "#ثقافة_مالية"]),
    ("psychology", "نفس نفسية نفسك قلق خوف اكتئاب مشاعر عاطفة عواطف سعادة ثقة حزن توتر استفزك يستفزك استفزّك غضب أعصابك "
                   "psychology anxiety emotions stress happiness mindset",
     ["#علم_النفس", "#وعي", "#صحة_نفسية", "#ذكاء_عاطفي", "#تطوير_الذات", "#راحة_نفسية"]),
    ("focus", "تركيز تركيزك تشتت إشعارات مهام سهر نسيان ذاكرة ذاكرتك تنسى "
              "focus concentration memory distraction",
     ["#تركيز", "#إدارة_الوقت", "#إنتاجية", "#تطوير_الذات", "#عادات", "#وعي"]),
    ("time", "وقت وقتك زمن وقتك time punctuality",
     ["#إدارة_الوقت", "#تنظيم_الوقت", "#إنتاجية", "#تطوير_الذات", "#عادات", "#حياة"]),
    ("relationships", "علاقة علاقات صداقة صديق أصدقاء أسرة أسرتك عائلة تواصل حب زواج جدال "
                      "relationship relationships friendship family communication love",
     ["#علاقات", "#تواصل", "#ذكاء_عاطفي", "#حياة", "#وعي", "#الأسرة"]),
    ("health", "صحة صحتك رياضة غذاء تغذية نوم نومك جسم تمرين "
               "health fitness sleep nutrition exercise",
     ["#صحة", "#حياة_صحية", "#رياضة", "#نمط_حياة", "#عناية_بالنفس", "#وعي"]),
    ("learning", "تعلم تعليم دراسة علم علوم معرفة لغة طلاب دراسة "
                 "learning learn education study science knowledge",
     ["#تعلم", "#تعليم", "#معرفة", "#ثقافة", "#تطوير_الذات", "#مهارات"]),
    ("technology", "تقنية تكنولوجيا برمجة ذكاءاصطناعي إنترنت هاتف هاتفك تطبيقات "
                   "technology tech programming coding ai internet phone software",
     ["#تقنية", "#تكنولوجيا", "#ذكاء_اصطناعي", "#عالم_رقمي", "#معرفة", "#تعلم"]),
    ("history", "تاريخ قصة قصص حكاية حضارة أحداث "
                "history story stories culture",
     ["#تاريخ", "#قصص", "#ثقافة", "#معرفة", "#حكايات", "#عبر"]),
    ("nature", "طبيعة بيئة سفر رحلة رحلات فضاء حيوانات زراعة "
               "nature environment travel space animals",
     ["#طبيعة", "#بيئة", "#استكشاف", "#معرفة", "#ثقافة", "#عالم"]),
    ("food", "طبخ طبخات وصفة وصفات طعام أكل "
             "food cooking recipe recipes",
     ["#طبخ", "#وصفات", "#طعام", "#مطبخ", "#تغذية", "#حياة"]),
]

_GENERIC_TAGS = [
    "#تحفيز", "#محتوى_عربي", "#ريلز", "#تطوير_الذات", "#معرفة",
    "#أفكار", "#ثقافة", "#إلهام", "#ريدرز_ميكس",
]


def _strip_diacritics(word: str) -> str:
    return re.sub(r"[\u064B-\u0652\u0640]", "", word)


def _word_forms(word: str) -> list[str]:
    """The normalized word followed by forms without attached Arabic prefixes."""
    n = director.normalize_ar(word)
    forms = [n]
    for prefix in ("وال", "بال", "كال", "فال", "لل", "ال", "و", "ف", "ب", "ل", "ك"):
        p = director.normalize_ar(prefix)
        if n.startswith(p) and len(n) - len(p) >= 3:
            # Only strip bare و/ف/ب/ل/ك when what remains is a known noun; callers check.
            rest = n[len(p):]
            if rest not in forms:
                forms.append(rest)
            if rest.startswith("ال") and len(rest) > 4:
                forms.append(rest[2:])
    return forms


def _noun_of(word: str, allow_verb_forms: bool = False) -> str | None:
    n = director.normalize_ar(word)
    if not n:
        return None
    for i, form in enumerate(_word_forms(word)):
        if form in _NOUN_MAP:
            canon = _NOUN_MAP[form]
            if not allow_verb_forms and (form in _NO_DIRECT_VERB_TAGS):
                # Map known reading verbs to their noun only through category tags.
                return None
            return canon
    return None


def _is_weak_tag_word(word: str) -> bool:
    n = director.normalize_ar(word)
    if not n or len(n) < 3:
        return True
    if n in _STOPWORDS or n in _WEAK_TAG_WORDS:
        return True
    for form in _word_forms(word)[1:]:
        if n.startswith(("ال", "وال", "بال", "فال", "كال")) and (form in _WEAK_TAG_WORDS or form in _STOPWORDS):
            return True
    return False


def _arabic_words(text: str) -> list[str]:
    return re.findall(r"[\u0621-\u0652\u0671]+", text or "")


def _content_words(text: str) -> list[str]:
    """Known meaningful nouns only; verbs, adjectives, weak words and pronoun forms are dropped
    or mapped to the base noun."""
    words: list[str] = []
    for w in _arabic_words(text):
        noun = _noun_of(w)
        if noun and noun != "نفس" and not _is_weak_tag_word(noun):
            words.append(noun)
    return words


def _tag_is_weak(tag: str) -> bool:
    """True if any part of a locally derived hashtag is a weak word or a known verb."""
    parts = [p for p in tag.lstrip("#").split("_") if p]
    if not parts:
        return True
    for p in parts:
        n = director.normalize_ar(p)
        if n in _WEAK_TAG_WORDS or n in _NO_DIRECT_VERB_TAGS:
            return True
        if n in _STOPWORDS and n not in _NOUN_MAP:
            return True
    return False


def _keyword_set(text: str) -> set[str]:
    result: set[str] = set()
    for w in _arabic_words(text):
        result.update(_word_forms(w))
    for w in re.findall(r"[A-Za-z]+", text or ""):
        result.add(w.lower())
    return result


def categories_for(topic: str, narration: str) -> list[str]:
    """Categories whose keywords occur in the topic or narration, strongest first."""
    topic_words = _keyword_set(topic)
    narr_words = _keyword_set(narration)
    scored: list[tuple[int, int, str]] = []
    for idx, (name, keywords, _tags) in enumerate(_CATEGORIES):
        keys = {director.normalize_ar(k) for k in keywords.split()}
        score = 3 * len(keys & topic_words) + len(keys & narr_words)
        if score:
            scored.append((-score, idx, name))
    scored.sort()
    # Keep the strongest categories so unrelated secondary topics do not take over.
    if not scored:
        return []
    top = -scored[0][0]
    return [name for neg, _, name in scored[:2] if -neg * 3 >= top]


def category_hashtags(topic: str, narration: str) -> list[str]:
    names = categories_for(topic, narration)
    pools = [next(tags for n, _kw, tags in _CATEGORIES if n == name) for name in names]
    out: list[str] = []
    if pools:
        out.extend(pools[0])
        for pool in pools[1:]:
            # Insert a couple of tags from the secondary category after the first ones.
            out[3:3] = pool[:2]
            out.extend(pool[2:])
    return out


def derived_hashtags(topic: str, narration: str) -> list[str]:
    """Meaningful nouns from the topic and narration, then related curated tags."""
    topic = _safe_topic(topic, narration)
    topic_words = _content_words(topic)
    freq: dict[str, int] = {}
    order: list[str] = []
    for w in _content_words(narration):
        n = director.normalize_ar(w)
        if n not in freq:
            order.append(w)
        freq[n] = freq.get(n, 0) + 1
    ranked = sorted(order, key=lambda w: -freq[director.normalize_ar(w)])

    specific: list[str] = []
    for w in topic_words + ranked:
        tag = "#" + w
        if _tag_is_weak(tag) or not _numbers_ok(w.replace("_", " "), narration or ""):
            continue
        if w in ("نفس",):
            continue
        specific.append(tag)

    candidates = specific[:3] + category_hashtags(topic, narration) + specific[3:] + _GENERIC_TAGS
    out: list[str] = []
    seen: set[str] = set()
    for tag in candidates:
        if _tag_is_weak(tag):
            continue
        k = _tag_key(tag)
        if k not in seen and _numbers_ok(tag.lstrip("#").replace("_", " "), narration or ""):
            seen.add(k)
            out.append(tag)
    return out


def _clean_topic_spacing(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    text = re.sub(r"\s+([،,.؟?!:؛])", r"\1", text)
    return text.strip(" ،,;؛:-–—…!?؟.")


def _safe_topic(topic: str, narration: str) -> str:
    """Remove topic quantities that are not supported by the final narration."""
    topic = re.sub(r"\s+", " ", (topic or "")).strip()
    narration = narration or ""
    if not topic or _numbers_ok(topic, narration):
        return topic
    words = topic.split()
    kept: list[str] = []
    for w in words:
        bare = _strip_diacritics(w).strip("،,.؟?!:؛()[]«»\"'“”")
        has_numeric = any(ch.isnumeric() or ch in "%٪‰$€£" for ch in director._canonical_text(bare))
        written = False
        if bare:
            core = director._canonical_text(bare)
            written = any(
                director._lookup_quantity_word(part) is not None
                for part in re.findall(r"[^\W\d_]+", core)
            )
        if (has_numeric or written) and not _numbers_ok(bare, narration):
            continue
        kept.append(w)
    cleaned = _clean_topic_spacing(" ".join(kept))
    if cleaned and topic.endswith(("؟", "?")):
        cleaned += "؟"
    while cleaned and not _numbers_ok(cleaned, narration):
        # Context-dependent quantities (e.g. a retained number next to a different unit).
        parts = cleaned.split()
        idx = next(
            (i for i, w in enumerate(parts)
             if any(ch.isnumeric() for ch in w)
             or any(director._lookup_quantity_word(p) is not None
                    for p in re.findall(r"[^\W\d_]+", director._canonical_text(w)))
             or any(ch in "%٪$€£" for ch in w)),
            None,
        )
        if idx is None:
            return ""
        parts.pop(idx)
        cleaned = _clean_topic_spacing(" ".join(parts))
    if not cleaned or all(director.normalize_ar(w) in _STOPWORDS for w in cleaned.split()):
        return ""
    # A leading counted noun often becomes more natural with the definite article:
    # "3 خرافات عن النجاح" -> "الخرافات عن النجاح".
    first = cleaned.split()[0]
    if words and first != words[0] and director.normalize_ar(first) in _PLURAL_WORDS:
        parts = cleaned.split()
        if len(parts) >= 2 and parts[1] in ("عن", "في", "نحو", "من", "إلى", "حول", "على", "مع"):
            parts[0] = "ال" + first
            # "الخرافات عن النجاح" -> natural construct "خرافات النجاح"
            if director.normalize_ar(first) == director.normalize_ar("خرافات") and parts[1] == "عن" and len(parts) > 2:
                parts = [first] + parts[2:]
            cleaned = " ".join(parts)
    return cleaned


_PLURAL_WORDS = _words(
    "عادات خطوات خرافات أعداء أسرار أسباب أخطاء أفكار كتب طرق أشياء ناس أشخاص "
    "نصائح حقائق قواعد مبادئ قصص أطفال نساء رجال أموال مشاكل مشكلات "
    "دروس مهارات أهداف قرارات علامات إشارات فوائد أضرار مخاطر أنواع أساليب "
    "قصص حكايات أقوال حكم أعمال عقول قلوب أحلام تحديات مشاكل"
)


def _is_plural_topic(topic: str) -> bool:
    words = _arabic_words(topic)
    for w in words[:3]:
        for form in _word_forms(w)[:2]:
            if form in _PLURAL_WORDS:
                return True
        n = director.normalize_ar(w)
        if n in _STOPWORDS or any(ch.isdigit() for ch in w):
            continue
        if n.endswith(("ات", "ون", "ين")) and len(n) > 3:
            return True
    return False


def _is_sentence_topic(topic: str) -> bool:
    return len(topic.split()) >= 7 or bool(re.search(r"[،,.؛]", topic)) or bool(
        re.search(r"\s(?:لا|لكن|لكنه|هو|هي|من)\s", " " + topic + " ") and len(topic.split()) >= 4
    )


def normalize_hashtags(tags: list[str], fillers: list[str] | None = None) -> list[str]:
    """Dedupe, keep only valid #tags, ensure #ReadersMix, and aim for 7..10 tags."""
    out: list[str] = []
    seen: set[str] = set()
    brand_key = _tag_key(BRAND_TAG)
    for t in tags:
        t = (t or "").strip().strip("،,.؛;")
        if not t:
            continue
        if not t.startswith("#"):
            t = "#" + t
        t = t.replace(" ", "_")
        if not _TAG_RE.fullmatch(t):
            continue
        k = _tag_key(t)
        if not k or k in seen:
            continue
        seen.add(k)
        out.append(BRAND_TAG if k == brand_key else t)
    if brand_key not in seen:
        out.append(BRAND_TAG)
        seen.add(brand_key)
    for f in fillers or []:
        if len(out) >= MIN_TAGS:
            break
        f = f if f.startswith("#") else "#" + f
        k = _tag_key(f)
        if k and k not in seen and _TAG_RE.fullmatch(f):
            seen.add(k)
            out.append(f)
    if len(out) > MAX_TAGS:
        out = [t for t in out if t != BRAND_TAG][: MAX_TAGS - 1] + [BRAND_TAG]
    return out


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def _numbers_ok(text: str, source: str) -> bool:
    try:
        return director.quantities_supported(text, source)
    except Exception:
        return not re.search(r"\d", text or "")


def _title_key(t: str) -> str:
    return re.sub(r"\W+", "", director.normalize_ar(t or ""))


def validate_pack(parsed: dict[str, Any] | None, narration: str, topic: str = "",
                  recent_titles: list[str] | None = None) -> tuple[dict[str, Any] | None, list[str]]:
    errors: list[str] = []
    if not parsed:
        return None, ["missing sections"]
    if parsed.get("prose"):
        errors.append("prose outside sections")
    title = parsed["title"].strip().strip('"“”«»').strip()
    caption = parsed["caption"].strip()
    if not title:
        errors.append("empty title")
    if not caption:
        errors.append("empty caption")
    if len(title) > 120:
        errors.append("title too long")
    tag_text = parsed.get("hashtags_text", "")
    raw_tags = _split_tags(tag_text)
    if not raw_tags:
        errors.append("no hashtags")
    if _TAG_RE.sub("", tag_text).strip():
        errors.append("non-hashtag text in HASHTAGS")
    source = narration or ""
    if not _numbers_ok(title, source):
        errors.append("unsupported number in title")
    if not _numbers_ok(caption, source):
        errors.append("unsupported number in caption")
    good_tags = [t for t in raw_tags if _numbers_ok(t.replace("_", " "), source)]
    tags = normalize_hashtags(good_tags, derived_hashtags(topic, narration))
    if len(tags) < MIN_TAGS:
        errors.append("fewer than 7 hashtags")
    if recent_titles and _title_key(title) in {_title_key(t) for t in recent_titles}:
        errors.append("title repeats a recent video")
    if errors:
        return None, errors
    return {"title": title, "caption": caption, "hashtags": tags}, []


def format_pack(pack: dict[str, Any]) -> str:
    return (
        "TITLE:\n" + pack["title"].strip() + "\n\n"
        "CAPTION:\n" + pack["caption"].strip() + "\n\n"
        "HASHTAGS:\n" + " ".join(pack["hashtags"]) + "\n"
    )


# ---------------------------------------------------------------------------
# Deterministic fallback (only topic + narration sentences)
# ---------------------------------------------------------------------------

def fallback_pack(topic: str, narration: str, recent_titles: list[str] | None = None) -> dict[str, Any]:
    narration = narration or ""
    source = narration
    original_topic = re.sub(r"\s+", " ", (topic or "")).strip()
    topic = _safe_topic(original_topic, narration)
    topic = topic.strip().rstrip("؟?!.: ")
    question_topic = bool(re.match(r"^(كيف|لماذا|هل|ماذا|متى|أين|اين|ما|من أين)\b", topic))
    if question_topic:
        topic += "؟"
    sents = [s for s in _sentences(narration) if _numbers_ok(s.replace("_", " "), source)]
    body = [s for s in sents if not re.search(r"ريدرز\s*ميكس|readers\s*mix", s, flags=re.IGNORECASE)] or sents
    seed = int(hashlib.sha256((topic + "\n" + narration).encode("utf-8")).hexdigest(), 16)
    if topic:
        if question_topic:
            title_options = [
                f"{topic}",
                f"{topic} لنتأمل الإجابة معًا",
                f"سؤال يستحق التأمل: {topic}",
            ]
        elif len(topic) > 80:
            title_options = [topic]
        elif _is_sentence_topic(topic):
            title_options = [
                f"{topic}",
                f"تأمل معي: {topic}",
                f"فكرة تستحق التوقف: {topic}",
            ]
        elif re.search(r"(?:^|\s)(?:عن|في|حول)(?:\s|$)", topic):
            title_options = [
                f"{topic}",
                f"{topic}… ما رأيك؟",
                f"{topic}: أفكار للنقاش",
            ]
        elif _is_plural_topic(topic):
            title_options = [
                f"{topic}",
                f"لنتحدث عن {topic}",
                f"ما رأيك في {topic}؟",
            ]
        else:
            title_options = [
                f"{topic}",
                f"لنتحدث عن {topic}",
                f"نظرة أقرب إلى {topic}",
            ]
    else:
        title_options = [body[0] if body else "فكرة تستحق التأمل"]
        if len(body) > 1:
            title_options.append(body[1])

    def safe(text: str) -> bool:
        return bool(text) and _numbers_ok(text.replace("_", " "), source)

    title_options = [t for t in title_options if safe(t)] or ["فكرة تستحق التأمل"]
    recent = {_title_key(t) for t in (recent_titles or [])}
    title = title_options[seed % len(title_options)]
    for i in range(len(title_options)):
        cand = title_options[(seed + i) % len(title_options)]
        if _title_key(cand) not in recent:
            title = cand
            break

    openers: list[str] = []
    if topic:
        if question_topic:
            openers.append(f"{topic}")
        elif _is_sentence_topic(topic) or len(topic) > 80:
            openers.append(f"هل تتفق مع هذه الفكرة: «{topic}»؟")
        elif re.search(r"(?:^|\s)(?:عن|في|حول)(?:\s|$)", topic):
            openers.append(f"{topic}… هل سبق أن فكرت في ذلك؟")
            openers.append(f"هل سمعت من قبل بشيء مثل «{topic}»؟")
        else:
            openers.append(f"ما أول ما يخطر ببالك عندما تسمع عن {topic}؟")
            openers.append(f"هل سبق أن فكرت في {topic}؟")
    if body:
        openers.insert(0, body[0])
    openers = [o for o in openers if safe(o)]
    opener = openers[seed % len(openers)] if openers else "هل سبق أن فكرت في هذا الموضوع؟"
    value_sents = [s for s in body if s != opener][:2]
    value = " ".join(value_sents).strip()
    closers = [
        "ما رأيك أنت؟ شاركنا في التعليقات.",
        "وأنت، ما تجربتك مع هذا الموضوع؟",
        "أي فكرة مما سبق لفتت انتباهك أكثر؟",
    ]
    closer = closers[(seed // 7) % len(closers)]
    caption = "\n\n".join(p for p in (opener, value, closer) if p)
    if not safe(caption):
        caption = "\n\n".join(body[:2] + ["ما رأيك أنت؟"])
    if not safe(caption):
        caption = opener if safe(opener) else "ما رأيك أنت؟"
    if not safe(title):
        title = "فكرة تستحق التأمل"
    tags = normalize_hashtags(derived_hashtags(topic, narration)[:MIN_TAGS - 1])
    if len(tags) < MIN_TAGS:
        tags = normalize_hashtags(tags, derived_hashtags(topic, narration) + _GENERIC_TAGS)
    tags = [t for t in tags if safe(t.lstrip("#"))]
    if len(tags) < MIN_TAGS:
        tags = normalize_hashtags(tags, _GENERIC_TAGS)
    return {"title": title, "caption": caption, "hashtags": tags}


# ---------------------------------------------------------------------------
# History (variety across videos)
# ---------------------------------------------------------------------------

def _history_paths(extra: Path | None = None) -> list[Path]:
    paths = []
    env = os.environ.get("RMR_CAPTION_HISTORY")
    if env:
        paths.append(Path(env))
    if extra:
        paths.append(Path(extra))
    return paths


def _recent_titles_from_releases(limit: int) -> list[str]:
    """Best effort: publish titles of recent job releases (release notes = caption.txt)."""
    if os.environ.get("RMR_CAPTION_NO_RELEASE_HISTORY") == "1":
        return []
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        return []
    try:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{repo}/releases?per_page={min(max(limit, 1), 30)}",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            releases = json.loads(resp.read().decode("utf-8"))
        titles = []
        for rel in releases:
            if not str(rel.get("tag_name", "")).startswith("job-"):
                continue
            p = parse_pack(rel.get("body") or "")
            if p and p["title"]:
                titles.append(p["title"])
        return list(reversed(titles))
    except Exception:
        return []


def load_recent_titles(extra: Path | None = None, limit: int = 30) -> list[str]:
    titles: list[str] = []
    for p in _history_paths(extra):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            items = data.get("titles", []) if isinstance(data, dict) else data
            for t in items:
                if isinstance(t, str) and t not in titles:
                    titles.append(t)
        except Exception:
            continue
    for t in _recent_titles_from_releases(limit):
        if t not in titles:
            titles.append(t)
    return titles[-limit:]


def save_recent_title(title: str, extra: Path | None = None, limit: int = 50) -> None:
    for p in _history_paths(extra):
        try:
            titles: list[str] = []
            if p.exists():
                data = json.loads(p.read_text(encoding="utf-8"))
                titles = list(data.get("titles", []))
            titles.append(title)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"titles": titles[-limit:]}, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Gemini call (plain text, not JSON mode)
# ---------------------------------------------------------------------------

def build_messages(topic: str, goal: str, narration: str, recent_titles: list[str] | None = None,
                   retry_errors: list[str] | None = None) -> list[dict[str, str]]:
    user = ["موضوع الفيديو: " + (topic or "(غير محدد)")]
    if goal:
        user.append("هدف الفيديو: " + goal)
    user.append("نص الفيديو (التعليق الصوتي النهائي):\n" + narration)
    if recent_titles:
        user.append("عناوين استُخدمت في فيديوهات سابقة (لا تكررها):\n- " + "\n- ".join(recent_titles[-15:]))
    if retry_errors:
        user.append(
            "المحاولة السابقة لم تطابق الصيغة المطلوبة (" + "; ".join(retry_errors) + "). "
            "أعد الكتابة بالصيغة المطلوبة فقط: TITLE: ثم CAPTION: ثم HASHTAGS:، ومن 7 إلى 10 هاشتاغات تشمل #ReadersMix، "
            "ولا تذكر أي رقم غير موجود في نص الفيديو."
        )
    return [
        {"role": "system", "content": owner_prompt()},
        {"role": "user", "content": "\n\n".join(user)},
    ]


def _gemini_text_call(messages: list[dict[str, str]], timeout: int = 30) -> str:
    import writer

    key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY not set")
    model = writer._normalize_gemini_model(os.environ.get("RMR_CAPTION_MODEL") or "") or writer.GEMINI_DEFAULT_MODELS[0]
    system_text = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = [{"role": "user", "parts": [{"text": m["content"]}]} for m in messages if m["role"] != "system"]
    payload = {
        "contents": contents,
        "systemInstruction": {"parts": [{"text": system_text}]},
        "generationConfig": {"temperature": 0.9, "responseMimeType": "text/plain", "maxOutputTokens": 1024},
    }
    url = f"{writer.GEMINI_API_BASE}/models/{model}:generateContent"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=writer._gemini_headers(key), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(writer._mask_secret(f"HTTP {e.code}", key)) from e
    parts = body["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts)


def default_llm_call() -> Callable[[list[dict[str, str]]], str] | None:
    if os.environ.get("RMR_CAPTION_OFFLINE") == "1":
        return None
    if (os.environ.get("GEMINI_API_KEY") or "").strip():
        return _gemini_text_call
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_pack(cfg: dict[str, Any], llm_call: Callable[[list[dict[str, str]]], str] | None = None,
                  recent_titles: list[str] | None = None, use_default_llm: bool = True) -> dict[str, Any]:
    narration = narration_of(cfg)
    topic = topic_of(cfg)
    goal = str(cfg.get("inferred_goal") or "").strip()
    if llm_call is None and use_default_llm:
        llm_call = default_llm_call()
    attempts: list[dict[str, Any]] = []
    errors: list[str] = []
    if llm_call is not None and narration:
        for attempt in range(2):  # first try + one retry
            t0 = time.time()
            try:
                raw = llm_call(build_messages(topic, goal, narration, recent_titles, errors if attempt else None))
            except Exception as e:
                attempts.append({"attempt": attempt + 1, "error": ("call failed: " + str(e))[:200]})
                errors = ["call failed"]
                continue
            pack, errs = validate_pack(parse_pack(raw), narration, topic, recent_titles)
            attempts.append({"attempt": attempt + 1, "errors": errs, "seconds": round(time.time() - t0, 2)})
            if pack:
                pack.update({"source": "gemini", "attempts": attempts})
                return pack
            errors = errs
    pack = fallback_pack(topic, narration, recent_titles)
    pack.update({"source": "fallback", "attempts": attempts})
    return pack


def write_pack_for_config(cfg: dict[str, Any], caption_path: Path, history_path: Path | None = None,
                          llm_call: Callable[[list[dict[str, str]]], str] | None = None) -> dict[str, Any]:
    """Generate the pack, write caption.txt and publish.json next to it. Never raises."""
    caption_path = Path(caption_path)
    try:
        recent = load_recent_titles(history_path)
        pack = generate_pack(cfg, llm_call=llm_call, recent_titles=recent)
    except Exception as e:
        pack = fallback_pack(topic_of(cfg), narration_of(cfg))
        pack.update({"source": "fallback", "attempts": [{"error": str(e)[:200]}]})
    text = format_pack(pack)
    caption_path.write_text(text, encoding="utf-8")
    publish = {
        "publish_title": pack["title"],
        "publish_caption": pack["caption"],
        "publish_hashtags": pack["hashtags"],
        "publish_pack": text,
        "publish_source": pack.get("source", ""),
    }
    try:
        (caption_path.parent / "publish.json").write_text(
            json.dumps(publish, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    save_recent_title(pack["title"], history_path)
    return publish
