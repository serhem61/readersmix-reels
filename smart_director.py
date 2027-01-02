"""Autonomous visual art-direction & anti-repetition engine for Readers Mix Reels.

Eliminates repetitive templates by deterministically assigning each beat a
distinct combination of:
- Surface polarity (using ONLY official brand palette CSS tokens)
- Spatial layout archetype
- Paper/cinema transition
- Camera choreography
- Pacing / visual rhythm audit + bounded auto-repair

Strictly honors AGENTS.md hard rules:
- Zero external APIs or paid services.
- Official brand palette tokens only (#7FE35A, #5EC93B, #4BB42A, #15311B, #0B1A0E, #050805, #EAF3E6, #07140A).
- No invented numbers, no mascot head, single voice per reel.
- Fully deterministic (same input -> identical storyboard plan).
"""
from __future__ import annotations

from typing import Any

# Every color maps strictly to an existing token in templates/brand.css
POLARITIES: tuple[str, ...] = ("ink", "chalk", "deep", "accent", "mid")

POLARITY_TOKENS: dict[str, dict[str, str]] = {
    "ink": {
        "bg": "var(--brand-bg-mid)",
        "fg": "var(--brand-chalk)",
        "accent": "var(--brand-green)",
        "card": "var(--brand-bg-deep)",
    },
    "chalk": {
        "bg": "var(--brand-chalk)",
        "fg": "var(--brand-ink)",
        "accent": "var(--brand-green-dark)",
        "card": "var(--brand-bg-mid)",
    },
    "deep": {
        "bg": "var(--brand-bg-deep)",
        "fg": "var(--brand-chalk)",
        "accent": "var(--brand-green)",
        "card": "var(--brand-bg-top)",
    },
    "accent": {
        "bg": "var(--brand-green)",
        "fg": "var(--brand-ink)",
        "accent": "var(--brand-ink)",
        "card": "var(--brand-chalk)",
    },
    "mid": {
        "bg": "var(--brand-bg-top)",
        "fg": "var(--brand-chalk)",
        "accent": "var(--brand-green)",
        "card": "var(--brand-bg-deep)",
    },
}

LAYOUTS: tuple[str, ...] = (
    "hero_center",
    "split_diagonal",
    "depth_orbit",
    "corner_anchor",
    "editorial_stack",
)

TRANSITIONS: tuple[str, ...] = (
    "tear",
    "iris",
    "ribbon",
    "stamps",
    "wipe_rtl",
)

CAMERA_MOVES: tuple[str, ...] = (
    "push_in",
    "pull_out",
    "pan_rtl",
    "pan_ltr",
    "parallax_drift",
)

# Role-preferred starting choices so scenes feel editorially intentional
_ROLE_LAYOUT_PREF: dict[str, tuple[str, ...]] = {
    "hook": ("hero_center", "split_diagonal", "depth_orbit"),
    "develop": ("split_diagonal", "depth_orbit", "corner_anchor", "editorial_stack", "hero_center"),
    "hold": ("editorial_stack", "corner_anchor", "hero_center"),
    "close": ("hero_center", "editorial_stack"),
}

_ROLE_POLARITY_PREF: dict[str, tuple[str, ...]] = {
    "hook": ("ink", "deep", "mid"),
    "develop": ("chalk", "deep", "accent", "mid", "ink"),
    "hold": ("mid", "chalk", "deep"),
    "close": ("ink", "deep"),
}


def _pick_non_repeating(candidates: tuple[str, ...], prev: str | None, seed: int) -> str:
    """Pick deterministically from candidates avoiding the immediately previous value."""
    n = len(candidates)
    start = seed % n
    for offset in range(n):
        choice = candidates[(start + offset) % n]
        if choice != prev:
            return choice
    return candidates[start]


def _seed_for_beat(beat: dict[str, Any], index: int) -> int:
    text = str(beat.get("text_span") or beat.get("text") or beat.get("metaphor") or "")
    acc = index * 7 + len(text) * 3
    for ch in text[:16]:
        acc = (acc * 31 + ord(ch)) & 0xFFFFFFFF
    return acc


