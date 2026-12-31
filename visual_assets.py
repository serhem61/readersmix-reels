"""Pinned local visual catalog. Trial assets never enter production automatically."""
from __future__ import annotations
import hashlib
import json
import re
import struct
from pathlib import Path

ROOT=Path(__file__).resolve().parent
LIBRARY=ROOT/"assets/visual/library.json"
LICENSES={"CC0-1.0","MIT","Apache-2.0"}
ALLOW_TRIAL={"mesh2motion.bird"}

def load_library(root=ROOT,verify=False):
    root=Path(root).resolve()
    data=json.loads((root/"assets/visual/library.json").read_text(encoding="utf-8"))
    if data.get("schema_version")!=1:
        raise ValueError("Invalid visual catalog schema")
    files={}
    for item in data["files"]:
        rel=item["path"]
        p=(root/rel).resolve()
        if (not p.is_relative_to(root) or not rel.startswith(("assets/visual/","templates/vendor/three/"))
                or rel in files or item["license"] not in LICENSES
                or not re.fullmatch("[0-9a-f]{40}",item["ref"]) or not re.fullmatch("[0-9a-f]{40}",item["blob"])
                or not 0<item["bytes"]<=2_000_000):
            raise ValueError("Unapproved file")
        if verify:
            raw=p.read_bytes()
            blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            if len(raw)!=item["bytes"] or blob!=item["blob"]:
                raise ValueError("Asset integrity mismatch")
            if rel.endswith(".glb"):
                check_glb(raw)
        files[rel]=item
    seen=set()
    from creative_skills import load_registry
    skill_ids={x["id"] for x in load_registry()["capabilities"]}
    for asset in data["assets"]:
        aid=asset["id"]
        if aid in seen or asset["network"] is not False or asset["license"] not in LICENSES:
            raise ValueError("Unapproved asset")
        if asset["state"] not in {"trial","quarantined"} or not asset["paths"]:
            raise ValueError("Unapproved asset state")
        if any(p not in files or files[p]["license"]!=asset["license"] for p in asset["paths"]):
            raise ValueError("Missing provenance")
        if asset["state"]=="trial" and (aid not in ALLOW_TRIAL or asset["skill"] not in skill_ids):
            raise ValueError("Unapproved trial renderer")
        if asset["state"]=="quarantined" and any(Path(p).suffix not in {".txt",".json"} for p in asset["paths"]):
            raise ValueError("Executable template not quarantined")
        seen.add(aid)
    return data

def check_glb(raw):
    if len(raw)<20 or struct.unpack_from("<4sII",raw)!=(b"glTF",2,len(raw)):
        raise ValueError("Invalid GLB")
    n,kind=struct.unpack_from("<I4s",raw,12)
    if kind!=b"JSON" or n>len(raw)-20:
        raise ValueError("Invalid GLB JSON")
    obj=json.loads(raw[20:20+n])
    if any("uri" in x for key in ("buffers","images") for x in obj.get(key,[])):
        raise ValueError("GLB external or embedded URI disallowed")
    if set(obj.get("extensionsUsed",[]))-{"EXT_meshopt_compression"}:
        raise ValueError("Unapproved GLB extension")

def find_assets(subject,motion,*,trial=False,library=None):
    data=library if library is not None else load_library()
    return [a for a in data["assets"] if trial and a["state"]=="trial"
            and a["id"] in ALLOW_TRIAL and a["subject"]==subject and motion in a["motions"]]

def select_trial_assets(cfg,*,enabled=False):
    """A trusted benchmark caller must explicitly enable trial; match actual narrated action."""
    from creative_brain import offline_animation
    library=load_library(verify=True) if enabled else None
    selected=[]
    for i,s in enumerate(cfg.get("scenes") or []):
        s.pop("_visual_asset_id",None)
        if not enabled or not s.get("_use_animation"):
            continue
        local=offline_animation(s)
        chars=(s.get("animation") or {}).get("characters") or []
        acts=(s.get("animation") or {}).get("actions") or []
        if not local or len(chars)!=1 or len(acts)!=1 or chars[0].get("label"):
            continue
        kind,action=chars[0].get("kind"),acts[0].get("action")
        if (local["characters"][0]["kind"],local["actions"][0]["action"])!=(kind,action):
            continue
        found=find_assets(kind,action,trial=True,library=library)
        if found:
            s["_visual_asset_id"]=found[0]["id"]
            selected.append({"scene":i,"id":found[0]["id"],"skill":found[0]["skill"],"motion":action})
    return selected
