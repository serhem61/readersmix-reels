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


def paper_direction(pieces, motion, tokens):
    """Pick the staging from the subject and its partner, independent of beat order."""
    ids = {p["id"] for p in pieces}
    hero = pieces[0]["id"]
    sky = ["cutouts/cloud.png", "cutouts/mountain.png"]
    if motion == "orbit":
        return "orbit", "ink", []
    if "photos/camera.png" in ids:
        return "photographer", "film", []
    if motion == "dolly" or "cutouts/film-frames.png" in ids:
        return "cinema", "film", []
    if "cutouts/dove.png" in ids:
        return "flight", "ivory", sky
    if "cutouts/open-book.png" in ids and len(ids) == 2 and not any(k.startswith("photos/") for k in ids):
        return "storybook", "ink", ["cutouts/cloud.png"]
    if hero in {"cutouts/alarm-clock.png", "photos/clock_motion.png"} and len(ids) == 1:
        return "echo", "ivory", []
    if hero in {"photos/retina.jpg", "photos/cell.png", "cutouts/microscope.png",
                "cutouts/magnifying-glass-tilted-left.png"}:
        return "lens", "rays", []
    if hero in {"photos/rocket.jpg", "photos/hubble_deep_field.jpg", "cutouts/rocket.png"}:
        return "launch", "ink", []
    if tokens.intersection({"تصوير", "سينما", "افلام", "فيلم", "film", "cinema"}):
        return "cinema", "film", []
    if hero.startswith("photos/"):
        return "print", "ink" if len(ids) == 2 else "rays", []
    return "poster", "ivory" if len(ids) == 2 else "rays", []


def plan_collage(cfg, beats):
    """Match whole spoken words to local pieces; preserve authored demonstrations."""
    import collage
    from collage_archive import Archive
    archive = Archive()
    from editorial_scene import SPECIAL, physical_demonstration
    from director import tokenize_normalized
    from timeline_audit import timeline_words

    if cfg.get("template") != "pro" or cfg.get("requested_style", cfg.get("style", "auto")) != "auto":
        return
    entries = collage.catalog()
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
        tokens = set(tokenize_normalized(beat["text_span"]))
        if tokens & {"ليس", "لا", "دون", "بدون", "not", "without"}:
            continue
        timed = [(w["start"], set(tokenize_normalized(w["text"]))) for w in words
                 if beat["start"] <= w["start"] < beat["end"]]
        matches = []
        for key, entry in entries.items():
            hits = tokens.intersection(entry["tags"].split())
            required = entry.get("requires_any", "").split()
            if required and not tokens.intersection(required):
                continue
            if tokens.intersection(entry.get("exclude", "").split()):
                continue
            if hits and valid(key):
                at = next((t for t, spoken in timed if hits & spoken), beat["start"])
                matches.append((at, not key.startswith("photos/"), -len(hits), key, hits))
        if not matches:
            candidate = archive.select(tokens, beat["text_span"])
            if candidate:
                key, entry, hits = candidate
                used[key] = entry
                at = next((t for t, spoken in timed if hits & spoken), beat["start"])
                matches.append((at, False, -len(hits), key, hits))
        pieces, covered = [], set()
        for at, _, _, key, hits in sorted(matches):
            if hits & covered:
                continue
            pieces.append({"id": key, "at": at})
            if key.startswith("photos/nga/"):
                pieces[-1]["sha256"] = used[key]["sha256"]
            else:
                used[key] = entries[key]
            covered.update(hits)
            if len(pieces) == 2:
                break
        if pieces:
            beat.pop("scene_design", None)
            beat["collage"] = pieces
            ids = {p["id"] for p in pieces}
            if (ids == {"cutouts/full-moon.png", "cutouts/globe-showing-europe-africa.png"}
                    and tokens.intersection({"يدور", "دوران", "مدار", "orbit", "orbits"})):
                # Establish the reference body immediately even in subject-first Arabic.
                pieces.sort(key=lambda item: item["id"] == "cutouts/full-moon.png")
                pieces[0]["at"] = beat["start"]
                beat["collage_motion"] = "orbit"
            elif any(used[p["id"]].get("motion") == "dolly" for p in pieces):
                beat["collage_motion"] = "dolly"
            layout, stock, scenery = paper_direction(pieces, beat.get("collage_motion"), tokens)
            props = [k for k in scenery if k not in ids and valid(k)]
            beat["paper_design"] = {"layout": layout, "stock": stock, "scenery": props}
            used.update({k: entries[k] for k in props})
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
                                "license": entry["license"], "title": entry.get("title", key)})
