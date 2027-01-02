"""Creative Brain: conservative offline planning on top of existing trusted renderers.

No external executable assets, new model calls, or generated visual claims.
"""
from __future__ import annotations

# Concrete subject/action pairs only; unknown situations retain the semantic renderer.
SUBJECTS = {
    "cat": {"قط", "قطه", "cat"},
    "dog": {"كلب", "كلبه", "dog"},
    "bird": {"طاير", "طير", "عصفور", "bird"},
    "skeleton": {"هيكل عظمي", "skeleton"},
    "robot": {"روبوت", "robot"},
    "man": {"رجل", "man"},
    "woman": {"امراه", "مراه", "woman"},
    "stickman": {"شخص", "انسان", "person"},
}
ACTIONS = {
    "walk": {"يمشي","تمشي","يسير","تسير","walk","walks"},
    "run": {"يركض","تركض","يجري","تجري","run","runs"},
    "jump": {"يقفز","تقفز","jump","jumps"},
    "fly": {"يطير","تطير","fly","flies"},
    "land": {"يهبط","تهبط","land","lands"},
    "sit": {"يجلس","تجلس","sit","sits"},
}
ANIMAL_ACTIONS = {
    "cat":{"walk","run","jump","sit"},
    "dog":{"walk","run","jump","sit"},
    "bird":{"walk","run","jump","fly","land"},
}
PROTECTED_TYPES = frozenset({"stat","compare","quote","checklist","cta"})


def factual_topic(cfg):
    import re
    brief = " ".join(str(cfg.get(k) or "") for k in ("title", "topic", "inferred_goal"))
    return bool(cfg.get("factual") or cfg.get("place_query") or re.search(
        r"سياح|تاريخ|حضار|وثائق|جغراف|ولاية|مدينة|بلدان|معالم|طبيعة|آثار|أثري|travel|history|tourism", brief, re.I))


def explicit_actor(scene):
    words = _art_tokens(str(scene.get("narr", "")))
    return bool(words & {"مسافر", "سايح", "سياح", "شخص", "رجل", "امراه", "طفل", "سكان",
                         "فتاه", "مرشد", "عامل", "انسان", "زائر", "زاير"} or
                any(words & names for names in SUBJECTS.values()))


def offline_animation(scene):
    """A narrow fallback for a single explicit physical action, not free-form illustration."""
    from director import normalize_ar, tokenize_normalized
    if scene.get("type") in PROTECTED_TYPES:
        return None
    text = str(scene.get("narr") or "")
    words = set(tokenize_normalized(text))
    if words & {"لا","لم","لن","ليس","ليست","never","not","دون","بدون","مثل","كانه","اذا","لو"}:
        return None
    raw = normalize_ar(text).split()
    token_forms = [set(tokenize_normalized(word)) for word in raw]
    def subject_end(aliases):
        ends = []
        for alias in aliases:
            parts = alias.split()
            for i in range(len(token_forms)-len(parts)+1):
                if all(part in token_forms[i+j] for j,part in enumerate(parts)):
                    ends.append(i+len(parts))
        return ends
    subject_hits = {kind:subject_end(aliases) for kind,aliases in SUBJECTS.items()}
    subjects = [kind for kind,ends in subject_hits.items() if ends]
    actions = [act for act, aliases in ACTIONS.items() if words & aliases]
    if len(subjects)!=1 or len(actions)!=1:
        return None
    kind, action = subjects[0], actions[0]
    if action in {"fly","land"} and kind!="bird" or kind in ANIMAL_ACTIONS and action not in ANIMAL_ACTIONS[kind]:
        return None
    # Require adjacent subject and action in actual narration, to avoid
    # treating a distant mention or an unrelated verb as the same event.
    if not any(end < len(token_forms) and token_forms[end] & ACTIONS[action]
               for end in subject_hits[kind]):
        return None
    motion = {"char":"c1","action":action,"start":0,"end":1}
    if action in {"walk","run","fly"}:
        motion.update(from_x=.72,to_x=.28)
    if action=="land":
        motion.update(from_x=.28,to_x=.22)
    actor={"id":"c1","kind":kind,"x":.55,"facing":-1}
    if kind=="bird":
        actor["scale"]=1.25
    return {"bg":"studio","characters":[actor],
            "actions":[motion],"props":[]}


