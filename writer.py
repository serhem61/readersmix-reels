#!/usr/bin/env python3
"""Readers Mix Reels — AI Script & Config Writer (free LLM backends).

Generates a complete, validated engine v3 ("pro" template) JSON config and a
human-readable Arabic script directly from a topic title.

Provider priority (all have free tiers with no credit card required):
  1. Google Gemini API  (env: GEMINI_API_KEY) — primary recommended free provider
  2. Groq API           (env: GROQ_API_KEY)   — fast free tier fallback
  3. Custom OpenAI-compatible API (env: LLM_API_KEY + optional LLM_API_URL, LLM_MODEL)

Note: GitHub Models (models.github.ai) was officially retired on July 30, 2026
(https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models).
If no LLM key is configured or all providers fail, this script exits non-zero
with a clear Arabic error message (it never silently fabricates a generic script).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

import director
import scene_engine
import styles
import validate

VALID_TRANSITIONS = ["cut", "zoom_blur", "zoom_punch", "whip_left", "whip_right", "flash", "light_leak", "fade_color", "mask_wipe", "glitch"]
VALID_MUSIC = {"cinematic", "upbeat", "tension", "ambient", "lofi", "pad", "off", "none", "auto"}

GOAL_LABELS_AR = {
    "auto": "تلقائي (يحدّده المحرك حسب العنوان)",
    "tips": "نصائح عملية وخطوات",
    "educational": "شرح وتعليم (لماذا / كيف)",
    "motivational": "تحفيزي وإلهامي",
    "story": "قصة وعبرة",
    "myth": "خرافة مقابل حقيقة",
    "comparison": "مقارنة بين أسلوبين",
    "book": "ملخص كتاب أو فكرة كتاب",
}

SCENE_TYPE_LABELS_AR = {
    "hook": "الافتتاحية (Hook)",
    "image": "مشهد بصري (Image)",
    "stat": "رقم بارز (Stat)",
    "compare": "مقارنة (Compare)",
    "checklist": "ملخص نقاط (Checklist)",
    "quote": "اقتباس (Quote)",
    "icon": "فكرة وأيقونة (Icon)",
    "cta": "الخاتمة (CTA)",
}

DURATION_SPEC = {
    "short": {
        "label_ar": "قصير (~25 ثانية)",
        "scenes_min": 4,
        "scenes_max": 5,
        "words_min": 42,
        "words_max": 68,
        "target_sec": "22 إلى 28 ثانية",
        "target_sec_num": 25,
    },
    "medium": {
        "label_ar": "متوسط (~40 ثانية)",
        "scenes_min": 5,
        "scenes_max": 7,
        "words_min": 62,
        "words_max": 105,
        "target_sec": "35 إلى 45 ثانية",
        "target_sec_num": 40,
    },
    "long": {
        "label_ar": "طويل (~60 ثانية)",
        "scenes_min": 6,
        "scenes_max": 8,
        "words_min": 100,
        "words_max": 150,
        "target_sec": "55 إلى 70 ثانية",
        "target_sec_num": 60,
    },
}


def normalize_duration(raw: str) -> str:
    """Map app/workflow duration labels onto short/medium/long."""
    s = str(raw or "medium").strip().lower()
    aliases = {
        "short": "short", "قصير": "short", "25": "short", "30": "short",
        "medium": "medium", "متوسط": "medium", "40": "medium", "45": "medium",
        "long": "long", "طويل": "long", "60": "long", "90": "long",
    }
    if s in aliases:
        return aliases[s]
    try:
        sec = float(s)
    except ValueError:
        return "medium"
    if sec <= 32:
        return "short"
    if sec <= 50:
        return "medium"
    return "long"

SYSTEM_PROMPT = """أنت كاتب ومخرج ريلز تعليمي فيروسي (بأسلوب 2026 السريع والاحترافي) لقناة Readers Mix (@readersmix | readersmix.com).
مهمتك: استلام عنوان موضوع بالعربية (ومعلومات اختيارية عن الهدف والمدة) ثم إنتاج ملف إعداد JSON كامل وصالح لمحرك Readers Mix Reels (قالب pro).

قواعد إبداعية وتحريرية صارمة لرفع الاحتفاظ بالمشاهد:
1. افهم هدف الموضوع أولًا: استنتج نوع المحتوى الأنسب للعنوان (نصائح عملية / شرح لماذا أو كيف / خرافة وحقيقة / تحفيز وإلهام / مقارنة / قصة وعبرة / ملخص كتاب) إلا إذا حدّد المستخدم هدفًا معينًا، وسجّله في حقل "inferred_goal" بالعربية.
2. الافتتاحية (hook — أول 1.5 ثانية) هي أهم جزء:
   - ابدأ مباشرة بفجوة فضول أو سؤال صادم أو ادعاء جريء يخطف الانتباه من أول كلمة (ممنوع المقدمات المملة مثل «مرحبًا» أو «هل تساءلت يومًا»).
   - "title" في الـ hook يكون جملة واحدة ضخمة وخاطفة (3 إلى 5 كلمات فقط، بحد أقصى 32 حرفًا)، بدون حشو في "subtitle" (اتركه فارغًا أو 3 كلمات قصوى).
   - "narr" في الـ hook جملة قصيرة سريعة (6 إلى 11 كلمة).
