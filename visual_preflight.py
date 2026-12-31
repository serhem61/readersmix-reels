"""Bounded, offline browser preflight for actual rendered scene geometry."""
from __future__ import annotations

import copy
import math

TARGETS = frozenset({"memory_decay", "active_recall", "spaced_review",
                     "attention_conflict", "recall_comparison", "device_security", "saving_wallet", "historical_records", "pendulum_motion", "cube_rotation", "world_geography"})
GEOMETRY = """() => {
    const el = document.querySelector('#v4-slot-curr [data-composed-scene], #v4-slot-curr [data-narrative-scene]');
    if (!el || el.getClientRects().length === 0 || getComputedStyle(document.getElementById('v4-camera')).display === 'none') return null;
    const b = el.getBBox(), m = el.getScreenCTM();
    if (!m || b.width <= 0 || b.height <= 0) return null;
    const pts = [[b.x,b.y],[b.x+b.width,b.y],[b.x,b.y+b.height],[b.x+b.width,b.y+b.height]]
        .map(([x,y])=>new DOMPoint(x,y).matrixTransform(m));
    const xs=pts.map(p=>p.x), ys=pts.map(p=>p.y);
    return {x:Math.min(...xs),y:Math.min(...ys),w:Math.max(...xs)-Math.min(...xs),
            h:Math.max(...ys)-Math.min(...ys),texts:window.getTextSafetyBoxes().boxes};
}"""


def geometry_risk(sample):
    if not isinstance(sample, dict):
        return None
    x,y,w,h = (sample[k] for k in ("x","y","w","h"))
    if not all(math.isfinite(v) for v in (x,y,w,h)) or w<=0 or h<=0:
        return None
    # Bounding-box area outside the content region; not a pixel-accurate mask.
    inside = max(0,min(x+w,1020)-max(x,60))*max(0,min(y+h,1565)-max(y,312))
    outside = max(0,1-inside/(w*h))
    overlap = 0.0
    for box in sample.get("texts", []):
        tx,ty,tw,th=(box[k] for k in ("x","y","w","h"))
        if box.get("clipped") or tx<60 or tx+tw>1020 or ty<312 or ty+th>1565:
            return None
        area=max(0,min(x+w,tx+tw)-max(x,tx))*max(0,min(y+h,ty+th)-max(y,ty))
        overlap=max(overlap,area/max(1,tw*th))
    return max(outside, overlap)


def accept_fit(before, after):
    """Require an improvement at sampled times and no sample regression."""
    if not before or len(before)!=len(after) or any(v is None for v in before+after):
        return False
    return (max(before)>=.08 and max(after)<=.04 and
            all(a<=b+.005 for b,a in zip(before,after)))


def prioritize_targets(targets, experience):
    """Spend the bounded repair budget first on historically repairable scenes.
    Evidence requires at least five distinct recorded attempts; retain exploration.
    Only ordering changes, never semantic routing or repair acceptance.
    """
    def priority(item):
        index, beat = item
        visual = beat.get("composition_id") or beat.get("metaphor")
        row = experience.get(visual, {})
        n, good = row.get("attempts", 0), row.get("accepted", 0)
        score = (good+2)/(n+4) if n >= 5 and 0 <= good <= n else .5
        return (-score, index)
    ordered = sorted(targets, key=priority)
    # Reserve two slots for chronological exploration if the cap is exceeded.
    if len(ordered)>8:
        head=ordered[:6]
        used={i for i,_ in head}
        return head+[item for item in targets if item[0] not in used]
    return ordered


def preflight(cfg, open_page, playwright, experience=None):
    """At most eight eligible beats, three times each, one compact candidate.
    Never changes text, timeline, audio, semantic objects, or non-target scenes.
    """
    beats=(cfg.get("_v4_storyboard") or {}).get("beats") or []
    if cfg.get("template")!="pro" or cfg.get("resolved_style")=="animated_characters":
        return []
    targets=[(i,b) for i,b in enumerate(beats)
             if not b.get("is_cta") and (b.get("composition_id") or b.get("metaphor")) in TARGETS
             and float(b.get("dur",0))>=1.5]
    targets=prioritize_targets(targets, experience or {})[:8]
    if not targets:
        return []
    report=[]
    accepted=[]
    browser=None
    try:
        with playwright() as p:
            browser,page,errors=open_page(p,copy.deepcopy(cfg))
            page.evaluate("document.fonts.ready")
            for i,beat in targets:
                times=[beat["start"]+beat["dur"]*q for q in (.34,.60,.85)]
                def measure():
                    values=[]
                    for t in times:
                        page.evaluate("(t)=>setT(t)",t)
                        values.append(geometry_risk(page.evaluate(GEOMETRY)))
                    return values
                def set_fit(value):
                    page.evaluate("""([i,value])=>{
                        const b=window.CFG._v4_storyboard.beats[i];
                        if(value) b.visual_fit=value; else delete b.visual_fit;
                    }""",[i,value])
                before=measure()
                if any(v is None for v in before) or max(before)<.08:
                    continue
                set_fit("compact")
                after=measure()
                ok=accept_fit(before,after)
                set_fit(None)
                report.append({"beat":i,"visual":beat.get("composition_id") or beat.get("metaphor"),
                               "accepted":ok,"before":before,"after":after})
                if ok:
                    accepted.append(i)
            if errors:
                print('[WARN] Visual preflight browser errors; preserving baseline.')
                return []
            browser.close()
            browser=None
    except Exception as exc:
        # Fail closed: baseline configuration remains untouched.
        print(f'[WARN] Visual preflight unavailable ({type(exc).__name__}); preserving baseline.')
        return []
    finally:
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
    for i in accepted:
        beats[i]["visual_fit"]="compact"
    return report