# Ordered preferences depend on teaching purpose. The surface stays continuous
# across related shots even as the foreground stock and framing change.
_PROFILES = {
    "archival_collage": ("mid ink", "split_diagonal corner_anchor", "tear wipe_rtl", "pan_rtl pull_out"),
    "editorial_light": ("chalk ink", "hero_center split_diagonal", "ribbon wipe_rtl", "push_in parallax_drift"),
    "clean_explainer": ("deep ink", "depth_orbit hero_center", "iris match_cut", "pull_out push_in"),
    "bold_poster": ("accent ink", "corner_anchor hero_center", "wipe_rtl ribbon", "push_in pull_out"),
}


def _frame_plan(beat, ad, entries):
    """Absolute keyframes shared by the browser and timeline exporter."""
    start, end = beat["start"], beat["end"]
    move = ad["camera_move"]
    photo = beat["collage"][0]["id"].startswith(("photos/", "cutouts/editorial/"))
    style = ad["style"]
    centered = ad["layout"] in ("hero_center", "depth_orbit")
    # Dense photographs use one integer pan, avoiding two nested resamplings.
    panorama = entries.get(beat["collage"][0]["id"], {}).get("motion") == "panorama"
    zoom = (1, 1) if panorama else {"pull_out": (1.055, 1), "push_in": (1, 1.055)}.get(move, (1, 1))
    pan = 0 if panorama else {"pan_rtl": 32, "parallax_drift": 18}.get(move, 0)
    ad["camera_keys"] = [[start, -pan, zoom[0]], [end, pan, zoom[1]]]
    # Transfer focus towards the entering foreground cutout, then settle.
    if not panorama and len(beat["collage"]) > 1:
        at = beat["collage"][1]["at"]
        if start + .25 < at < end - .65:
            u = (at - start) / (end - start)
            z = zoom[0] + u * (zoom[1] - zoom[0])
            x = pan * (2 * u - 1)
            ad["camera_keys"][1:1] = [[at, x, z], [round(at + .38, 3), x + 38, z + .035]]
            ad["cam.detail_focus"] = {"layer": 1, "at": at}
    ad["heading"] = {"align": "center" if centered else "right",
                     "top": 316 if centered else 338}
    ad["layers"] = []
    for i, piece in enumerate(beat["collage"]):
        entry = entries.get(piece["id"], {})
        engraving = entry.get("category") == "engraving"
        portrait = entry.get("height", 1) > entry.get("width", 1)
        at = min(end, max(start, piece["at"])) if i else start
        size = 330 if i else (870 if engraving else 640 if portrait else 1080 if photo else 714)
        x = -234 if i else (0 if centered or photo else 94)
        y = 194 if i else (58 if portrait else 36 if photo else 14)
        turn = -12 if i else (0 if photo or centered else 7)
        depth = 1.2 if i else .65
        if panorama and not i:
            ad["layers"].append(dict(width=size, x=0, y=-20, rotation=0, depth=depth,
                mask="panorama", keys=[[start, 1.0], [end, 1.0]], pan=[[start, 42], [end, -42]]))
            continue
        ad["layers"].append(dict(width=size, x=x, y=y, rotation=turn, depth=depth,
            mask="print" if engraving else "portrait" if portrait and photo and not i else
                 "orbit" if photo and style == "clean_explainer" and not i else
                 "paper" if photo and not i else "alpha",
            keys=[[at, .74 if i else .96], [round(min(end, at+.34), 3), 1.0]]))


