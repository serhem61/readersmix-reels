"""Programmatic editing capability registry for Readers Mix Reels (Phase 1).

Maps the 7 core editing domains (timeline, animation, compositing, camera,
visual_fx, typography, data_explainers) to explicit reusable capabilities with
inputs, outputs, deterministic selection rules, and safe fallbacks.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

DOMAINS = (
    "timeline",
    "animation",
    "compositing",
    "camera",
    "visual_fx",
    "typography",
    "data_explainers",
)


@dataclass(frozen=True)
class Capability:
    id: str
    domain: str
    summary: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    renderer_binding: str
    fallback: str | None = None
    cost_tier: str = "low"  # low | medium
    allowed_roles: tuple[str, ...] = ("hook", "develop", "compare", "proof", "cta", "hold")
    requires_asset: bool = False
    enabled: bool = True
    rules: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_CAPABILITIES: tuple[Capability, ...] = (
    Capability("comp.photo", "compositing", "Licensed editorial photograph",
               ("photo", "shot_starts"), ("stage",), "templates/v4_world.js", requires_asset=True),
    Capability("cam.detail_focus", "camera", "Follow a foreground cutout on entry",
               ("layers", "camera_keys"), ("transform",), "templates/v4_world.js"),
    Capability("data.geometry_build", "data_explainers", "Expose named solid components",
               ("part", "start", "end"), ("svg",), "templates/scene_composer.js"),
    Capability("anim.verb_cue", "animation", "Start automatic motion on the spoken verb",
               ("action", "start"), ("animation.actions",), "templates/anim_engine.js"),
    Capability(
        id="comp.art_direction", domain="compositing",
        summary="Plan semantic stage surfaces, masks and absolute layer keys.",
        inputs=("visual_style", "collage", "start", "end"),
        outputs=("art_direction",), renderer_binding="smart_director.direct_beats",
        fallback="fx.editorial_card", requires_asset=True,
    ),
    Capability(
        id="audio.sfx", domain="timeline",
        summary="Time existing transition cues against the narration.",
        inputs=("beats",), outputs=("events",), renderer_binding="templates/v4_world.js",
    ),
    # Timeline
    Capability(
        id="timeline.multi_track_sync",
        domain="timeline",
        summary="Synchronize video, visual, typography, camera, and audio tracks to word timings.",
        inputs=("voice_timings", "scenes"),
        outputs=("timeline_v2",),
        renderer_binding="production_model.from_reel_config",
        cost_tier="low",
    ),
    Capability(
        id="timeline.clip_split",
        domain="timeline",
        summary="Split long narration beats into crisp 1.5s-3.5s visual clips.",
        inputs=("scene", "word_timings"),
        outputs=("clips",),
        renderer_binding="scene_engine.sync_scene_timings",
        cost_tier="low",
    ),
    # Animation
    Capability(
        id="anim.keyframe_easing",
        domain="animation",
        summary="Deterministic keyframe interpolation with back_out, cubic_out, and soft spring curves.",
        inputs=("keyframes", "t"),
        outputs=("transform",),
        renderer_binding="templates/anim_engine.js",
        fallback="anim.fade_slide",
        cost_tier="low",
    ),
    Capability(
        id="anim.fade_slide",
        domain="animation",
        summary="Lightweight entrance/exit opacity and Y-translation motion.",
        inputs=("start", "end", "t"),
        outputs=("transform",),
        renderer_binding="templates/anim_engine.js",
        cost_tier="low",
    ),
    Capability(
        id="anim.idle_breath",
        domain="animation",
        summary="Continuous subtle sinusoidal breathing motion so no frame appears frozen.",
        inputs=("t", "amplitude"),
        outputs=("offset",),
        renderer_binding="templates/v4_world.js",
        cost_tier="low",
    ),
    # Compositing
    Capability(
        id="comp.layer_depth",
        domain="compositing",
        summary="Z-ordered layer stack with soft directional shadows and opacity blending.",
        inputs=("layers",),
        outputs=("composited_frame",),
        renderer_binding="templates/scene_composer.js",
        cost_tier="low",
    ),
    Capability(
        id="comp.mask_clip",
        domain="compositing",
        summary="Geometric/torn-paper clipping mask for reveals and layered silhouettes.",
        inputs=("layer", "mask_shape"),
        outputs=("masked_layer",),
        renderer_binding="templates/collage.js",
        fallback="comp.layer_depth",
        cost_tier="low",
    ),
    # Cinematic Camera
    Capability(
        id="cam.zoom_drift",
        domain="camera",
        summary="Smooth progressive zoom-in/out drift across each scene.",
        inputs=("zoom_start", "zoom_end", "progress"),
        outputs=("camera_matrix",),
        renderer_binding="templates/v4_world.js",
        cost_tier="low",
    ),
    Capability(
        id="cam.parallax_depth",
        domain="camera",
        summary="Multi-plane parallax shift weighted by layer z-depth.",
        inputs=("layers", "camera_offset"),
        outputs=("projected_layers",),
        renderer_binding="templates/v4_world.js",
        fallback="cam.zoom_drift",
        cost_tier="medium",
    ),
    # Visual FX
    Capability(
        id="fx.transition_tear",
        domain="visual_fx",
        summary="Paper-tear transition synced with paper SFX cue.",
        inputs=("prev_scene", "next_scene", "progress"),
        outputs=("transition_frame",),
        renderer_binding="templates/collage.js",
        fallback="fx.transition_fade",
        cost_tier="low",
    ),
    Capability(
        id="fx.transition_iris",
        domain="visual_fx",
        summary="Circular iris wipe transition anchored around focal element.",
        inputs=("prev_scene", "next_scene", "progress"),
        outputs=("transition_frame",),
        renderer_binding="templates/v4_world.js",
        fallback="fx.transition_fade",
        cost_tier="low",
    ),
    Capability(
        id="fx.transition_fade",
        domain="visual_fx",
        summary="Minimal clean cross-fade fallback transition.",
        inputs=("prev_scene", "next_scene", "progress"),
        outputs=("transition_frame",),
        renderer_binding="templates/anim_engine.js",
        cost_tier="low",
    ),
    Capability(
        id="fx.editorial_card",
        domain="visual_fx",
        summary="Brand-consistent dark emerald editorial surface with subtle vignette.",
        inputs=("theme", "scene"),
        outputs=("backdrop",),
        renderer_binding="templates/brand.css",
        cost_tier="low",
    ),
    # Typography
    Capability(
        id="typo.word_sync_reveal",
        domain="typography",
        summary="Arabic RTL word-by-word reveal synced directly to spoken narration.",
        inputs=("text", "word_timings", "safe_zone"),
        outputs=("text_layer",),
        renderer_binding="templates/v4_world.js",
        rules={"rtl_required_for_ar": True, "safe_zone": True},
        cost_tier="low",
    ),
    Capability(
        id="typo.highlight_badge",
        domain="typography",
        summary="High-contrast keyword pill badge inside mobile safe zone.",
        inputs=("keyword", "accent_color"),
        outputs=("badge_layer",),
        renderer_binding="templates/brand.css",
        fallback="typo.word_sync_reveal",
        cost_tier="low",
    ),
    # Data & Explainers
    Capability(
        id="data.collage_cutout",
        domain="data_explainers",
        summary="Verified local CC0/MIT cutout asset placed with shadow and motion.",
        inputs=("asset_id", "catalog_entry"),
        outputs=("cutout_layer",),
        renderer_binding="collage.py",
        fallback="fx.editorial_card",
        requires_asset=True,
        cost_tier="low",
    ),
    Capability(
        id="data.stat_callout",
        domain="data_explainers",
        summary="Grounded numeric callout sourced strictly from final narration.",
        inputs=("narration_number", "unit"),
        outputs=("stat_layer",),
        renderer_binding="templates/v4_metaphors.js",
        fallback="typo.word_sync_reveal",
        rules={"no_invented_numbers": True},
        cost_tier="low",
    ),
    Capability(
        id="data.comparison_split",
        domain="data_explainers",
        summary="Dual-side visual comparison layout for contrast beats.",
        inputs=("left_item", "right_item"),
        outputs=("comparison_layer",),
        renderer_binding="templates/editorial_scene.js",
        fallback="typo.word_sync_reveal",
        cost_tier="low",
    ),
    Capability(
        id="data.map_focus",
        domain="data_explainers",
        summary="Offline Natural Earth vector map highlight with camera push.",
        inputs=("region", "lon", "lat", "start", "end"),
        outputs=("map_layer",),
        renderer_binding="templates/scene_composer.js",
        fallback="fx.editorial_card",
        requires_asset=True,
        cost_tier="medium",
    ),
)

REGISTRY: dict[str, Capability] = {cap.id: cap for cap in _CAPABILITIES}


def list_capabilities(domain: str | None = None, enabled_only: bool = True) -> list[Capability]:
    return [
        cap for cap in _CAPABILITIES
        if (domain is None or cap.domain == domain) and (not enabled_only or cap.enabled)
    ]


def get_capability(cap_id: str) -> Capability | None:
    return REGISTRY.get(cap_id)


def resolve_with_fallback(cap_id: str, *, asset_available: bool = True) -> Capability:
    """Resolve a capability to itself or the first safe enabled fallback."""
    visited: set[str] = set()
    cur = REGISTRY.get(cap_id)
    while cur and cur.id not in visited:
        visited.add(cur.id)
        if cur.enabled and (not cur.requires_asset or asset_available):
            return cur
        cur = REGISTRY.get(cur.fallback) if cur.fallback else None
    return REGISTRY["fx.editorial_card"]


def select_capabilities(
    role: str,
    *,
    has_collage: bool = False,
    has_numbers: bool = False,
    has_map: bool = False,
    is_comparison: bool = False,
    budget: str = "low",
) -> list[str]:
    """Deterministically choose an ordered capability list for one scene beat."""
    selected = [
        "timeline.multi_track_sync",
        "typo.word_sync_reveal",
        "anim.keyframe_easing",
        "anim.idle_breath",
        "comp.layer_depth",
        "cam.parallax_depth" if budget != "low" else "cam.zoom_drift",
    ]
    if role == "hook":
        selected.append("typo.highlight_badge")
    if has_collage:
        selected.append("data.collage_cutout")
        selected.append("comp.mask_clip")
    if has_numbers:
        selected.append("data.stat_callout")
    if is_comparison:
        selected.append("data.comparison_split")
    if has_map:
        selected.append(resolve_with_fallback("data.map_focus", asset_available=True).id)
    if not (has_collage or has_numbers or is_comparison or has_map):
        selected.append("fx.editorial_card")
    return selected


def export_manifest() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "domains": list(DOMAINS),
        "count": len(_CAPABILITIES),
        "capabilities": [c.to_dict() for c in _CAPABILITIES],
    }