def educational_intent(scene, beat, index, registry):
    """Use the existing scene planner's role and evidence; metadata is not a claim."""
    from director import extract_script_numbers
    from creative_skills import resolve_capability
    text = str(beat.get("text_span") or "")
    role = beat.get("editorial_role")
    plan = scene.get("_scene_plan") or {}
    if beat.get("is_cta"):
        goal = "close"
    elif beat.get("metaphor") == "stat_callout" and extract_script_numbers(text):
        goal = "quantify"
    elif beat.get("composition_id") == "recall_comparison" or scene.get("type") == "compare":
        goal = "compare"
    elif scene.get("_use_animation") is True or beat.get("composition_id") in {"pendulum_motion","cube_rotation","world_geography"}:
        goal = "demonstrate"
    elif index == 0 or role == "hook":
        goal = "engage"
    elif plan.get("retention_stage") == "payoff":
        goal = "reinforce"
    else:
        goal = "explain"
    if scene.get("_use_animation") is True and not beat.get("is_cta"):
        renderer = "canvas"
        skills = [resolve_capability(registry,"canvas",c["kind"],role) for c in (scene.get("animation") or {}).get("characters", [])
                  if isinstance(c,dict) and c.get("kind") in SUBJECTS]
    elif beat.get("scene_design"):
        renderer = "editorial"
        skills = ["editorial."+beat["scene_design"]["kind"]]
        if beat["scene_design"]["kind"]=="proportions": goal="quantify"
        elif beat["scene_design"]["kind"]=="contrast": goal="compare"
        elif beat["scene_design"]["kind"]=="sequence": goal="demonstrate"
    elif beat.get("composition_id"):
        renderer = "svg_composer"
        skills = [resolve_capability(registry,"svg_composer",beat["composition_id"],role)]
    else:
        renderer = "svg"
        skills = [beat["creative_skill_id"]] if beat.get("creative_skill_id") else []
    return {"goal":goal,"renderer":renderer,"skills":list(dict.fromkeys(s for s in skills if s)),
            "evidence":text,"start":beat["start"],"end":beat["end"]}


def _art_tokens(text):
    """Split Arabic punctuation without changing narration or quantity validation."""
    from director import tokenize_normalized
    return set(tokenize_normalized(text.translate(str.maketrans("،؛؟", "   "))))


