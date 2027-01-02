"""Narration-grounded editorial scenes, independent of the icon catalog.

The model may suggest a treatment using the existing writer call. It cannot
supply executable markup, chart values, invented labels or unsupported links.
"""
from __future__ import annotations
import re

KINDS={"statement","contrast","sequence","proportions"}
SPECIAL={"memory_decay","active_recall","spaced_review"}
CONTRAST=re.compile(r"\s+(?:ولكن|لكن|بل|بدلا من|بدلاً من|بدلًا من|وليس|مقابل|whereas|but|rather than|versus)\s+",re.I)
SEQUENCE=re.compile(r"\s+(?:ثم|وبعد ذلك|بعد ذلك|then|after that)\s+",re.I)


def _clean(text):
    return " ".join(str(text or "").split()).strip(" ،,؛;")

def _short(text):
    return bool(text) and len(text)<=95 and len(text.split())<=16

def validate_hint(value):
    if not isinstance(value,dict) or not isinstance(value.get("kind"),str) or value["kind"] not in KINDS:
        return None
    labels=value.get("phrases")
    if not isinstance(labels,list) or not 1<=len(labels)<=3 or not all(isinstance(s,str) for s in labels):
        return None
    labels=[_clean(s) for s in labels]
    if not all(_short(s) for s in labels):
        return None
    return {"kind":value["kind"],"phrases":labels}

def _grounded(labels,text):
    from director import _phrase_key, quantities_supported
    source=" "+_phrase_key(text)+" "
    cursor=0
    for label in labels:
        key=" "+_phrase_key(label)+" "
        if not key.strip() or not quantities_supported(label,text):
            return False
        i=source.find(key,cursor)
        if i<0:
            return False
        cursor=i+len(key)-1
    return True

def _relation(text,pattern,kind):
    matches=list(pattern.finditer(text))
    if len(matches)!=1:
        return None
    m=matches[0]
    left,right=_clean(text[:m.start()]),_clean(text[m.end():])
    if _short(left) and _short(right) and _grounded([left,right],text):
        return {"kind":kind,"phrases":[left,right],"connector":m.group().strip()}
    return None

def _proportions(text):
    from director import _quantity_tokens, quantities_supported, normalize_ar
    # Each number must be explicitly a percentage, attached to its own
    # spoken phrase. Never infer a complement from a shorthand ratio.
    p=re.compile(r"(?<![\w.,٫])(?:[-−]?\d+(?:[.٫]\d+)?|[^\W\d_]+)\s*(?:[%٪]|بالمئة|بالمائة|بالمية|في المئة|في المائة|في المية|percent)(?!\w)",re.I)
    hits=list(p.finditer(text))
    if len(hits)!=2 or text[:hits[0].start()].strip().endswith(("لا","ليس","لم")):
        return None
    if set(normalize_ar(text).split()) & {"لا","ليس","ليست","لن","لم","not","never","اذا","لو","if","unless"}:
        return None
    first=_clean(text[:hits[1].start()])
    second=_clean(text[hits[1].start():])
    # Retain the actual spoken labels, including any connecting verb.
    if not all(_short(x) and re.search(r"[^\W\d_]",x) for x in (first,second)):
        return None
    if not _grounded([first,second],text):
        return None
    values=[]
    for label in (first,second):
        ns=[q for q in _quantity_tokens(label) if q["kind"]=="number"]
        if len(ns)!=1 or not ns[0]["percent"]:
            return None
        try: n=float(ns[0]["value"])
        except ValueError: return None
        if not 0<=n<=100 or not quantities_supported(label,text):
            return None
        values.append(n)
    return {"kind":"proportions","phrases":[first,second],"values":values}

