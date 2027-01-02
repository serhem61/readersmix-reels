"""Offline, fail-closed registry for approved creative capabilities."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REGISTRY_PATH = Path(__file__).resolve().with_name("creative_skills.json")
ROLES = frozenset({"hook", "develop", "hold", "close"})
READY_RENDERERS = frozenset({"svg"})
CAPABILITY_ENTRYPOINTS = {
    "svg_composer": frozenset(["attention_conflict","recall_comparison","device_security","saving_wallet","historical_records","pendulum_motion","cube_rotation","world_geography"]),
    "canvas": frozenset(["stickman","skeleton","man","woman","cat","dog","bird","robot"]),
}
APPROVED_LICENSE_STATUS = frozenset({"first_party_existing"})
ID_PATTERN = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+")


def load_registry(path: Path = REGISTRY_PATH) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("Unsupported creative skill registry")
    skills = data.get("skills")
    if not isinstance(skills, list):
        raise ValueError("Invalid skills list")
    ids = set()
    for skill in skills:
        if not isinstance(skill, dict):
            raise ValueError("Invalid skill")
        sid = skill.get("id", "")
        if not isinstance(sid, str) or not ID_PATTERN.fullmatch(sid) or sid in ids:
            raise ValueError("Invalid or duplicate skill ID")
        ids.add(sid)
        if skill.get("state") not in {"ready", "candidate", "disabled"}:
            raise ValueError("Invalid skill state")
        for key in ("renderer", "entrypoint", "category", "origin", "license_status"):
            if not isinstance(skill.get(key), str) or not skill[key]:
                raise ValueError(f"Missing {key} for {sid}")
        tags = skill.get("tags")
        roles = skill.get("allowed_roles")
        if not isinstance(tags, list) or not tags or not all(isinstance(t, str) and t for t in tags):
            raise ValueError("Invalid skill tags")
        if not isinstance(roles, list) or not roles or not all(isinstance(r, str) and r in ROLES for r in roles):
            raise ValueError("Invalid editorial roles")
        if skill.get("numeric_policy") not in {"verified_only", "no_added_quantities"}:
            raise ValueError("Missing numeric safety policy")
        if not isinstance(skill.get("network"), bool):
            raise ValueError("Missing network policy")
        if skill["state"] == "ready" and not is_approved(skill):
            raise ValueError(f"Unapproved executable skill: {sid}")
    capabilities = data.get("capabilities")
    if not isinstance(capabilities, list):
        raise ValueError("Missing approved capabilities")
    expected = {("composition" if r=="svg_composer" else "canvas")+"."+name
                for r,names in CAPABILITY_ENTRYPOINTS.items() for name in names}
    seen = set()
    for cap in capabilities:
        if not isinstance(cap,dict):
            raise ValueError("Invalid capability")
        rid = cap.get("renderer")
        entry = cap.get("entrypoint")
        sid = cap.get("id")
        if (not isinstance(rid,str) or not isinstance(entry,str) or not isinstance(sid,str)
                or rid not in CAPABILITY_ENTRYPOINTS or entry not in CAPABILITY_ENTRYPOINTS[rid]
                or sid != ("composition" if rid=="svg_composer" else "canvas")+"."+entry
                or sid in seen or cap.get("state")!="ready"
                or cap.get("origin")!="repository" or cap.get("license_status")!="first_party_existing"
                or cap.get("network") is not False or cap.get("numeric_policy")!="no_added_quantities"
                or set(cap.get("allowed_roles",[]))!={"hook","develop","hold"}):
            raise ValueError("Unapproved runtime capability")
        seen.add(sid)
    if seen != expected:
        raise ValueError("Incomplete capability catalog")
    providers = data.get("providers")
    if not isinstance(providers, list):
        raise ValueError("Invalid providers list")
    provider_ids = set()
    for provider in providers:
        if (not isinstance(provider, dict) or not isinstance(provider.get("id"), str)
                or not provider["id"] or provider["id"] in provider_ids
                or provider.get("state") != "candidate"
                or provider.get("license_status") != "unverified"
                or provider.get("network") is not False):
            raise ValueError("External provider must remain quarantined")
        provider_ids.add(provider["id"])
    return data


def is_approved(skill: dict[str, Any]) -> bool:
    return (skill.get("state") == "ready"
            and skill.get("renderer") in READY_RENDERERS
            and skill.get("license_status") in APPROVED_LICENSE_STATUS
            and skill.get("origin") == "repository"
            and skill.get("network") is False)


def search_skills(registry: dict[str, Any], tags=(), *, role="develop",
                  has_verified_quantity=False, limit=8) -> list[dict[str, Any]]:
    """Rank metadata only; never import or execute code from a manifest."""
    if role not in ROLES or limit < 1 or limit > 50:
        raise ValueError("Invalid creative skill search")
    wanted = {str(tag).strip().casefold() for tag in tags if str(tag).strip()}
    scored = []
    for skill in registry["skills"]:
        if not is_approved(skill) or role not in skill["allowed_roles"]:
            continue
        if skill["numeric_policy"] == "verified_only" and not has_verified_quantity:
            continue
        score = len(wanted.intersection(t.casefold() for t in skill["tags"]))
        if wanted and not score:
            continue
        scored.append((score, skill["id"], skill))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [skill for _, _, skill in scored[:limit]]


def resolve_svg(registry: dict[str, Any], metaphor: str, *, role: str,
                valid_metaphors, has_verified_quantity=False) -> str | None:
    """Resolve only a renderer entrypoint already present in the trusted engine."""
    if role not in ROLES or metaphor not in valid_metaphors:
        return None
    for skill in registry["skills"]:
        if (is_approved(skill) and skill["renderer"] == "svg"
                and skill["entrypoint"] == metaphor
                and role in skill["allowed_roles"]
                and (skill["numeric_policy"] != "verified_only" or has_verified_quantity)):
            return skill["id"]
    return None


def resolve_capability(registry, renderer, entrypoint, role):
    for cap in registry["capabilities"]:
        if cap["renderer"] == renderer and cap["entrypoint"] == entrypoint and role in cap["allowed_roles"]:
            return cap["id"]
    return None


# Anchor each illustration to the part of the narration that introduces it.
_PHONE = {"هاتف", "جوال", "موبايل", "phone", "mobile", "smartphone"}
_PROTECTION = {"حمايه", "حفظ", "تشفير", "يحمي", "تحمي", "يشفر", "تشفر",
               "protect", "encrypt", "encryption"}
_SAVING = {"ادخار", "يدخر", "ادخر", "تدخر", "ندخر", "saving", "save"}
_HISTORY = {"تاريخ", "تاريخيه", "تاريخي", "history", "historical"}
_CUES = {
    "attention_conflict": _PHONE, "device_security": _PROTECTION,
    "saving_wallet": _SAVING, "historical_records": _HISTORY,
    "recall_comparison": {"استرجاع", "اختبر", "recall", "retrieval"},
    "world_geography": {"خريطه", "map"},
}


def composition_cue(beat, words):
    """Return a unique spoken cue inside this beat or keep proportional motion."""
    return spoken_cue(beat, words, _CUES.get(beat.get("composition_id")))


def spoken_cue(beat, words, terms):
    from creative_brain import _art_tokens
    if not terms:
        return None
    matches = [word for word in words
               if beat["start"] <= word["start"] < beat["end"]
               and terms.intersection(_art_tokens(word["text"]))]
    if len(matches) != 1:
        return None
    word = matches[0]
    return {"start": word["start"], "end": min(word["end"], beat["end"])}


_PARTS = {
    "vertices": {"رووس", "vertices"},
    "edges": {"حواف", "اضلاع", "edges"},
    "faces": {"اوجه", "وجوه", "سطوح", "faces"},
}
# Approximate framing centres (longitude, latitude), never point markers or borders.
_REGIONS = {
    "africa": ({"افريقيا", "africa"}, 18, 2),
    "asia": ({"اسيا", "asia"}, 93, 40),
    "europe": ({"اوروبا", "europe"}, 18, 52),
    "australia": ({"استراليا", "australia"}, 134, -25),
}


def plan_spoken_tools(scenes, windows, beats, words):
    """Bind only unambiguous terms to the active renderer, in absolute seconds."""
    from creative_brain import ACTIONS, _art_tokens
    for beat in beats:
        ad = beat["art_direction"]
        renderer = beat["teaching_intent"]["renderer"]
        if renderer == "canvas":
            i = beat["scene_index"]
            sc = scenes[i]
            if not sc.get("_auto_motion") or len(sc["animation"]["actions"]) != 1:
                continue
            anim = sc["animation"]
            motion = anim["actions"][0]
            start, end = windows[i]
            cue = spoken_cue({"start": start, "end": end}, words, ACTIONS.get(motion["action"]))
            motion["start"] = 0
            if cue and end - cue["start"] >= .45:
                motion["start"] = (cue["start"] - start) / (end - start)
                if "from_x" in motion:
                    anim["characters"][0]["x"] = motion["from_x"]
                if beat["start"] <= cue["start"] < beat["end"]:
                    ad["anim.verb_cue"] = dict(cue, action=motion["action"])
            continue
        if renderer != "svg_composer":
            continue
        tokens = _art_tokens(beat["text_span"])
        steps = []
        if beat["composition_id"] == "cube_rotation":
            tool = "data.geometry_build"
            for part, terms in _PARTS.items():
                cue = spoken_cue(beat, words, terms & tokens)
                if cue:
                    steps.append(dict(cue, part=part))
        elif beat["composition_id"] == "world_geography":
            tool = "data.map_focus"
            for region, (terms, lon, lat) in _REGIONS.items():
                cue = spoken_cue(beat, words, terms & tokens)
                if cue:
                    steps.append(dict(cue, region=region, lon=lon, lat=lat))
        else:
            continue
        steps.sort(key=lambda step: step["start"])
        if steps and all(a["end"] <= b["start"] for a, b in zip(steps, steps[1:])):
            ad[tool] = steps


def select_composition(text: str, role: str, duration: float) -> str | None:
    """Bounded semantic routing: require evidence for every depicted object."""
    if role not in {"hook", "develop", "hold"} or duration < 1.5:
        return None
    # Local import avoids a circular import during director startup.
    from director import normalize_ar
    from creative_brain import _art_tokens
    normalized = normalize_ar(text)
    tokens = _art_tokens(text)
    if tokens.intersection({"لا", "غير", "بدون", "ليس", "ليست", "لن", "لم", "not", "never", "without", "دون"}):
        return None
    phone = tokens & _PHONE
    reading = tokens.intersection({"قراءه", "قراءتك", "يقرا", "نقرا", "تقرأ", "تقرا", "كتاب", "مطالعه", "reading", "read"})
    distraction = tokens.intersection({"تشتيت", "تشتت", "مشتت", "يقاطع", "يشتت", "تشتتك", "يشتتك", "يلهي", "يلهيك", "distraction", "distracts"})
    if phone and reading and distraction:
        return "attention_conflict"
    recall = any(p in normalized for p in ("استرجاع نشط", "استرجاع النشط", "اختبر نفسك", "active recall", "retrieval practice"))
    comparison = any(p in normalized for p in ("بدلا من", "مقارنه", "مقابل", "instead of", "versus"))
    if recall and reading and comparison:
        return "recall_comparison"
    # Explicit concepts and relations, never infer a quantitative trend.
    protection = tokens & _PROTECTION
    data = tokens.intersection({"بيانات", "معلومات", "ملفات", "data", "files"})
    if protection and data and phone:
        return "device_security"
    saving = tokens & _SAVING
    money = tokens.intersection({"مال", "اموال", "نقود", "money", "coins"})
    if saving and money:
        return "saving_wallet"
    history = tokens & _HISTORY
    documents = tokens.intersection({"وثايق", "وثيقه", "مخطوطات", "documents", "records"})
    evidence = tokens.intersection({"توثق", "توثيق", "تسجل", "تروي", "تسرد", "document", "record"})
    if history and documents and evidence:
        return "historical_records"
    if tokens & {"بندول","pendulum"} and tokens & {"يتارجح","تارجح","تذبذب","يتذبذب","حركه","swing","swings","oscillates","motion"}:
        return "pendulum_motion"
    if tokens & {"مكعب","cube"} and (
            tokens & {"يدور","دوران","rotate","rotates","rotation"}
            or any(tokens & terms for terms in _PARTS.values())):
        return "cube_rotation"
    if tokens & _CUES["world_geography"] and any(tokens & terms for terms, _, _ in _REGIONS.values()):
        return "world_geography"
    if any(phrase in normalized for phrase in ("خريطه العالم","خريطه الارض","world map")):
        return "world_geography"
    return None