3. فكرة واحدة واضحة لكل مشهد وإيقاع سريع:
   - نوّع المشاهد بين: "hook", "image", "stat", "compare", "checklist", "quote", "icon", "cta".
   - لا تكرّر نفس نوع المشهد مرتين متتاليتين.
   - في "checklist" ضع 3 نقاط قصيرة وخاطفة (3 إلى 5 كلمات لكل نقطة) تُكشف تباعًا مع الصوت.
   - في "compare" قارن خطأ شائعًا بصواب واضح بجمل قصيرة جدًا (3 إلى 6 كلمات لكل بطاقة).
   - في "stat" اختر رقمًا عمليًا حقيقيًا غير مختلق (مثل: 3 إشارات، 5 ثوانٍ، قاعدة 1%).
   - في "cta" (المشهد الأخير دائمًا): اجعل التعليق الصوتي ("narr") قصيرًا وخاطفًا جدًا (4 إلى 7 كلمات فقط، لكي لا تتجاوز الخاتمة 2.5 إلى 3 ثوانٍ!) مثل: «تابع ريدرز ميكس واكتب رأيك بالتعليقات!».
4. اللغة والأسلوب الصوتي:
   - عربية فصحى معاصرة منطوقة بطبيعية وحيوية، جمل قصيرة رشيقة تصلح للإلقاء الصوتي الحماسي (بلا جمل إنشائية طويلة وبلا أسلوب نشرات الأخبار).
   - "title" على الشاشة: 3 إلى 6 كلمات (حد أقصى 38 حرفًا).
   - "highlight": كلمة أو كلمتان موجودتان حرفيًا داخل "title".
   - "narr": جملة واحدة مشدودة لكل مشهد (10 إلى 18 كلمة للمشهد العادي، و4 إلى 7 كلمات للخاتمة).
5. الأمانة العلمية والتاريخية (قاعدة لا تُكسر):
   - يُمنع تمامًا اختراع إحصاءات أو نسب مئوية أو دراسات وهمية أو أرقام غير مؤكدة.
   - يُمنع تمامًا اختراع اقتباسات ونسبتها لشخصيات حقيقية. في مشهد "quote" استخدم فقط حكمة أصلية وانسبها لـ "Readers Mix" أو حكمة مشهورة ومؤكدة فعلًا.
6. لكل مشهد أرسل image_query وimage_query_alt بالإنجليزية. الأول اسم المكان أو الموضوع الحقيقي ومعلم المشهد، والثاني اسم مختصر يصلح لبحث الصور. لا تضف أوصاف الإضاءة أو شخصيات مجازية.
   - أرسل في الجذر factual=true للموضوع الواقعي أو التاريخي أو السياحي وplace_query بالاسم الإنجليزي الدقيق للموقع وحده دون البلد، وregion_query باسم الإقليم أو المحافظة المحيطة وcountry_query باسم الدولة بالإنجليزية. اتركهما فارغين إن لم يكن الموضوع جغرافيا.
   - استخدم نوع image للمناظر، ولا تستعمل stat بلا كمية. لا تضف شخصية في animation ما لم يذكرها السرد صراحة. راجع قبل الإرسال أسماء الأماكن والأودية والمعالم والكلمات التي لا تلائم سياقها.
