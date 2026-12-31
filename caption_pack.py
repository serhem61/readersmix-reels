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


def _content_words(text: str) -> list[str]:
    words = []
    for w in re.findall(r"[\u0621-\u0652\u0671]+", text or ""):
        if len(w) > 4:
            w = re.sub(r"^[وفبلك]?ال", "", w)
        n = director.normalize_ar(w)
        if len(n) < 3 or n in _STOPWORDS:
            continue
        words.append(w)
    return words


def derived_hashtags(topic: str, narration: str) -> list[str]:
    """Hashtags built only from words that appear in the topic or narration."""
    tags: list[str] = []
    topic_words = _content_words(topic)
    if len(topic_words) >= 2:
        tags.append("#" + "_".join(topic_words[:3]))
    tags.extend("#" + w for w in topic_words)
    freq: dict[str, int] = {}
    order: list[str] = []
    for w in _content_words(narration):
        n = director.normalize_ar(w)
        if n not in freq:
            order.append(w)
        freq[n] = freq.get(n, 0) + 1
    ranked = sorted(order, key=lambda w: -freq[director.normalize_ar(w)])
    tags.extend("#" + w for w in ranked)
    # Adjacent content-word pairs from the narration, still taken verbatim from the text.
    seq = _content_words(narration)
    for a, b in zip(seq, seq[1:]):
        if director.normalize_ar(a) != director.normalize_ar(b):
            tags.append("#" + a + "_" + b)
    return tags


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
    source = (narration or "") + "\n" + (topic or "")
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
    topic = re.sub(r"\s+", " ", (topic or "")).strip().rstrip("؟?!.: ")
    question_topic = bool(re.match(r"^(كيف|لماذا|هل|ماذا|متى|أين|اين|ما)\b", topic))
    if question_topic:
        topic += "؟"
    sents = _sentences(narration)
    body = [s for s in sents if not re.search(r"ريدرز\s*ميكس|readers\s*mix", s, flags=re.IGNORECASE)] or sents
    seed = int(hashlib.sha256((topic + "\n" + narration).encode("utf-8")).hexdigest(), 16)
    if topic:
        if question_topic:
            title_options = [
                f"{topic} الجواب أبسط مما تتوقع",
                f"{topic} إليك ما يستحق أن تعرفه",
                f"{topic}",
            ]
        else:
            title_options = [
                f"{topic}: ماذا تعرف عنه فعلًا؟",
                f"{topic}… فكرة تستحق التوقف عندها",
                f"هل فكّرت يومًا في موضوع: {topic}؟",
            ]
    else:
        title_options = [body[0] if body else "Readers Mix"]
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
            openers.append(f"{topic} سؤال يستحق أن نقف عنده.")
        else:
            openers.append(f"ما الذي تعرفه حقًا عن {topic}؟")
            openers.append(f"هل توقفت يومًا عند موضوع: {topic}؟")
    if body:
        openers.append(body[0])
    opener = openers[seed % len(openers)] if openers else ""
    value = " ".join(s for s in body if s != opener and s != title).strip()
    value_sents = [s for s in body if s != opener][:2]
    value = " ".join(value_sents).strip()
    closers = [
        "ما رأيك أنت؟ شاركنا في التعليقات.",
        "وأنت، ما تجربتك مع هذا الموضوع؟",
        "أي فكرة مما سبق لفتت انتباهك أكثر؟",
    ]
    closer = closers[(seed // 7) % len(closers)]
    caption = "\n\n".join(p for p in (opener, value, closer) if p)
    tags = normalize_hashtags([], derived_hashtags(topic, narration))
    pack = {"title": title, "caption": caption, "hashtags": tags}
    source = (narration or "") + "\n" + (topic or "")
    if not _numbers_ok(title, source) or not _numbers_ok(caption, source):
        pack["title"] = topic or (body[0] if body else "Readers Mix")
        pack["caption"] = "\n\n".join(body[:3] + ["ما رأيك أنت؟"])
    return pack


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
