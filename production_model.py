"""Unified deterministic production model for Readers Mix Reels (Phase 1).

Defines the canonical Project -> Scene -> Track -> Clip -> Layer timeline IR
separating creative planning from rendering. Includes a non-destructive adapter
from existing reel configs (`config.json` / `_v4_storyboard`) so plans can be
validated, serialized, inspected, and re-rendered without re-invoking an LLM.

Hard rules honored:
- Canvas defaults to 1080x1920 vertical reels.
- No invented numbers: only narration/config-provided text & numbers pass through.
- Brand palette and official logo stay owned by templates/brand.css & lib/.
- One narration voice track per project.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
from pathlib import Path
from typing import Any

from capabilities_registry import REGISTRY

SCHEMA_VERSION = "2.0"
DEFAULT_WIDTH = 1080
DEFAULT_HEIGHT = 1920
DEFAULT_FPS = 30

TRACK_TYPES = frozenset({"video", "visual", "typography", "camera", "audio"})
BLEND_MODES = frozenset({"normal", "multiply", "screen", "overlay", "lighten"})
EASINGS = frozenset({
    "linear",
    "ease_in",
    "ease_out",
    "ease_in_out",
    "cubic_out",
    "back_out",
    "spring_soft",
})
TRANSITIONS = frozenset({
    "cut",
    "fade",
    "tear",
    "iris",
    "ribbon",
    "stamps",
    "wipe_rtl",
    "match_cut",
    "zoom_through",
})


@dataclass
class Keyframe:
    t: float
    prop: str
    value: Any
    easing: str = "ease_out"


@dataclass
class Layer:
    id: str
    kind: str  # background | cutout | shape | text | illustration | logo | fx
    z_index: int = 0
    x: float = 0.5
    y: float = 0.5
    scale: float = 1.0
    rotation_deg: float = 0.0
    opacity: float = 1.0
    blend_mode: str = "normal"
    shadow: float = 0.0
    mask: str = "none"
    asset_id: str | None = None
    text: str | None = None
    rtl: bool = True
    params: dict[str, Any] = field(default_factory=dict)
    keyframes: list[Keyframe] = field(default_factory=list)


@dataclass
class Clip:
    id: str
    start: float
    end: float
    role: str = "develop"
    capability_id: str = "visual.collage_cutout"
    label: str = ""
    layers: list[Layer] = field(default_factory=list)
    transition_in: str = "cut"
    transition_out: str = "cut"
    asset_refs: list[str] = field(default_factory=list)
    params: dict[str, Any] = field(default_factory=dict)

    @property
    def duration(self) -> float:
        return round(max(0.0, self.end - self.start), 4)


@dataclass
class Track:
    id: str
    type: str
    exclusive: bool = False
    muted: bool = False
    gain_db: float = 0.0
    clips: list[Clip] = field(default_factory=list)


@dataclass
class Scene:
    id: str
    index: int
    start: float
    end: float
    role: str = "develop"
    narration: str = ""
    visual_goal: str = ""
    style_hint: str = "editorial"
    camera: dict[str, Any] = field(default_factory=dict)
    art_direction: dict[str, Any] = field(default_factory=dict)
    tracks: list[Track] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)

    @property
    def duration(self) -> float:
        return round(max(0.0, self.end - self.start), 4)


@dataclass
class Project:
    schema_version: str = SCHEMA_VERSION
    project_id: str = "untitled"
    title: str = ""
    topic: str = ""
    language: str = "ar"
    rtl: bool = True
    width: int = DEFAULT_WIDTH
    height: int = DEFAULT_HEIGHT
    fps: int = DEFAULT_FPS
    duration: float = 0.0
    template: str = "pro"
    style: str = "default"
    voice_id: str = ""
    music_enabled: bool = False
    brand_palette: dict[str, str] = field(default_factory=lambda: {
        "green": "#7FE35A",
        "green_mid": "#5EC93B",
        "green_dark": "#4BB42A",
        "bg_top": "#15311B",
        "bg_mid": "#0B1A0E",
        "bg_deep": "#050805",
        "chalk": "#EAF3E6",
        "ink": "#07140A",
        "logo_green": "#62A939",
    })
    assets: dict[str, dict[str, Any]] = field(default_factory=dict)
    scenes: list[Scene] = field(default_factory=list)
    audio_tracks: list[Track] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def fingerprint(self) -> str:
        raw = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:16]

    def save(self, path: str | Path) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return out


def project_from_dict(data: dict[str, Any]) -> Project:
    def _layer(raw: dict[str, Any]) -> Layer:
        kfs = [Keyframe(**k) for k in raw.get("keyframes", [])]
        return Layer(**{**raw, "keyframes": kfs})

    def _clip(raw: dict[str, Any]) -> Clip:
        layers = [_layer(l) for l in raw.get("layers", [])]
        return Clip(**{**raw, "layers": layers})

    def _track(raw: dict[str, Any]) -> Track:
        clips = [_clip(c) for c in raw.get("clips", [])]
        return Track(**{**raw, "clips": clips})

    scenes = [
        Scene(**{**s, "tracks": [_track(t) for t in s.get("tracks", [])]})
        for s in data.get("scenes", [])
    ]
    audio_tracks = [_track(t) for t in data.get("audio_tracks", [])]
    kwargs = {k: v for k, v in data.items() if k not in {"scenes", "audio_tracks"}}
    return Project(**kwargs, scenes=scenes, audio_tracks=audio_tracks)


def load_project(path: str | Path) -> Project:
    return project_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def validate_project(project: Project) -> list[str]:
    """Return a list of validation error strings (empty list means valid)."""
    issues: list[str] = []
    if project.schema_version != SCHEMA_VERSION:
        issues.append(f"Unsupported schema_version: {project.schema_version}")
    if project.width <= 0 or project.height <= 0:
        issues.append(f"Invalid canvas size: {project.width}x{project.height}")
    if project.fps <= 0:
        issues.append(f"Invalid fps: {project.fps}")
    if project.duration < 0:
        issues.append(f"Negative project duration: {project.duration}")
    if project.language.startswith("ar") and not project.rtl:
        issues.append("Arabic project must have rtl=True")

    prev_end = -1e-6
    for s in project.scenes:
        if s.end < s.start:
            issues.append(f"Scene {s.id}: end ({s.end}) < start ({s.start})")
        if s.start < prev_end - 0.05:
            issues.append(f"Scene {s.id}: overlaps previous scene ({s.start} < {prev_end})")
        prev_end = max(prev_end, s.end)

        for tr in s.tracks:
            if tr.type not in TRACK_TYPES:
                issues.append(f"Scene {s.id}/{tr.id}: unknown track type '{tr.type}'")
            last_clip_end = -1e-6
            for cl in tr.clips:
                if cl.end < cl.start:
                    issues.append(f"Clip {cl.id}: end ({cl.end}) < start ({cl.start})")
                if cl.transition_in not in TRANSITIONS:
                    issues.append(f"Clip {cl.id}: unknown transition_in '{cl.transition_in}'")
                if cl.transition_out not in TRANSITIONS:
                    issues.append(f"Clip {cl.id}: unknown transition_out '{cl.transition_out}'")
                if tr.exclusive and cl.start < last_clip_end - 0.02:
                    issues.append(f"Track {tr.id}: overlapping clips on exclusive track at '{cl.id}'")
                last_clip_end = max(last_clip_end, cl.end)
                for lyr in cl.layers:
                    if lyr.blend_mode not in BLEND_MODES:
                        issues.append(f"Layer {lyr.id}: invalid blend_mode '{lyr.blend_mode}'")
                    if not (0.0 <= lyr.opacity <= 1.0):
                        issues.append(f"Layer {lyr.id}: opacity out of [0,1]: {lyr.opacity}")
                    if project.language.startswith("ar") and lyr.kind == "text" and not lyr.rtl:
                        issues.append(f"Layer {lyr.id}: Arabic text layer must set rtl=True")
                    for kf in lyr.keyframes:
                        if kf.easing not in EASINGS:
                            issues.append(f"Layer {lyr.id}: unknown easing '{kf.easing}'")

    # Single-voice invariant (AGENTS.md rule 6)
    voice_tracks = [t for t in project.audio_tracks if t.id == "voice" and not t.muted]
    if len(voice_tracks) > 1:
        issues.append("Multiple active voice tracks violate single-voice rule")

    return issues


def from_reel_config(cfg: dict[str, Any], *, project_id: str | None = None) -> Project:
    """Adapt an existing Readers Mix config.json dict into a validated Project IR."""
    storyboard = cfg.get("_v4_storyboard") or {}
    beats = storyboard.get("beats") or cfg.get("scenes") or []
    fps = int(cfg.get("fps") or DEFAULT_FPS)
    dur = float(cfg.get("dur") or cfg.get("duration") or 0.0)
    scenes: list[Scene] = []
    assets: dict[str, dict[str, Any]] = {}
    t_cursor = 0.0

    import collage
    catalog = collage.catalog()
    timing = sorted({str(s.get("timing_source") or "unspecified")
                     for s in (cfg.get("_tts") or {}).get("scenes", [])})
    for idx, beat in enumerate(beats):
        if not isinstance(beat, dict):
            continue
        b_start = float(beat.get("start", t_cursor))
        if "end" in beat:
            b_end = float(beat["end"])
        else:
            b_dur = float(beat.get("dur", beat.get("duration", 3.0)))
            b_end = b_start + max(0.2, b_dur)
        t_cursor = b_end
        ad = beat.get("art_direction") or {}
        tools = {key: value for key, value in ad.items() if key in REGISTRY}
        intent = beat.get("teaching_intent") or {}
        primary = next((key for key in ("data.map_focus", "data.geometry_build", "anim.verb_cue")
                        if key in tools), "fx.editorial_card")
        plan = ad.get("layers", [])
        role = str(beat.get("editorial_role") or beat.get("role") or ("hook" if idx == 0 else "develop"))
        narration = str(beat.get("text_span") or beat.get("narr") or beat.get("text") or beat.get("narration") or beat.get("line") or "").strip()
        visual_goal = str(beat.get("visual") or beat.get("metaphor") or beat.get("kind") or "editorial")

        vis_layers: list[Layer] = [
            Layer(id=f"s{idx}_bg", kind="background", z_index=0, x=0.5, y=0.5, scale=1.0),
        ]
        asset_refs: list[str] = []
        for field in ("photo", "alternate_photo"):
            photo = beat.get(field)
            if not photo:
                continue
            aid = photo["id"]
            asset_refs.append(aid)
            assets[aid] = dict(photo["credit"], id=aid, source_library="job")
            vis_layers.append(Layer(id=f"s{idx}_{field}", kind="photo", asset_id=aid,
                                    params={"regional": photo["regional"], "scope": photo.get("scope",""), "fit": "cover"}))
        for p_idx, piece in enumerate(beat.get("collage") or []):
            if not isinstance(piece, dict) or not piece.get("id"):
                continue
            aid = str(piece["id"])
            asset_refs.append(aid)
            at = max(b_start, min(b_end, float(piece.get("at", b_start))))
            entry = catalog.get(aid, {})
            assets.setdefault(aid, {"id": aid, "source_library": "assets/collage",
                                    "verified": aid in catalog, **entry})
            layer = plan[p_idx] if p_idx < len(plan) else {}
            vis_layers.append(Layer(
                id=f"s{idx}_cut_{p_idx}",
                kind="cutout",
                z_index=10 + p_idx,
                x=(540 + layer["x"])/1080 if layer else float(piece.get("x", 0.5)),
                y=(938 + layer["y"])/1920 if layer else float(piece.get("y", 0.55)),
                scale=float(piece.get("scale", 1.0)),
                rotation_deg=float(layer.get("rotation", piece.get("rotate", 0.0))),
                mask=layer.get("mask", "none"),
                params=dict(layer),
                shadow=0.9,
                asset_id=aid,
                keyframes=([Keyframe(t=t, prop="scale", value=v, easing="cubic_out")
                            for t, v in layer["keys"]] +
                           [Keyframe(t=t, prop="pan_x_px", value=v, easing="linear")
                            for t, v in layer.get("pan", [])]) if layer else [
                    Keyframe(t=at, prop="scale", value=0.88, easing="back_out"),
                    Keyframe(t=min(b_end, at + 0.34), prop="scale", value=float(piece.get("scale", 1.0)), easing="cubic_out"),
                ],
            ))

        text_layers: list[Layer] = []
        if narration:
            text_layers.append(Layer(
                id=f"s{idx}_txt_main",
                kind="text",
                z_index=50,
                x=0.5,
                y=0.22,
                text=beat.get("headline") or narration,
                rtl=True,
                params={"safe_zone": True, "timing_sources": timing, **ad.get("heading", {})},
            ))

        tracks = [
            Track(
                id=f"s{idx}_visual",
                type="visual",
                exclusive=True,
                clips=[Clip(
                    id=f"s{idx}_vis_clip",
                    start=round(b_start, 3),
                    end=round(b_end, 3),
                    role=role,
                    capability_id="comp.photo" if beat.get("photo") else "data.collage_cutout" if asset_refs else primary,
                    params={"renderer": intent.get("renderer"), "skills": intent.get("skills", [])}
                           if tools else {},
                    label=visual_goal,
                    layers=vis_layers,
                    transition_in=(beat.get("art_direction") or {}).get("transition", "cut"),
                    asset_refs=asset_refs,
                )],
            ),
            Track(
                id=f"s{idx}_typo",
                type="typography",
                exclusive=False,
                clips=[Clip(
                    id=f"s{idx}_txt_clip",
                    start=round(b_start, 3),
                    end=round(b_end, 3),
                    role=role,
                    capability_id="typo.word_sync_reveal",
                    label="narration",
                    layers=text_layers,
                )] if text_layers else [],
            ),
        ]

        scenes.append(Scene(
            id=f"scene_{idx:02d}",
            index=idx,
            start=round(b_start, 3),
            end=round(b_end, 3),
            role=role,
            narration=narration,
            visual_goal=visual_goal,
            style_hint=str(ad.get("style") or ad.get("polarity") or cfg.get("style") or "editorial"),
            art_direction=dict(beat.get("art_direction") or {}),
            camera={
                "move": (beat.get("art_direction") or {}).get("camera_move", "push_in"),
                "keys": ad.get("camera_keys", []),
                "zoom_start": ad["camera_keys"][0][2] if ad.get("camera_keys") else 1.0,
                "zoom_end": ad["camera_keys"][-1][2] if ad.get("camera_keys") else 1.06,
                "parallax": True,
                "parallax_depth": (beat.get("art_direction") or {}).get("parallax_depth", 0.65),
                "easing": "ease_in_out",
            },
            tracks=tracks,
            capabilities=[c.capability_id for tr in tracks for c in tr.clips]
                         + [key for key in tools if key != primary]
                         + (["comp.art_direction", "cam.zoom_drift", "comp.mask_clip"] if plan else []),
        ))

    if dur <= 0.0 and scenes:
        dur = scenes[-1].end

    music_name = str(cfg.get("music") or "none").strip().lower()
    music_enabled = music_name not in {"", "none", "off", "false", "0"}

    audio_tracks = [
        Track(
            id="voice",
            type="audio",
            exclusive=True,
            muted=False,
            gain_db=0.0,
            clips=[Clip(
                id="voice_main",
                start=0.0,
                end=round(dur, 3),
                role="narration",
                capability_id="audio.voice_master",
                label=str(cfg.get("voice") or "default"),
            )],
        ),
        Track(
            id="music",
            type="audio",
            exclusive=True,
            muted=not music_enabled,
            gain_db=-18.0,
            clips=[Clip(
                id="music_bed",
                start=0.0,
                end=round(dur, 3),
                role="bed",
                capability_id="audio.music_duck",
                label=music_name,
            )] if music_enabled else [],
        ),
        Track(
            id="sfx",
            type="audio",
            exclusive=False,
            muted=(str(cfg.get("sfx", "soft")).lower() in {"none", "off", "0", "false"}),
            gain_db=-12.0,
            clips=[Clip(id=f"cue_{i}", start=e["t"], end=min(dur, e["t"]+.05),
                        role="cue", label=e["k"], capability_id="audio.sfx")
                   for i, e in enumerate(cfg.get("_render_cues", [])) if 0 <= e["t"] < dur],
        ),
    ]

    return Project(
        project_id=project_id or str(cfg.get("job_id") or cfg.get("id") or "rm_project"),
        title=str(cfg.get("title") or cfg.get("topic") or "").strip(),
        topic=str(cfg.get("topic") or cfg.get("title") or "").strip(),
        language="ar",
        rtl=True,
        width=DEFAULT_WIDTH,
        height=DEFAULT_HEIGHT,
        fps=fps,
        duration=round(dur, 3),
        template=str(cfg.get("template") or "pro"),
        style=str(cfg.get("style") or "default"),
        voice_id=str(cfg.get("voice") or ""),
        music_enabled=music_enabled,
        assets=assets,
        scenes=scenes,
        audio_tracks=audio_tracks,
        metadata={
            "source_template": str(cfg.get("template") or "pro"),
            "has_v4_storyboard": bool(storyboard),
            "scene_count": len(scenes),
            "timing_sources": timing,
            "visual_style": storyboard.get("visual_style"),
        },
    )