7. "transition": اختر لكل مشهد (عدا الأول) انتقالًا من: "cut", "zoom_blur", "whip_left", "whip_right", "flash", "light_leak".
8. أضف أيضًا في الجذر:
   - "title": عنوان الريلز النهائي القصير بالعربية.
   - "inferred_goal": الهدف المستنتج للموضوع (عبارة عربية قصيرة).
   - "emoji": إيموجي واحد مناسب.
   - "summary": سطر أو سطران لوصف المنشور بالعربية.
   - "question": سؤال تفاعلي قصير للتعليقات.
   - "hashtags": قائمة 5 إلى 7 وسوم عربية مناسبة تتضمن "#ReadersMix" و"#ريدرز_ميكس".
   - "pack": إحدى القيم ("mind", "discipline", "money") حسب طبيعة الموضوع.
   - "motif" لكل مشهد: اختر رمزًا بصريًا يطابق فكرة المشهد من هذه القائمة فقط: brain, memory, book, clock, money, heart, chip, chart, target, lightbulb, eye, moon, sun, key, lock, ladder, mountain, path, hourglass, calendar, pen, speech, people, scale, flame, leaf, globe, rocket, shield, puzzle, headphones, microphone, star, compass, battery, checklist.
   - "graphic" اختياري لكل مشهد من: motif, counter, ring, bars, timeline, checklist, versus.
   - "storyboard": قائمة نبضات بصرية متصلة (كل نبضة 2 إلى 3 ثوانٍ) تصف الإخراج البصري لكل جملة بدون بطاقات متكررة. كل عنصر يحتوي على:
     * "scene_index": رقم المشهد (0..N-1)
     * "text_span": الجزء المنطوق من narr الذي تمثله النبضة
     * "headline": عبارة عربية قصيرة (2-5 كلمات) تظهر بتايبوغرافي حركي
     * "metaphor": استعارة بصرية متحركة من القائمة: brain, neurons, clock_hourglass, lens_target, vault_lock, knot_untangle, book_open, lightbulb, gears, seed_tree, mountain_flag, road_fork, ladder_stairs, scale_balance, heart_pulse, chain_break, battery_charge, shield, magnet, compass, rocket, maze_solved, bridge, puzzle_join, dialogue_bubbles, crowd_individual, mirror, eye_vision, phone_distraction, money_growth, calendar_streak, sleep_moon, water_ripples, fire_spark, wall_break, door_open, crown, trophy, map_pin, storm_to_sun, weights_strength, stat_callout, quote_type, cta_arcs (الأخير للـCTA فقط).
     * "scene_design": اختياري {"kind":"statement|contrast|sequence|proportions","phrases":["عبارات متتالية من text_span حرفيا"]}. في auto اجعل بنية المشهد أولا، لا الأيقونة: المقارنة عند وجود مقابلة صريحة، التسلسل عند وجود ترتيب منطوق، النسب فقط مع نسبتين مذكورتين صراحة ووحدتيهما، وإلا عبارة تحريرية قوية من السرد. لا تختصر بإسقاط النفي أو الشروط. لا تخترع قيم الرسم أو ترسل HTML. استخدم metaphor للرسوم المتخصصة.
     * "params": معاملات اختيارية من النص فقط (مثل number و unit فقط إذا وُجد الرقم فعليًا في النص؛ يُمنع اختراع أي رقم).
     * "camera": {"move": "push_in|pull_back|drift_left|drift_right|zoom_into_center|orbit_subtle|rise_up|settle", "zoom": 1.06..1.16}
     * "transition": "slam_in|morph|zoom_into|match_cut|draw_on|pull_back|dissolve_glow"
     * "emphasis": قائمة 1-2 كلمة مفتاحية من text_span
     * "sfx": قائمة 1-2 مؤثر من whoosh, riser, click, sparkle, thud, hit, tick, morph, pop.
   - أرسل "style": "auto" دائمًا. يتولى المخرج اختيار التكوين من السرد والهدف.
   - الإخراج البصري: اختر الاستعارة بحسب معنى كل فقرة، لا بحسب الزخرفة. خصص map_pin للمسار التخطيطي فقط (ليس خريطة حقيقية)، وstat_callout لكمية موثقة في السرد، وvault_lock للأمان أو الحماية، وweights_strength للقوة أو التدريب. نوّع التكوين والحركة دون اختراع حقائق أو أرقام.
   - قبل اختيار الرسم، حدد ذهنيا وظيفة النبضة: جذب الانتباه، شرح آلية، مقارنة، تجسيد فعل، توضيح كمية من النص، أو تثبيت المعلومة. استخدم الجزء المنطوق نفسه دليلا، ولا تكتب شيفرة أو أوامر تنفيذ. المحرك يدعم مشاهد محلية مركبة للبندول والمكعب الدوار وخريطة العالم وحماية بيانات الهاتف والادخار، عند ورود هذه المعاني صراحة. لا تختلق موضوعا لتفعيل مشهد.
   - في الوضع التلقائي اختر الشخصيات فقط للمشاهد التي تعرض فعلًا أو موقفًا ملموسًا. أضف animation لهذه المشاهد فقط، واترك بقية المشاهد للاستعارات والرسوم الدلالية؛ الإحصائيات والمقارنات والاقتباسات والختام أولى بالإخراج الدلالي.
   - حقل "animation" الاختياري لكل مشهد يحتوي على:
     * "bg": إحدى الخلفيات ("studio", "forest", "room", "street", "night_sky", "office", "desert")
     * "characters": قائمة 1 إلى 3 شخصيات، كل شخصية لها {"id":"c1", "kind":"stickman|skeleton|man|woman|cat|dog|bird|robot", "label":"اسم عربي قصير", "x":0.3, "facing":1}
     * "actions": قائمة حركات مؤقتة بنسب 0..1 من المشهد {"char":"c1", "action":"idle|walk|run|jump|hug|punch|hit|fall|point|think|celebrate|facepalm|shrug|sit|talk|fly", "from_x":0.2, "to_x":0.5, "start":0.0, "end":0.6, "expr":"normal|happy|sad|shocked|angry|thinking", "impact":true/false}
     * قواعد إخراج الشخصيات: اختر stickman لتبسيط الأفكار المجردة، وman أو woman للمواقف الإنسانية، والحيوان فقط إذا كان مناسبًا لمعنى السرد. fly للطيور فقط؛ لا تستخدم حركات الإنسان مع الحيوانات. لا تكرر الخلفية نفسها في مشاهد متتالية إلا لاستمرار المكان. اجعل الحركة متوافقة مع الفعل المروي، ولا تجعل كل الشخصيات تتحرك بلا سبب. لا تضف أسماء أو أقوالًا أو أحداثًا غير موجودة في السرد.
     * "props": قائمة اختيارية {"kind":"speech|thought|icon|arrow|desk", "text":"نص أو إيموجي", "x":0.5, "y":0.36, "start":0.1, "end":0.9}

