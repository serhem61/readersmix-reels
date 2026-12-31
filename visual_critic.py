"""Advisory pixel-based visual diagnostics, not a predictor of audience retention."""
from __future__ import annotations

import math
import numpy as np


def inspect_visual_frames(frames, beats=(), fps=5):
    """Measure actual decoded pixels in the hero region, excluding UI/text margins.

    A low-detail or near-duplicate warning is an invitation to inspect the frame,
    not a proof of bad design. Identical intentional beats are not penalized.
    """
    arr = np.asarray(frames)
    if arr.ndim != 3 or len(arr) == 0 or arr.shape[1] < 80 or arr.shape[2] < 60:
        return {"samples": [], "low_detail": [], "near_duplicates": [], "repeated_layouts": []}
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("Invalid sample fps")
    h, w = arr.shape[1:]
    # Relative bounds approximate the hero area of the 1080x1920 template.
    # This excludes most kinetic headline and caption areas.
    crop = arr[:, int(h*.31):int(h*.70), int(w*.10):int(w*.90)]
    samples = []
    low = []
    duplicate = []
    previous = None
    repeated_layouts = []
    for i, beat in enumerate(beats):
        if not isinstance(beat, dict) or beat.get("is_cta") or beat.get("metaphor") == "cta_arcs":
            previous = None
            continue
        try:
            start, end = float(beat["start"]), float(beat["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end):
            continue
        time = (start + end) / 2
        index = int(round(time*fps))
        if index >= len(crop):
            continue
        hero = crop[index].astype(np.float32, copy=False)
        # Count tiles with genuine local variation, rather than DOM bounding area.
        tiles = [tile for row in np.array_split(hero, 6, axis=0)
                 for tile in np.array_split(row, 6, axis=1)]
        mask = np.array([np.std(tile) >= 12 for tile in tiles], dtype=bool)
        detail = float(np.mean(mask))
        contrast = float(np.std(hero))
        identity = str(beat.get("composition_id") or beat.get("metaphor") or "")
        entry = {"beat": i, "t": round(time, 3), "visual": identity,
                 "contrast": round(contrast, 2), "detail_tile_fraction": round(detail, 3)}
        samples.append(entry)
        if detail < .12 and contrast < 12:
            low.append(i)
        if previous and identity and previous[0] and identity != previous[0]:
            delta = float(np.mean(np.abs(hero - previous[1])))
            entry["difference_from_previous"] = round(delta, 2)
            if delta < 2.5:
                duplicate.append([previous[2], i])
            union = np.count_nonzero(mask | previous[3])
            if union >= 4 and delta >= 2.5:
                overlap = np.count_nonzero(mask & previous[3]) / union
                if overlap >= .85:
                    repeated_layouts.append([previous[2], i])
        previous = (identity, hero, i, mask)
    return {"samples": samples, "low_detail": low, "near_duplicates": duplicate, "repeated_layouts": repeated_layouts}


def advisory_checks(report):
    if not report["samples"]:
        return []
    low, dup = report["low_detail"], report["near_duplicates"]
    layouts = report.get("repeated_layouts", [])
    return [
        ("repeated hero layout", "WARN" if layouts else "PASS",
         f"similar detail placement: {layouts}" if layouts else "no similar adjacent distinct layouts"),
        ("hero pixel detail", "WARN" if low else "PASS",
         f"low-detail beats: {low}" if low else "no extremely low-detail sampled beats"),
        ("distinct scene pixel change", "WARN" if dup else "PASS",
         f"near-identical different visual beats: {dup}" if dup else "no near-identical distinct sampled beats"),
    ]
