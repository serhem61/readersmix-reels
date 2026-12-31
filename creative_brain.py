"""Creative Brain: conservative offline planning on top of existing trusted renderers.

No external executable assets, new model calls, or generated visual claims.
"""
from __future__ import annotations

# Concrete subject/action pairs only; unknown situations retain the semantic renderer.
SUBJECTS = {
    "cat": {"قط", "قطه", "cat"},
    "dog": {"كلب", "كلبه", "dog"},
    "bird": {"طائر", "طير", "عصفور", "bird"},
    "skeleton": {"هيكل عظمي", "skeleton"},
    "robot": {"روبوت", "robot"},
    "man": {"رجل", "man"},
    "woman": {"امراه", "woman"},
    "stickman": {"شخص", "انسان", "person"},
}
ACTIONS = {
    "walk": {"يمشي","تمشي","يسير","تسير","walk","walks"},
    "run": {"يركض","تركض","يجري","تجري","run","runs"},
    "jump": {"يقفز","تقفز","jump","jumps"},
    "fly": {"يطير","تطير","fly","flies"},
    "sit": {"يجلس","تجلس","sit","sits"},
}
ANIMAL_ACTIONS = {
    "cat":{"walk","run","jump","sit"},
    "dog":{"walk","run","jump","sit"},
    "bird":{"walk","run","jump","fly"},
}
PROTECTED_TYPES = frozenset({"stat","compare","quote","checklist","cta"})


def offline_animation(scene):
    """A narrow fallback for a single explicit physical action, not free-form illustration."""
    from director import normalize_ar, tokenize_normalized
    if scene.get("type") in PROTECTED_TYPES:
        return None
    text = str(scene.get("narr") or "")
    words = set(tokenize_normalized(text))
    norm = " " + normalize_ar(text) + " "
    if words & {"لا","لم","لن","ليس","ليست","never","not","دون","بدون","مثل","كانه","اذا","لو"}:
        return None
    subjects = [kind for kind, aliases in SUBJECTS.items()
                if any(((" "+alias+" ") in norm) if " " in alias else alias in words
                       for alias in aliases)]
    actions = [act for act, aliases in ACTIONS.items() if words & aliases]
    if len(subjects)!=1 or len(actions)!=1:
        return None
    kind, action = subjects[0], actions[0]
    if action=="fly" and kind!="bird" or kind in ANIMAL_ACTIONS and action not in ANIMAL_ACTIONS[kind]:
        return None
    # Require adjacent subject and action in actual narration, to avoid
    # treating a distant mention or an unrelated verb as the same event.
    raw = normalize_ar(text).split()
    matched = False
    for i in range(len(raw)-1):
        left = set(tokenize_normalized(raw[i]))
        right = set(tokenize_normalized(raw[i+1]))
        if left & SUBJECTS[kind] and right & ACTIONS[action]:
            matched=True
            break
    if not matched:
        return None
    motion = {"char":"c1","action":action,"start":0,"end":1}
    if action in {"walk","run","fly"}:
        motion.update(from_x=.72,to_x=.28)
    return {"bg":"room","characters":[{"id":"c1","kind":kind,"x":.55,"facing":-1}],
            "actions":[motion],"props":[]}


def educational_intent(scene, beat, index):
    """Use the existing scene planner's role and evidence; metadata is not a claim."""
    from director import extract_script_numbers
    text = str(beat.get("text_span") or "")
    role = beat.get("editorial_role")
    plan = scene.get("_scene_plan") or {}
    if beat.get("is_cta"):
        goal = "close"
    elif beat.get("metaphor") == "stat_callout" and extract_script_numbers(text):
        goal = "quantify"
    elif beat.get("composition_id") == "recall_comparison" or scene.get("type") == "compare":
        goal = "compare"
    elif scene.get("_use_animation") is True:
        goal = "demonstrate"
    elif index == 0 or role == "hook":
        goal = "engage"
    elif plan.get("retention_stage") == "payoff":
        goal = "reinforce"
    else:
        goal = "explain"
    if scene.get("_use_animation") is True and not beat.get("is_cta"):
        renderer = "canvas"
        skills = ["canvas."+c["kind"] for c in (scene.get("animation") or {}).get("characters", [])
                  if isinstance(c,dict) and c.get("kind") in SUBJECTS]
    elif beat.get("composition_id"):
        renderer = "svg_composer"
        skills = ["composition."+beat["composition_id"]]
    else:
        renderer = "svg"
        skills = [beat["creative_skill_id"]] if beat.get("creative_skill_id") else []
    return {"goal":goal,"renderer":renderer,"skills":list(dict.fromkeys(skills)),
            "evidence":text,"start":beat["start"],"end":beat["end"]}