أعد JSON نقيًا فقط دون أي نص قبله أو بعده ودون علامات markdown."""


class WriterError(RuntimeError):
    """Raised when AI script generation fails."""


def build_user_prompt(topic: str, goal: str, duration: str, style: str = "auto") -> str:
    duration = normalize_duration(duration)
    spec = DURATION_SPEC.get(duration, DURATION_SPEC["medium"])
    goal_desc = GOAL_LABELS_AR.get(goal, goal or GOAL_LABELS_AR["auto"])
    goal_instruction = (
        "استنتج الهدف والنوع الأنسب تلقائيًا من عنوان الموضوع واختر بنية مشاهد مناسبة له."
        if not goal or goal == "auto"
        else f"الهدف/النبرة المطلوبة: {goal_desc}. صمّم بنية المشاهد وأنواعها بما يخدم هذا الهدف."
    )
    return (
        f"عنوان الموضوع: {topic.strip()}\n"
        f"{goal_instruction}\n"
        "استخدم auto واترك اختيار التكوين للمخرج.\n"
        f"المدة المستهدفة: {spec['label_ar']} ({spec['target_sec']}) — "
        f"عدد المشاهد: من {spec['scenes_min']} إلى {spec['scenes_max']} مشاهد "
        f"(المشهد الأول hook والمشهد الأخير cta)، ومجموع كلمات التعليق الصوتي (narr) يجب أن يبقى بين "
        f"{spec['words_min']} و {spec['words_max']} كلمة عربية حتى لا يتجاوز الفيديو المدة المطلوبة.\n"
        "للأمكنة حدد country_query وplace_query وregion_query على مستوى الجذر. اجعل استعلام المكان باسم البلدة، واستعلام المنطقة باسم أقرب إقليم دون كلمة Province. لكل لقطة اكتب image_query وimage_query_alt.\n"
        f"لا تخلط حروف لغات أخرى في الكلمات العربية وراجع الفرق بين البلدية والولاية في الأسماء الجغرافية. لا تطل التعليق الصوتي. كل مشهد جملة قصيرة واحدة غالبًا.\n"
        f"يمكنك اختياريًا إضافة الحقول scene_role (hook/story/comparison_explanation/impact_ending) و emphasis (قائمة كلمات مفتاحية من نص المشهد) لكل مشهد.\n"
        f"أعد كائن JSON كاملًا مطابقًا للمواصفات."
    )


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Strip markdown fences / surrounding commentary and parse the JSON object."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("رد فارغ من نموذج الذكاء الاصطناعي / Empty LLM response.")
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S | re.I)
    if fence:
        text = fence.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("المخرج ليس كائن JSON / Output must be a JSON object.")
    return data


def _clean_str(val: Any, default: str = "") -> str:
    if val is None:
        return default
    s = str(val).strip()
    if s.lower() in ("null", "none", "undefined"):
        return default
    return s


def _ensure_ascii_query(q: str, fallback: str = "minimal dark workspace") -> str:
    q = _clean_str(q)
    ascii_only = re.sub(r"[^A-Za-z0-9 ,\-]", " ", q)
    ascii_only = re.sub(r"\s+", " ", ascii_only).strip()
    return ascii_only if len(ascii_only) >= 3 else fallback


def review_language(cfg):
    """Correct only high-confidence contextual slips, before script export and TTS."""
    scenes = cfg.get("scenes", [])
    context = " ".join(str(v) for v in [cfg.get("title", ""), cfg.get("inferred_goal", ""),
                                        *(sc.get("narr", "") for sc in scenes)])
    geographic = bool(re.search(r"وادي|الواد|صحرا|جبال|نخيل|واحة|سياح|تضاريس|أودية|الأنهار", context))
    if geographic and not re.search(r"رياضي|مسبح|سباحة|كرة القدم|النادي الصحي", context):
        for record in [cfg, *scenes, *(cfg.get("storyboard") or [])]:
            for key in ("narr", "title", "subtitle", "headline", "text_span", "summary", "highlight"):
                if isinstance(record.get(key), str):
                    record[key] = re.sub(r"مياه\s+النادي\b", "مياه الوادي", record[key])
    return cfg


def normalize_config(
    raw: dict[str, Any],
    *,
    topic: str,
    job_id: str,
    voice: str,
    music: str,
    duration: str = "medium",
    style: str = "auto",
    goal: str = "auto",
) -> dict[str, Any]:
    """Normalize LLM JSON into a clean, engine-v3-ready pro config dict."""
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "-", job_id or "reel").strip("-") or "reel"
    pack = _clean_str(raw.get("pack"), "mind")
    if pack not in validate.VALID_PACKS:
        pack = "mind"
    suggested_music = styles.suggest_music(goal, raw.get("inferred_goal"))
    if not music or music == "auto":
        music_val = suggested_music
    else:
        music_val = music if music in VALID_MUSIC else suggested_music
    voice_clean = (voice or "pro").strip()
    if voice_clean.lower() == "clone":
        voice_tts = "clone"
    elif voice_clean.lower() in ("pro", "gemini", "gemini-pro", "gemini-tts", "natural", "احترافي"):
        voice_tts = "pro"
    else:
        voice_tts = {
            "voice": voice_clean or "ar-SA-HamedNeural",
            "rate": "+11%",
            "pitch": "+2Hz",
        }

    title = _clean_str(raw.get("title")) or topic.strip()
    inferred_goal = _clean_str(raw.get("inferred_goal")) or "تثقيفي"
    emoji = _clean_str(raw.get("emoji"), "💚")[:4]
    summary = _clean_str(raw.get("summary"))
    question = _clean_str(raw.get("question"), "ما رأيك في هذا الموضوع؟")

    raw_tags = raw.get("hashtags")
    hashtags: list[str] = []
    if isinstance(raw_tags, list):
        for t in raw_tags:
            ts = _clean_str(t)
            if ts:
                if not ts.startswith("#"):
                    ts = "#" + ts.replace(" ", "_")
                if ts not in hashtags:
                    hashtags.append(ts)
    for req_tag in ("#ريدرز_ميكس", "#ReadersMix"):
        if req_tag not in hashtags:
            hashtags.append(req_tag)

    raw_scenes = raw.get("scenes")
    scenes: list[dict[str, Any]] = []
    if isinstance(raw_scenes, list):
        for idx, sc in enumerate(raw_scenes):
            if not isinstance(sc, dict):
                continue
            st = _clean_str(sc.get("type"), "image").lower()
            if st not in validate.VALID_PRO_SCENE_TYPES:
                st = "image"

            out_sc: dict[str, Any] = {"type": st}
            badge = _clean_str(sc.get("badge"))
            if badge:
                out_sc["badge"] = badge

            sc_title = _clean_str(sc.get("title"))
            if sc_title:
                out_sc["title"] = sc_title

            hl = _clean_str(sc.get("highlight"))
            if hl and sc_title and hl in sc_title:
                out_sc["highlight"] = hl

            sub = _clean_str(sc.get("subtitle"))
            if sub:
                out_sc["subtitle"] = sub

            if idx > 0:
                tr = _clean_str(sc.get("transition"))
                if tr not in VALID_TRANSITIONS:
                    tr = VALID_TRANSITIONS[idx % len(VALID_TRANSITIONS)]
                out_sc["transition"] = tr

            queries = [_ensure_ascii_query(sc.get(k, ""), "")[:96]
                       for k in ("image_query", "image_query_alt")]
            queries = list(dict.fromkeys(q for q in queries if q))
            if not queries:
                fallback = _ensure_ascii_query(raw.get("place_query", ""), "")
                if fallback:
                    queries = [fallback]
            if queries:
                out_sc["image_query"] = queries[0]
                out_sc["image_queries"] = queries

            if st == "stat":
                val = sc.get("value", 3)
                try:
                    num = float(val)
                    out_sc["value"] = int(num) if num.is_integer() else round(num, 1)
                except (TypeError, ValueError):
                    out_sc["value"] = 3
                out_sc["suffix"] = _clean_str(sc.get("suffix"))
                try:
                    rp = float(sc.get("ring_pct", 0.78))
                    out_sc["ring_pct"] = max(0.2, min(0.98, round(rp, 2)))
                except (TypeError, ValueError):
                    out_sc["ring_pct"] = 0.78

            elif st == "compare":
                out_sc["bad_label"] = _clean_str(sc.get("bad_label"), "الخطأ الشائع")
                out_sc["bad"] = _clean_str(sc.get("bad"))
                out_sc["good_label"] = _clean_str(sc.get("good_label"), "الطريقة الصحيحة")
                out_sc["good"] = _clean_str(sc.get("good"))

            elif st == "checklist":
                items_raw = sc.get("items")
                items = [_clean_str(x) for x in items_raw] if isinstance(items_raw, list) else []
                out_sc["items"] = [x for x in items if x][:4]

            elif st == "quote":
                out_sc["author"] = _clean_str(sc.get("author"), "Readers Mix")

            elif st == "icon":
                out_sc["icon"] = _clean_str(sc.get("icon"), "✨")[:4]

            elif st == "cta":
                out_sc["cta_text"] = _clean_str(sc.get("cta_text"), "تابع Readers Mix 💚")
                if not out_sc.get("title"):
                    out_sc["title"] = question

            if sc.get("motif"):
                out_sc["motif"] = _clean_str(sc.get("motif")).lower()
            if sc.get("mascot") is not None:
                out_sc["mascot"] = sc.get("mascot")
            if sc.get("graphic"):
                out_sc["graphic"] = _clean_str(sc.get("graphic")).lower()
            if isinstance(sc.get("animation"), dict):
                out_sc["animation"] = sc.get("animation")
            sr = _clean_str(sc.get("scene_role")).lower()
            if sr in scene_engine.SCENE_CATEGORIES:
                out_sc["scene_role"] = sr
            lay = _clean_str(sc.get("layout")).lower()
            if lay in scene_engine.ALL_LAYOUTS:
                out_sc["layout"] = lay
            emph = sc.get("emphasis")
            if isinstance(emph, list):
                clean_emph = [_clean_str(w) for w in emph if _clean_str(w)][:3]
                if clean_emph:
                    out_sc["emphasis"] = clean_emph
            out_sc["narr"] = _clean_str(sc.get("narr"))
            scenes.append(out_sc)

    return review_language({
        "name": safe_name,
        "topic": topic,
        "factual": raw.get("factual") is True,
        "country_query": _ensure_ascii_query(raw.get("country_query", ""), "")[:64],
        "place_query": _ensure_ascii_query(raw.get("place_query", ""), "")[:64],
        "region_query": _ensure_ascii_query(raw.get("region_query", ""), "")[:64],
        "title": title,
        "inferred_goal": inferred_goal,
        "template": "pro",
        "style": "auto",
        "requested_style": "auto",
        "pack": pack,
        "music": music_val,
        "sfx": "soft",
        "fps": 30,
        "crf": 23,
        "voice_tts": voice_tts,
        "duration": normalize_duration(duration),
        "target_duration_sec": DURATION_SPEC[normalize_duration(duration)]["target_sec_num"],
        "emoji": emoji,
        "summary": summary,
        "question": question,
        "hashtags": hashtags,
        "scenes": scenes,
        **(
            {"storyboard": [v for v in (director.validate_storyboard_entry(e) for e in raw.get("storyboard", [])) if v is not None]}
            if isinstance(raw.get("storyboard"), list)
            and any(director.validate_storyboard_entry(e) is not None for e in raw.get("storyboard", []))
            else {}
        ),
    })


def strict_validate_generated(cfg: dict[str, Any], duration: str = "medium") -> list[str]:
    """Run validate.validate_config + strict AI-writer quality checks."""
    errors, _warnings = validate.validate_config(cfg)
    duration = normalize_duration(duration)
    spec = DURATION_SPEC.get(duration, DURATION_SPEC["medium"])
    scenes = cfg.get("scenes") or []
    if len(scenes) < 3 or len(scenes) > 8:
        errors.append(f"عدد المشاهد يجب أن يكون بين 3 و 8 (الموجود: {len(scenes)}).")
    elif len(scenes) < spec["scenes_min"] or len(scenes) > spec["scenes_max"]:
        errors.append(
            f"عدد المشاهد لمدة {duration} يجب أن يكون بين {spec['scenes_min']} و {spec['scenes_max']} "
            f"(الموجود: {len(scenes)})."
        )
    if scenes:
        if scenes[0].get("type") != "hook":
            errors.append("المشهد الأول يجب أن يكون من نوع 'hook'.")
        if scenes[-1].get("type") != "cta":
            errors.append("المشهد الأخير يجب أن يكون من نوع 'cta'.")

    total_words = 0
    for i, sc in enumerate(scenes, 1):
        st = sc.get("type")
        narr = _clean_str(sc.get("narr"))
        if not narr or len(narr.split()) < 3:
            errors.append(f"المشهد {i}: حقل 'narr' (التعليق الصوتي) فارغ أو قصير جدًا.")
        else:
            total_words += len(narr.split())
            if not re.search(r"[\u0600-\u06FF]", narr):
                errors.append(f"المشهد {i}: التعليق الصوتي يجب أن يكون باللغة العربية.")

        if st in ("hook", "image", "stat", "quote", "icon", "cta") and not _clean_str(sc.get("title")):
            errors.append(f"المشهد {i} ({st}): حقل 'title' مطلوب.")

        if st == "compare":
            if not _clean_str(sc.get("bad")) or not _clean_str(sc.get("good")):
                errors.append(f"المشهد {i} (compare): حقلا 'bad' و 'good' مطلوبان.")

        if st == "checklist":
            items = sc.get("items") or []
            if len(items) < 2:
                errors.append(f"المشهد {i} (checklist): يجب توفير نقطتين على الأقل في 'items'.")

        if st in ("hook", "image", "stat", "quote", "icon"):
            iq = _clean_str(sc.get("image_query"))
            if not iq or not re.fullmatch(r"[A-Za-z0-9 ,\-]+", iq):
                errors.append(f"المشهد {i} ({st}): حقل 'image_query' يجب أن يكون كلمات مفتاحية بالإنجليزية.")

    if total_words < max(25, spec["words_min"] - 8):
        errors.append(f"مجموع كلمات التعليق الصوتي قصير جدًا ({total_words} كلمة).")
    if total_words > spec["words_max"]:
        errors.append(
            f"مجموع كلمات التعليق الصوتي طويل جدًا لمدة {duration} "
            f"({total_words} كلمة، الحد {spec['words_max']}). اختصر التعليق حتى لا يتجاوز الفيديو المدة المطلوبة."
        )

    return errors


def format_script_text(cfg: dict[str, Any]) -> str:
    """Format a clean Arabic script showing on-screen text and narration per scene."""
    lines: list[str] = []
    title = _clean_str(cfg.get("title"), cfg.get("name", ""))
    goal = _clean_str(cfg.get("inferred_goal"))
    lines.append(f"العنوان: {title}")
    if goal:
        lines.append(f"الهدف/الأسلوب: {goal}")
    lines.append("")

    for idx, sc in enumerate(cfg.get("scenes") or [], 1):
        st = sc.get("type", "image")
        label = SCENE_TYPE_LABELS_AR.get(st, st)
        lines.append(f"── المشهد {idx}: {label} ──")
        on_screen_parts: list[str] = []
        if sc.get("badge"):
            on_screen_parts.append(f"[{sc['badge']}]")
        if st == "stat":
            on_screen_parts.append(f"{sc.get('value', '')}{sc.get('suffix', '')}")
        if st == "icon" and sc.get("icon"):
            on_screen_parts.append(str(sc["icon"]))
        if sc.get("title"):
            on_screen_parts.append(str(sc["title"]))
        if sc.get("subtitle"):
            on_screen_parts.append(f"({sc['subtitle']})")
        if st == "compare":
            on_screen_parts.append(f"✕ {sc.get('bad_label', 'الخطأ')}: {sc.get('bad', '')}")
            on_screen_parts.append(f"✓ {sc.get('good_label', 'الصواب')}: {sc.get('good', '')}")
        if st == "checklist" and sc.get("items"):
            on_screen_parts.append(" • ".join(str(x) for x in sc["items"]))
        if st == "quote" and sc.get("author"):
            on_screen_parts.append(f"— {sc['author']}")
        if st == "cta" and sc.get("cta_text"):
            on_screen_parts.append(f"[{sc['cta_text']}]")

        if on_screen_parts:
            lines.append("على الشاشة: " + " | ".join(on_screen_parts))
        if sc.get("narr"):
            lines.append("التعليق الصوتي: " + str(sc["narr"]))
        lines.append("")

    if cfg.get("summary") or cfg.get("question"):
        lines.append("── وصف المنشور ──")
        if cfg.get("summary"):
            lines.append(str(cfg["summary"]))
        if cfg.get("question"):
            lines.append(str(cfg["question"]))
        if cfg.get("hashtags"):
            lines.append(" ".join(cfg["hashtags"]))

    return "\n".join(lines).strip() + "\n"


# ---------------------------------------------------------------------------
# LLM HTTP Clients (stdlib only)
# ---------------------------------------------------------------------------

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
# Current Flash models confirmed from Google AI Studio docs (Dec 2026), then 2.5 last-resort names.
GEMINI_DEFAULT_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
)
_GEMINI_SKIP_TOKENS = ("tts", "image", "live", "native-audio", "embedding", "imagen")
_SUGGESTED_MODEL_RE = re.compile(r"use\s+models/([A-Za-z0-9._-]+)", re.I)
_gemini_list_cache: dict[str, list[str]] = {}


def _mask_secret(text: str, secret: str) -> str:
    if secret:
        return (text or "").replace(secret, "***")
    return text or ""


def _retry_after_s(err: urllib.error.HTTPError, attempt: int) -> float:
    ra = err.headers.get("Retry-After") if err.headers else None
    try:
        delay = float(ra) if ra else 2.0 * (2 ** attempt)
    except ValueError:
        delay = 2.0 * (2 ** attempt)
    return min(delay, 10.0)


def _http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 60) -> dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    secret = headers.get("x-goog-api-key") or ""
    # Short bounded retries for transient rate limits / overload (429, 500, 502, 503, 504).
    transient_retries = max(0, int(os.environ.get("WRITER_TRANSIENT_RETRIES", "2")))
    attempt = 0
    while True:
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                return json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < transient_retries:
                delay = _retry_after_s(e, attempt)
                print(f"[WARN] Writer HTTP {e.code}; retrying in {delay:.1f}s ({attempt + 1}/{transient_retries})...")
                time.sleep(delay)
                attempt += 1
                continue
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace")[:400]
            except Exception:
                pass
            raise WriterError(_mask_secret(f"HTTP {e.code} from {url}: {err_body}", secret)) from e
        except urllib.error.URLError as e:
            raise WriterError(_mask_secret(f"Network error calling {url}: {e.reason}", secret)) from e


def _http_get_json(url: str, headers: dict[str, str], timeout: int = 60) -> dict[str, Any]:
    req = urllib.request.Request(url, headers=headers, method="GET")
    secret = headers.get("x-goog-api-key") or ""
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return json.loads(body)
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="replace")[:400]
        except Exception:
            pass
        raise WriterError(_mask_secret(f"HTTP {e.code} from {url}: {err_body}", secret)) from e
    except urllib.error.URLError as e:
        raise WriterError(_mask_secret(f"Network error calling {url}: {e.reason}", secret)) from e


def _gemini_headers(api_key: str) -> dict[str, str]:
    return {"Content-Type": "application/json", "x-goog-api-key": api_key}


def _normalize_gemini_model(name: str) -> str:
    name = (name or "").strip()
    if name.startswith("models/"):
        name = name[len("models/") :]
    return name


def _is_retired_gemini_error(err: Exception | str) -> bool:
    text = str(err).lower()
    return "http 404" in text or "no longer available" in text or "is not found" in text


def _suggested_gemini_model(err: Exception | str) -> str:
    match = _SUGGESTED_MODEL_RE.search(str(err))
    return _normalize_gemini_model(match.group(1)) if match else ""


def _gemini_model_sort_key(name: str) -> tuple:
    nums = [int(x) for x in re.findall(r"\d+", name)]
    while len(nums) < 3:
        nums.append(0)
    # Prefer non-lite, non-preview when versions tie.
    lite = 0 if "lite" in name else 1
    preview = 0 if "preview" in name else 1
    return (nums[0], nums[1], nums[2], lite, preview, name)


def _list_gemini_flash_models(api_key: str) -> list[str]:
    """List newest generateContent Flash models once per process."""
    cached = _gemini_list_cache.get("models")
    if cached is not None:
        return cached
    models: list[str] = []
    page_token = ""
    headers = _gemini_headers(api_key)
    try:
        while True:
            url = f"{GEMINI_API_BASE}/models?pageSize=100"
            if page_token:
                url += "&pageToken=" + urllib.parse.quote(page_token)
            data = _http_get_json(url, headers)
            for item in data.get("models") or []:
                raw_name = _normalize_gemini_model(str(item.get("name") or item.get("baseModelId") or ""))
                methods = [str(m) for m in (item.get("supportedGenerationMethods") or [])]
                low = raw_name.lower()
                if "flash" not in low:
                    continue
                if any(tok in low for tok in _GEMINI_SKIP_TOKENS):
                    continue
                if methods and "generateContent" not in methods:
                    continue
                if raw_name and raw_name not in models:
                    models.append(raw_name)
            page_token = str(data.get("nextPageToken") or "")
            if not page_token:
                break
    except Exception as e:
        print(f"WARN: Gemini ListModels failed ({_mask_secret(str(e), api_key)})")
        models = []
    models.sort(key=_gemini_model_sort_key, reverse=True)
    _gemini_list_cache["models"] = models
    return models


def _call_gemini(messages: list[dict[str, str]], api_key: str, model: str) -> str:
    system_text = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = []
    for m in messages:
        if m["role"] == "system":
            continue
        role = "model" if m["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": m["content"]}]})

    payload: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {
            "temperature": 0.7,
            "responseMimeType": "application/json",
        },
    }
    if system_text:
        payload["systemInstruction"] = {"parts": [{"text": system_text}]}

    model = _normalize_gemini_model(model)
    url = f"{GEMINI_API_BASE}/models/{model}:generateContent"
    resp = _http_post_json(url, payload, _gemini_headers(api_key))
    try:
        return resp["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError) as e:
        raise WriterError(f"Unexpected Gemini response shape: {str(resp)[:300]}") from e


def _call_gemini_resilient(messages: list[dict[str, str]], api_key: str, model: str) -> str:
    """Call Gemini; on retirement/404 try the suggested model, then ListModels."""
    tried: set[str] = set()
    queue = [_normalize_gemini_model(model)]
    last_err: Exception | None = None
    listed = False
    while queue:
        current = queue.pop(0)
        if not current or current in tried:
            continue
        tried.add(current)
        try:
            return _call_gemini(messages, api_key, current)
        except WriterError as e:
            last_err = e
            if not _is_retired_gemini_error(e):
                raise
            suggested = _suggested_gemini_model(e)
            if suggested and suggested not in tried:
                queue.insert(0, suggested)
            if not listed:
                listed = True
                for cand in _list_gemini_flash_models(api_key):
                    if cand not in tried and cand not in queue:
                        queue.append(cand)
    raise last_err or WriterError("Gemini request failed")


def _call_openai_compat(messages: list[dict[str, str]], api_key: str, url: str, model: str) -> str:
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.7,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "ReadersMix-Reels/1.1",
    }
    resp = _http_post_json(url, payload, headers)
    try:
        return resp["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        raise WriterError(f"Unexpected OpenAI-compatible response shape: {str(resp)[:300]}") from e


def build_default_providers() -> list[tuple[str, Callable[[list[dict[str, str]]], str]]]:
    """Build ordered list of configured free LLM providers from environment."""
    providers: list[tuple[str, Callable[[list[dict[str, str]]], str]]] = []

    gemini_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if gemini_key:
        models = list(GEMINI_DEFAULT_MODELS)
        override = _normalize_gemini_model(os.environ.get("LLM_MODEL") or "")
        if override:
            models = [override] + [m for m in models if m != override]
        for gm in models:
            providers.append((f"Gemini/{gm}", lambda msgs, k=gemini_key, m=gm: _call_gemini_resilient(msgs, k, m)))

    groq_key = (os.environ.get("GROQ_API_KEY") or "").strip()
    if groq_key:
        groq_url = "https://api.groq.com/openai/v1/chat/completions"
        for qm in ("llama-3.3-70b-versatile", "qwen/qwen3-32b"):
            providers.append((f"Groq/{qm}", lambda msgs, k=groq_key, u=groq_url, m=qm: _call_openai_compat(msgs, k, u, m)))

    custom_key = (os.environ.get("LLM_API_KEY") or os.environ.get("OPENROUTER_API_KEY") or "").strip()
    if custom_key:
        custom_url = (os.environ.get("LLM_API_URL") or "https://openrouter.ai/api/v1/chat/completions").strip()
        custom_model = (os.environ.get("LLM_MODEL") or "google/gemini-2.5-flash:free").strip()
        providers.append((f"Custom/{custom_model}", lambda msgs, k=custom_key, u=custom_url, m=custom_model: _call_openai_compat(msgs, k, u, m)))

    return providers


def generate_reel_config(
    *,
    topic: str,
    goal: str = "auto",
    duration: str = "medium",
    voice: str = "pro",
    music: str = "cinematic",
    style: str = "auto",
    job_id: str = "reel",
    llm_call: Callable[[list[dict[str, str]]], str] | None = None,
    max_repairs: int = 2,
) -> tuple[dict[str, Any], str]:
    """Generate and validate a complete pro reel config from a topic title.

    Returns (config_dict, provider_used). Raises WriterError on failure.
    """
    topic_clean = (topic or "").strip()
    if not topic_clean:
        raise WriterError("خطأ: عنوان الموضوع فارغ. اكتب عنوان الموضوع أولًا.")
    duration = normalize_duration(duration)

    if llm_call is not None:
        providers: list[tuple[str, Callable[[list[dict[str, str]]], str]]] = [("injected", llm_call)]
    else:
        providers = build_default_providers()

    if not providers:
        raise WriterError(
            "لم يتم العثور على مفتاح ذكاء اصطناعي مجاني لكتابة السيناريو تلقائيًا.\n"
            "ملاحظة: أوقفت GitHub خدمة GitHub Models نهائيًا في 30 يوليو 2026.\n"
            "الحل المجاني (دقيقة واحدة، بلا بطاقة بنكية):\n"
            "1) احصل على مفتاح مجاني من Google AI Studio: https://aistudio.google.com/apikey\n"
            "2) في مستودعك على GitHub افتح: Settings → Secrets and variables → Actions → New repository secret\n"
            "3) اكتب الاسم: GEMINI_API_KEY والصق المفتاح ثم احفظه (أو أضف GROQ_API_KEY المجاني من console.groq.com)."
        )

    last_errors: list[str] = []
    for prov_name, caller in providers:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(topic_clean, goal, duration, style=style)},
        ]
        for attempt in range(max_repairs + 1):
            try:
                raw_text = caller(messages)
            except Exception as e:
                last_errors.append(f"[{prov_name}] {e}")
                break

            try:
                parsed = extract_json_object(raw_text)
                cfg = normalize_config(
                    parsed,
                    topic=topic_clean,
                    job_id=job_id,
                    voice=voice,
                    music=music,
                    duration=duration,
                    style=style,
                    goal=goal,
                )
                errs = strict_validate_generated(cfg, duration=duration)
            except Exception as parse_err:
                errs = [f"فشل قراءة JSON: {parse_err}"]
                cfg = {}

            if not errs:
                return cfg, prov_name

            err_summary = "; ".join(errs)
            last_errors.append(f"[{prov_name} attempt {attempt + 1}] {err_summary}")
            if attempt < max_repairs:
                messages.append({"role": "assistant", "content": raw_text[:4000]})
                messages.append({
                    "role": "user",
                    "content": (
                        "الإعداد السابق يحتوي على أخطاء تحقق. أصلحها وأعد كائن JSON كاملًا وصالحًا فقط:\n- "
                        + "\n- ".join(errs)
                    ),
                })

    raise WriterError(
        "تعذر توليد سيناريو صالح من مزودي الذكاء الاصطناعي المتاحين.\n"
        "التفاصيل:\n- " + "\n- ".join(last_errors[-4:])
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Readers Mix Reels — AI Topic-to-Config Writer")
    ap.add_argument("--topic", required=True, help="Arabic topic title")
    ap.add_argument("--goal", default="auto", help="Optional goal/tone")
    ap.add_argument("--duration", default="medium", help="Duration target: short, medium, long, or seconds")
    ap.add_argument("--voice", default="pro", help="Voice: pro (natural Gemini Arabic), clone (owner voice), or Edge-TTS voice ID")
    ap.add_argument("--music", default="cinematic", help="Music mode (or auto)")
    ap.add_argument("--style", default="auto", help="Legacy Android style input. Production always uses auto.")
    ap.add_argument("--job-id", default="reel", help="Job ID / config name")
    ap.add_argument("--out-config", required=True, help="Output path for validated config.json")
    ap.add_argument("--out-script", default="", help="Optional output path for readable script.txt")
    args = ap.parse_args(argv)

    try:
        cfg, provider = generate_reel_config(
            topic=args.topic,
            goal=args.goal,
            duration=args.duration,
            voice=args.voice,
            music=args.music,
            style=args.style,
            job_id=args.job_id,
        )
    except WriterError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    out_cfg = Path(args.out_config)
    out_cfg.parent.mkdir(parents=True, exist_ok=True)
    out_cfg.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    script_text = format_script_text(cfg)
    if args.out_script:
        out_scr = Path(args.out_script)
        out_scr.parent.mkdir(parents=True, exist_ok=True)
        out_scr.write_text(script_text, encoding="utf-8")

    print(
        f"Generated config via {provider}: title={cfg.get('title')!r}, "
        f"goal={cfg.get('inferred_goal')!r}, scenes={len(cfg.get('scenes', []))}, file={out_cfg}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