def direct_beats(beats: list[dict[str, Any]]) -> dict[str, Any]:
    """Attach non-repeating editorial art direction to every beat in-place.

    Returns a structured quality audit dict including applied repairs.
    """
    prev_pol: str | None = None
    prev_lay: str | None = None
    prev_trn: str | None = None
    prev_cam: str | None = None
    repairs: list[str] = []
    entries = None

    for i, beat in enumerate(beats):
        role = str(beat.get("editorial_role") or ("hook" if i == 0 else "develop"))
        seed = _seed_for_beat(beat, i)
        has_collage = bool(beat.get("collage"))

        pol_pool = _ROLE_POLARITY_PREF.get(role, POLARITIES)
        lay_pool = _ROLE_LAYOUT_PREF.get(role, LAYOUTS)

        polarity = _pick_non_repeating(pol_pool, prev_pol, seed)
        layout = _pick_non_repeating(lay_pool, prev_lay, seed + 1)
        transition = "cut" if i == 0 else _pick_non_repeating(TRANSITIONS, prev_trn, seed + 2)
        camera_move = _pick_non_repeating(CAMERA_MOVES, prev_cam, seed + 3)

        style = beat.get("visual_style")
        if style in _PROFILES:
            previous = (prev_pol, prev_lay, prev_trn, prev_cam)
            polarity, layout, transition, camera_move = (
                next(choice for choice in pool.split() if choice != last)
                for pool, last in zip(_PROFILES[style], previous)
            )
            if not i:
                transition = "cut"
            elif (has_collage and prev_trn != "match_cut" and
                  beats[i-1].get("visual_style") == style and
                  (beats[i-1].get("collage") or [{}])[0].get("id") == beat["collage"][0]["id"]):
                transition = "match_cut"

        # Avoid bright accent background on close CTA beat for brand calm authority
        if role == "close" and polarity == "accent":
            polarity = "ink" if prev_pol != "ink" else "deep"
            repairs.append(f"beat[{i}]: softened close polarity to {polarity}")

        # Keep hero collage beats spacious
        if has_collage and layout == "editorial_stack":
            alt = "depth_orbit" if prev_lay != "depth_orbit" else "split_diagonal"
            layout = alt
            repairs.append(f"beat[{i}]: switched collage layout to {layout}")

        # Final hard anti-repetition guard (bounded single-pass)
        if i > 0 and polarity == prev_pol:
            polarity = _pick_non_repeating(POLARITIES, prev_pol, i)
            repairs.append(f"beat[{i}]: broke duplicate polarity")
        if i > 0 and layout == prev_lay:
            layout = _pick_non_repeating(LAYOUTS, prev_lay, i + 1)
            repairs.append(f"beat[{i}]: broke duplicate layout")
        if i > 0 and transition == prev_trn:
            transition = _pick_non_repeating(TRANSITIONS, prev_trn, i + 2)
            repairs.append(f"beat[{i}]: broke duplicate transition")
        if i > 0 and camera_move == prev_cam:
            camera_move = _pick_non_repeating(CAMERA_MOVES, prev_cam, i + 3)
            repairs.append(f"beat[{i}]: broke duplicate camera_move")

        beat["art_direction"] = {
            "polarity": polarity,
            "tokens": POLARITY_TOKENS[polarity],
            "layout": layout,
            "transition": transition,
            "camera_move": camera_move,
            "parallax_depth": 1.0 if has_collage else 0.65,
            "accent_role": "keyword_and_focal" if polarity != "accent" else "ink_contrast",
            "energy": "high" if role == "hook" else ("calm" if role == "close" else "medium"),
        }

        if style in _PROFILES:
            ad = beat["art_direction"]
            ad["style"] = style
            if has_collage:
                if entries is None:
                    from collage import catalog
                    entries = catalog()
                _frame_plan(beat, ad, entries)
        prev_pol, prev_lay, prev_trn, prev_cam = polarity, layout, transition, camera_move

    audit = audit_storyboard(beats)
    audit["repairs_applied"] = repairs
    return audit


def audit_storyboard(beats: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate visual variety, pacing, and completeness across directed beats."""
    issues: list[str] = []
    score = 100

    for i, beat in enumerate(beats):
        ad = beat.get("art_direction") or {}
        dur = float(beat.get("dur", 0.0) or 0.0)
        if dur < 0.85:
            issues.append(f"beat[{i}]: very short duration ({dur:.2f}s)")
            score -= 5
        elif dur > 4.8:
            issues.append(f"beat[{i}]: long static beat ({dur:.2f}s); consider splitting")
            score -= 6

        if not str(beat.get("text_span") or beat.get("text") or "").strip() and not beat.get("collage"):
            issues.append(f"beat[{i}]: empty beat (no text and no collage asset)")
            score -= 15

        if i > 0:
            prev = beats[i - 1].get("art_direction") or {}
            for key in ("polarity", "layout", "transition", "camera_move"):
                if ad.get(key) and ad.get(key) == prev.get(key):
                    issues.append(f"beat[{i}]: repeated {key}='{ad.get(key)}'")
                    score -= 10

    unique_layouts = len({(b.get("art_direction") or {}).get("layout") for b in beats if b.get("art_direction")})
    unique_polarities = len({(b.get("art_direction") or {}).get("polarity") for b in beats if b.get("art_direction")})

    return {
        "beat_count": len(beats),
        "unique_layouts": unique_layouts,
        "unique_polarities": unique_polarities,
        "quality_score": max(0, score),
        "issues": issues,
        "passed": len(issues) == 0,
    }