def physical_demonstration(beat):
    text = _clean(beat.get("text_span"))
    # Explicit physical mechanisms should remain visual rather than become a
    # typography slide. The known scene recipes and actual animations win above.
    from director import normalize_ar
    literal = {
        "heart_pulse": ("القلب ينبض","نبض القلب","heart beats","heartbeat"),
        "neurons": ("الخلايا العصبيه","الخليه العصبيه","neurons"),
        "brain": ("الدماغ","تشريح المخ","brain anatomy"),
        "battery_charge": ("شحن البطاريه","battery charging"),
        "gears": ("تروس تدور","دوران التروس","gears rotate"),
        "magnet": ("المغناطيس يجذب","magnetic attraction"),
        "seed_tree": ("تنبت البذره","نمو النبات","seed germination"),
        "water_ripples": ("تموجات الماء","water ripples"),
    }
    phrase=" "+normalize_ar(text)+" "
    return any(" "+normalize_ar(x)+" " in phrase for x in literal.get(beat.get("metaphor"),()))


def plan_editorial(beat,scene,index):
    if beat.get("is_cta") or scene.get("_use_animation") or beat.get("composition_id") or beat.get("metaphor") in SPECIAL:
        return None
    text=_clean(beat.get("text_span"))
    if not text or beat.get("dur",0)<1.2:
        return None
    for design in (_proportions(text),_relation(text,CONTRAST,"contrast"),_relation(text,SEQUENCE,"sequence")):
        if design:
            return design
    # Preserve actual single verified statistical callout; no fabricated chart.
    if beat.get("metaphor")=="stat_callout":
        return None
    if physical_demonstration(beat):
        return None
    hint=validate_hint(beat.get("scene_design_hint"))
    if hint and hint["kind"]=="statement" and _grounded(hint["phrases"],text):
        # Model phrases must cover the whole spoken span, not omit qualifiers.
        from director import _phrase_key
        if _phrase_key(" ".join(hint["phrases"]))==_phrase_key(text):
            return {**hint,"treatment":"poster" if index%2==0 else "editorial"}
    parts=[_clean(s) for s in re.split(r"(?<=[،؛])\s+|(?<=[.!?؟])\s+(?!\d)",text) if _clean(s)]
    if 1<len(parts)<=3 and all(_short(s) for s in parts) and len(text)<=160:
        return {"kind":"statement","phrases":parts,"treatment":"poster" if index%2==0 else "editorial"}
    if _short(text):
        return {"kind":"statement","phrases":[text],"treatment":"poster" if index%2==0 else "editorial"}
    return None

def illustration_for(design, text):
    """Only select reviewed schematic relationships supported by the full beat.
    Counts of decorative marks are not measured quantities or graph values.
    """
    from director import _phrase_key
    s=" "+_phrase_key(text)+" "
    def has(*terms):
        return any(" "+_phrase_key(t)+" " in s for t in terms)
    if design["kind"]=="statement" and has("تعمل","العمل","work") and has("ليل نهار","طوال اليوم","ساعات","all day") and has("لا تنتج","بلا نتيجه","دون نتيجه","no results"):
        return "workload_question"
    if design["kind"]=="sequence" and has("تشتت طاقتك","تشتت الانتباه","distraction") and has("مهمه واحده","هدف واحد","single task"):
        return "focus_convergence"
    if design["kind"]=="statement" and has("ركز","التركيز","focus") and has("الاثر الاكبر","الاهم","اولويه","priority"):
        return "priority_choice"
    if design["kind"]=="sequence" and has("اقرا","قراءه","read") and has("اشرحها","اشرح","explain"):
        return "read_explain"
    if design["kind"]=="contrast" and has("التشفير","encryption") and has("لا يحذف البيانات","does not delete data") and has("قراءتها","read"):
        return "encrypted_records"
    return None

def attach_editorial(cfg,beats):
    if cfg.get("template") != "pro":
        return
    scenes=cfg.get("scenes") or []
    used_statement = False
    for i,b in enumerate(beats):
        design=plan_editorial(b,scenes[b["scene_index"]],i)
        if design:
            illustration=illustration_for(design,b["text_span"])
            if illustration:
                design["illustration"]=illustration
            if design["kind"] == "statement":
                if illustration:
                    design["kind"] = "illustrated"
                elif used_statement or len(b["text_span"].split()) > 6:
                    continue
                else:
                    used_statement = True
            b["scene_design"]=design
            b["sfx"]=b.get("sfx",[])[:1]
