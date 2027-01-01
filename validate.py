"""Readers Mix engine v2 — Config validation (Arabic + English errors & warnings)."""
from pathlib import Path
import styles

VALID_TEMPLATES = {"physics", "stick", "formats", "explainer", "pro"}
VALID_PRO_SCENE_TYPES = {"hook", "image", "stat", "compare", "checklist", "quote", "icon", "cta"}
VALID_FORMATS = {"countdown", "myth", "quote"}
VALID_PACKS = {"money", "discipline", "mind"}
VALID_SFX = {"soft", "minimal", "off"}
VALID_EXPLAINER_LAYS = {"duo", "solo", "split", "word", "cta"}
MUSIC_MODES = {"cinematic", "upbeat", "tension", "ambient", "lofi", "pad", "synth", "off", "none", "auto"}
VALID_STYLES = styles.VALID_STYLES


class ConfigError(ValueError):
    """Raised when a reel config is invalid."""


def resolve_asset(raw_path, cfg_dir, root_dir):
    """Resolve an asset path relative to the config file first, then engine ROOT."""
    p = Path(raw_path)
    if p.is_absolute():
        return p
    rel_cfg = (Path(cfg_dir) / p).resolve()
    if rel_cfg.exists():
        return rel_cfg
    rel_root = (Path(root_dir) / p).resolve()
    if rel_root.exists():
        return rel_root
    return rel_cfg


def _non_empty_str(v):
    return isinstance(v, str) and bool(v.strip())