def plan_collage(cfg, beats):
    """Match whole spoken words to local pieces; preserve authored demonstrations."""
    import collage
    from editorial_scene import SPECIAL, physical_demonstration
    from timeline_audit import timeline_words

    if cfg.get("template") != "pro":
        return
    entries = collage.catalog()
    location = bool(cfg.get("place_query"))
    words = timeline_words(cfg.get("_tts"))
    used = {}
    available = {}

    def valid(key):
        if key not in available:
            try:
                collage.load(key, entries[key])
                available[key] = True
            except (ValueError, OSError):
                available[key] = False
        return available[key]

    for beat in beats:
        if (beat["is_cta"] or beat["composition_id"] or beat["dur"] < 1
                or beat["metaphor"] in {"cta_arcs", "stat_callout"}
                or beat["metaphor"] in SPECIAL or physical_demonstration(beat)
                or beat["teaching_intent"]["renderer"] == "canvas"
                or beat["scene_type"] in {"compare", "stat", "checklist"}):
            continue
        design = beat.get("scene_design")
        if design and (design["kind"] != "statement" or design.get("illustration")):
            continue
        tokens = _art_tokens(beat["text_span"])
        if tokens & {"ليس", "لا", "دون", "بدون", "not", "without"}:
            continue
        timed = [(w["start"], _art_tokens(w["text"])) for w in words
                 if beat["start"] <= w["start"] < beat["end"]]
        matches = []
        for key, entry in entries.items():
            # A generic mountain, palm or map pin is not a photograph of a named site.
            if location and entry.get("license") == "MIT":
                continue
            hits = tokens.intersection(entry["tags"].split())
            if key == "photos/astronaut.png" and not tokens.intersection({"فضاء", "فضائي", "astronaut", "astronauts"}):
                continue
            if entry.get("category") == "engraving" and tokens & {"كود", "برمجه", "رقميه", "شفرة", "عداد"}:
                continue
            if key == "cutouts/editorial/cell.png" and tokens & {"شمسيه", "نحل", "سجن", "solar", "battery"}:
                continue
            if hits and valid(key):
                at = next((t for t, spoken in timed if hits & spoken), beat["start"])
                matches.append((at, not key.startswith(("photos/", "cutouts/editorial/")), -len(hits), key, hits))
        pieces, covered = [], set()
        for at, _, _, key, hits in sorted(matches):
            if key == "cutouts/open-book.png" and any(
                    p["id"] == "photos/bookshelf.png" for p in pieces):
                continue
            if hits & covered:
                continue
            pieces.append({"id": key, "at": at})
            used[key] = entries[key]
            covered.update(hits)
            if len(pieces) == 2:
                break
        if pieces:
            beat.pop("scene_design", None)
            beat["collage"] = pieces
            if any(entries[p["id"]].get("motion") == "dolly" for p in pieces):
                beat["collage_motion"] = "dolly"
            beat["teaching_intent"].update(renderer="collage", skills=[p["id"] for p in pieces])

    if used:
        if valid(collage.TEXTURE):
            used[collage.TEXTURE] = entries[collage.TEXTURE]
        credits = cfg.setdefault("_attributions", [])
        existing = {a.get("source_url") for a in credits}
        for beat in beats:
            for detail in beat.get("collage", [])[1:]:
                effect = ("rotating_entrances/rotateInDownLeft" if detail["id"].startswith("photos/")
                          else "zooming_entrances/zoomIn")
                source = ("https://github.com/animate-css/animate.css/blob/"
                          "ab5fe9dae4fdb936eee698ce1850a263008f0a99/source/" + effect + ".css")
                if source not in existing:
                    credits.append({"source_url": source, "creator": "Daniel Eden",
                                    "license": "MIT", "title": effect})
                    existing.add(source)
        for key, entry in used.items():
            if entry["source"] not in existing:
                credits.append({"source_url": entry["source"], "creator": entry["creator"],
                                "sha256": entry["sha256"], "width": entry["width"],
                                "height": entry["height"], "tags": entry["tags"],
                                "license": entry["license"], "title": key})


# Semantic priors for the existing director. A local educational cue can
# override the topic without changing the user's explicit renderer.
_ART_DOMAINS = {
    "archival_collage": "تاريخ تاريخيه تاريخي حضاره حضارات ثقافه تراث قديم قديمه قرون قرن ملوك مجتمع قصه مصر نيل اثار امبراطوريه ارشيف history heritage culture",
    "clean_explainer": "تقنيه ذكاء اصطناعي علم علوم فضاء مجرات كوكب صاروخ مجره علميه فيزياء بندول تذبذب جاذبيه مكعب هندسه احياء ذره مجهر خليه حاسوب طاقه تلسكوب شبكيه تجارب science technology space",
    "editorial_light": "قراءه قرات كتاب كتب تقرا اقرا ذاكره تذكر تتذكر تطوير نفسيه نفس عادات عاده تعلم تركيز فكره افكار عاطفه تامل reading learning",
    "bold_poster": "حقيقه حقائق مقوله اقتباس حكمه سر سريع نصيحه quote fact",
}


def route_art(cfg, beats):

    if cfg.get("template") != "pro":
        return None
    domains = {name: set(words.split()) for name, words in _ART_DOMAINS.items()}

    def choose(text, fallback):
        tokens = _art_tokens(text)
        scores = {key: len(tokens & words) for key, words in domains.items()}
        best = max(scores, key=scores.get)
        return best if scores[best] else fallback

    import collage
    archive = {k for k, v in collage.catalog().items() if v.get("category") == "archive"}
    brief = " ".join(str(cfg.get(k) or "") for k in ("topic", "title", "tone", "goal"))
    subject = choose(brief + " " + " ".join(b["text_span"] for b in beats if not b["is_cta"]),
                     "bold_poster")
    for b in beats:
        if b["is_cta"]:
            continue
        local = choose(b["text_span"], subject)
        if b.get("scene_type") == "stat":
            local = "bold_poster"
        if any(p["id"] in archive for p in b.get("collage", [])):
            local = "archival_collage"
        b["visual_style"] = local
    return subject