def validate_config(cfg, cfg_path=None, root_dir=None):
    """Validate config dict. Returns (errors, warnings). Does not mutate cfg."""
    errors = []
    warnings = []
    cfg_dir = Path(cfg_path).resolve().parent if cfg_path else Path.cwd()
    root = Path(root_dir).resolve() if root_dir else Path(__file__).resolve().parent

    if not isinstance(cfg, dict):
        return ["خطأ: ملف الإعداد يجب أن يكون كائن JSON / Config must be a JSON object."], []

    if not _non_empty_str(cfg.get("name")):
        errors.append("حقل 'name' مطلوب ويجب أن يكون نصًا غير فارغ / Missing required non-empty string 'name'.")

    tmpl = cfg.get("template")
    if tmpl not in VALID_TEMPLATES:
        errors.append(
            f"قالب غير صالح '{tmpl}'. القوالب المتاحة: {sorted(VALID_TEMPLATES)} / "
            f"Invalid 'template'='{tmpl}'. Allowed: {sorted(VALID_TEMPLATES)}."
        )

    pack = cfg.get("pack", "mind")
    if pack not in VALID_PACKS:
        errors.append(
            f"حزمة صوت غير صالحة '{pack}'. المتاحة: {sorted(VALID_PACKS)} / "
            f"Invalid 'pack'='{pack}'. Allowed: {sorted(VALID_PACKS)}."
        )

    if "style" in cfg and cfg.get("style") is not None:
        st_norm = styles.normalize_style(cfg.get("style"))
        if st_norm not in VALID_STYLES:
            errors.append(
                f"نمط بصري غير صالح '{cfg.get('style')}'. المتاحة: {sorted(VALID_STYLES)} / "
                f"Invalid 'style'='{cfg.get('style')}'. Allowed: {sorted(VALID_STYLES)}."
            )

    sfx = cfg.get("sfx", "soft")
    if sfx not in VALID_SFX:
        errors.append(
            f"قيمة 'sfx' غير صالحة '{sfx}'. المتاحة: {sorted(VALID_SFX)} / "
            f"Invalid 'sfx'='{sfx}'. Allowed: {sorted(VALID_SFX)}."
        )

    grain = cfg.get("grain", 0)
    if not isinstance(grain, (bool, int, float)) or (not isinstance(grain, bool) and (grain < 0 or grain > 12)):
        errors.append("حقل 'grain' يجب أن يكون false/true أو رقمًا بين 0 و 12 / 'grain' must be bool or 0..12.")

    crf = cfg.get("crf", 22)
    if not isinstance(crf, (int, float)) or isinstance(crf, bool) or not (14 <= crf <= 32):
        errors.append("حقل 'crf' يجب أن يكون رقمًا بين 14 و 32 / 'crf' must be between 14 and 32.")

    # Optional voice path
    if cfg.get("voice"):
        vp = resolve_asset(cfg["voice"], cfg_dir, root)
        if not vp.exists():
            errors.append(
                f"ملف التعليق الصوتي غير موجود: {cfg['voice']} (بحثت في {vp}) / "
                f"Voice file not found: {cfg['voice']} (checked {vp})."
            )

    # Optional music setting: bool, mode name, or file path
    mus = cfg.get("music", True)
    if isinstance(mus, str) and mus.lower() not in MUSIC_MODES:
        mp = resolve_asset(mus, cfg_dir, root)
        if not mp.exists():
            errors.append(
                f"ملف الموسيقى غير موجود: {mus} (بحثت في {mp}) / "
                f"Music file not found: {mus} (checked {mp})."
            )
    elif not isinstance(mus, (bool, str)):
        errors.append(
            "حقل 'music' يجب أن يكون true/false أو 'cinematic'/'synth'/'off' أو مسار ملف صوتي / "
            "'music' must be bool, 'cinematic'/'synth'/'off', or an audio file path."
        )

    # Template-specific validation
    if tmpl in ("physics", "stick"):
        if not _non_empty_str(cfg.get("title")):
            errors.append(f"القالب '{tmpl}' يتطلب حقل 'title' / Template '{tmpl}' requires non-empty 'title'.")
        if not _non_empty_str(cfg.get("final")):
            errors.append(f"القالب '{tmpl}' يتطلب حقل 'final' / Template '{tmpl}' requires non-empty 'final'.")
        items = cfg.get("items")
        if not isinstance(items, list) or len(items) != 4 or not all(_non_empty_str(x) for x in items):
            got = len(items) if isinstance(items, list) else type(items).__name__
            errors.append(
                f"القالب '{tmpl}' يتطلب قائمة 'items' تحتوي على 4 نصوص بالضبط (الموجود: {got}) / "
                f"Template '{tmpl}' requires 'items' with exactly 4 non-empty strings (got {got})."
            )
        else:
            for idx, it in enumerate(items, 1):
                if len(it) > 45:
                    warnings.append(
                        f"العنصر {idx} طويل ({len(it)} حرفًا) وسيتم تصغير خطه تلقائيًا / "
                        f"Item {idx} is long ({len(it)} chars); auto-wrap/fit will shrink text."
                    )

    elif tmpl == "formats":
        fmt = cfg.get("format")
        if fmt not in VALID_FORMATS:
            errors.append(
                f"صيغة غير صالحة '{fmt}' في قالب formats. المتاحة: {sorted(VALID_FORMATS)} / "
                f"Invalid 'format'='{fmt}' for 'formats' template. Allowed: {sorted(VALID_FORMATS)}."
            )
        elif fmt == "countdown":
            if not _non_empty_str(cfg.get("title")):
                errors.append("صيغة 'countdown' تتطلب حقل 'title' / 'countdown' requires non-empty 'title'.")
            if not _non_empty_str(cfg.get("final")):
                errors.append("صيغة 'countdown' تتطلب حقل 'final' / 'countdown' requires non-empty 'final'.")
            items = cfg.get("items")
            if not isinstance(items, list) or not (3 <= len(items) <= 10) or not all(_non_empty_str(x) for x in items):
                got = len(items) if isinstance(items, list) else type(items).__name__
                errors.append(
                    f"صيغة 'countdown' تتطلب 3 إلى 10 عناصر في 'items' (الموجود: {got}) / "
                    f"'countdown' requires 3..10 non-empty strings in 'items' (got {got})."
                )
            else:
                for idx, it in enumerate(items, 1):
                    if len(it) > 55:
                        warnings.append(
                            f"العنصر {idx} طويل ({len(it)} حرفًا) / Countdown item {idx} is long ({len(it)} chars)."
                        )
        elif fmt == "myth":
            if not _non_empty_str(cfg.get("title")):
                errors.append("صيغة 'myth' تتطلب حقل 'title' / 'myth' requires non-empty 'title'.")
            if not _non_empty_str(cfg.get("final")):
                errors.append("صيغة 'myth' تتطلب حقل 'final' / 'myth' requires non-empty 'final'.")
            pairs = cfg.get("pairs")
            if (
                not isinstance(pairs, list)
                or not (2 <= len(pairs) <= 5)
                or not all(isinstance(p, list) and len(p) == 2 and _non_empty_str(p[0]) and _non_empty_str(p[1]) for p in pairs)
            ):
                got = len(pairs) if isinstance(pairs, list) else type(pairs).__name__
                errors.append(
                    f"صيغة 'myth' تتطلب 2 إلى 5 أزواج [خرافة، حقيقة] في 'pairs' (الموجود: {got}) / "
                    f"'myth' requires 2..5 [myth, truth] string pairs in 'pairs' (got {got})."
                )
            else:
                for idx, (m, tr) in enumerate(pairs, 1):
                    if len(m) > 85 or len(tr) > 85:
                        warnings.append(
                            f"الزوج {idx} طويل وقد يُصغّر الخط تلقائيًا / Myth pair {idx} is long; auto-fit will apply."
                        )
        elif fmt == "quote":
            if not _non_empty_str(cfg.get("text")):
                errors.append("صيغة 'quote' تتطلب حقل 'text' / 'quote' requires non-empty 'text'.")
            elif len(cfg["text"]) > 130:
                warnings.append(
                    f"نص الاقتباس طويل ({len(cfg['text'])} حرفًا) / Quote text is long ({len(cfg['text'])} chars)."
                )
            emph = cfg.get("emph", [])
            if not isinstance(emph, list) or not all(isinstance(x, int) and not isinstance(x, bool) for x in emph):
                errors.append("حقل 'emph' يجب أن يكون قائمة أعداد صحيحة / 'emph' must be a list of integers.")

    elif tmpl == "explainer":
        scenes = cfg.get("scenes")
        if not isinstance(scenes, list) or len(scenes) < 1:
            errors.append("قالب 'explainer' يتطلب قائمة 'scenes' غير فارغة / 'explainer' requires non-empty 'scenes' list.")
        else:
            for i, sc in enumerate(scenes, 1):
                if not isinstance(sc, dict):
                    errors.append(f"المشهد {i} يجب أن يكون كائن JSON / Scene {i} must be an object.")
                    continue
                if not _non_empty_str(sc.get("narr")):
                    errors.append(f"المشهد {i} ينقصه حقل 'narr' / Scene {i} missing non-empty 'narr'.")
                elif len(sc["narr"]) > 120:
                    warnings.append(
                        f"سرد المشهد {i} طويل ({len(sc['narr'])} حرفًا) / Scene {i} narration is long ({len(sc['narr'])} chars)."
                    )
                lay = sc.get("lay", "duo")
                if lay not in VALID_EXPLAINER_LAYS:
                    errors.append(
                        f"المشهد {i}: تخطيط غير صالح '{lay}'. المتاحة: {sorted(VALID_EXPLAINER_LAYS)} / "
                        f"Scene {i}: invalid 'lay'='{lay}'. Allowed: {sorted(VALID_EXPLAINER_LAYS)}."
                    )
                if lay == "split":
                    if not _non_empty_str((sc.get("left") or {}).get("t")) or not _non_empty_str((sc.get("right") or {}).get("t")):
                        errors.append(f"المشهد {i} (split) يتطلب left.t و right.t / Scene {i} (split) requires left.t and right.t.")
                elif lay == "word":
                    if not _non_empty_str((sc.get("word") or {}).get("t")):
                        errors.append(f"المشهد {i} (word) يتطلب word.t / Scene {i} (word) requires word.t.")
                elif lay == "cta":
                    if not _non_empty_str((sc.get("cta") or {}).get("t")):
                        errors.append(f"المشهد {i} (cta) يتطلب cta.t / Scene {i} (cta) requires cta.t.")
                for j, b in enumerate(sc.get("bub") or [], 1):
                    if not isinstance(b, dict) or not _non_empty_str(b.get("t")):
                        errors.append(f"المشهد {i} فقاعة {j}: حقل 't' مطلوب / Scene {i} bubble {j} missing 't'.")
                    elif len(b["t"]) > 42:
                        warnings.append(
                            f"المشهد {i} فقاعة {j} طويلة ({len(b['t'])} حرفًا) / Scene {i} bubble {j} is long ({len(b['t'])} chars)."
                        )

    elif tmpl == "pro":
        scenes = cfg.get("scenes")
        if not isinstance(scenes, list) or len(scenes) < 2:
            errors.append("قالب 'pro' يتطلب قائمة 'scenes' بها مشهدان على الأقل / 'pro' requires 'scenes' with at least 2 scenes.")
        else:
            for i, sc in enumerate(scenes, 1):
                if not isinstance(sc, dict):
                    errors.append(f"المشهد {i} يجب أن يكون كائن JSON / Scene {i} must be an object.")
                    continue
                st = sc.get("type", "image")
                if st not in VALID_PRO_SCENE_TYPES:
                    errors.append(f"المشهد {i}: نوع غير صالح '{st}'. المتاحة: {sorted(VALID_PRO_SCENE_TYPES)}")
                if st == "compare" and (not _non_empty_str(sc.get("bad")) or not _non_empty_str(sc.get("good"))):
                    errors.append(f"المشهد {i} (compare) يتطلب حقلي 'bad' و 'good'.")
                if st == "checklist" and (not isinstance(sc.get("items"), list) or len(sc["items"]) < 1):
                    errors.append(f"المشهد {i} (checklist) يتطلب قائمة 'items' غير فارغة.")
        fps = cfg.get("fps", 30)
        if fps not in (30, 60):
            errors.append("حقل 'fps' يجب أن يكون 30 أو 60 / 'fps' must be 30 or 60.")

    # General title length warning
    if _non_empty_str(cfg.get("title")) and len(cfg["title"]) > 42:
        warnings.append(
            f"العنوان طويل ({len(cfg['title'])} حرفًا) وسيتم التفافه تلقائيًا / "
            f"Title is long ({len(cfg['title'])} chars); auto-wrap/fit will apply."
        )

    return errors, warnings


def assert_valid_config(cfg, cfg_path=None, root_dir=None):
    errors, warnings = validate_config(cfg, cfg_path=cfg_path, root_dir=root_dir)
    for w in warnings:
        print(f"[WARN] {w}")
    if errors:
        msg = "فشل التحقق من ملف الإعداد / Config validation failed:\n  - " + "\n  - ".join(errors)
        raise ConfigError(msg)
    return warnings
