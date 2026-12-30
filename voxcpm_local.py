"""Local VoxCPM2 synthesis for the owner's cloned voice.

Weights are downloaded at runtime into the Hugging Face cache and are never
committed. Reference audio still comes only from VOICE_REF_B64 / VOICE_REF_TEXT.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np

_MODEL = None
_MODEL_ERROR = None


def local_available() -> bool:
    """Local CPU synthesis is opt-in: VoxCPM2 is far too slow on 4-vCPU runners."""
    if os.environ.get("VOXCPM_ENABLE_LOCAL", "").strip().lower() not in ("1", "true", "yes"):
        return False
    if os.environ.get("VOXCPM_DISABLE_LOCAL", "").strip().lower() in ("1", "true", "yes"):
        return False
    try:
        import voxcpm  # noqa: F401
        import torch  # noqa: F401
        return True
    except Exception:
        return False


def _load_model():
    global _MODEL, _MODEL_ERROR
    if _MODEL is not None:
        return _MODEL
    if _MODEL_ERROR is not None:
        raise RuntimeError(_MODEL_ERROR)
    try:
        from voxcpm import VoxCPM
        model_id = os.environ.get("VOXCPM_MODEL_ID", "openbmb/VoxCPM2")
        print(f"Loading local VoxCPM model {model_id} on CPU…", flush=True)
        _MODEL = VoxCPM.from_pretrained(
            model_id,
            load_denoiser=False,
            device="cpu",
            optimize=False,
        )
        return _MODEL
    except Exception as e:
        _MODEL_ERROR = f"local VoxCPM load failed: {e}"
        raise RuntimeError(_MODEL_ERROR) from e


def _to_engine_float(wav, src_sr: int, dst_sr: int = 44100) -> np.ndarray:
    x = np.asarray(wav, dtype=np.float32).reshape(-1)
    if src_sr == dst_sr or len(x) == 0:
        return x
    # Linear resample is enough here; ffmpeg polish happens later in clone_tts.
    n = int(round(len(x) * float(dst_sr) / float(src_sr)))
    if n <= 1:
        return x
    t_old = np.linspace(0.0, 1.0, num=len(x), endpoint=False)
    t_new = np.linspace(0.0, 1.0, num=n, endpoint=False)
    return np.interp(t_new, t_old, x).astype(np.float32)


def synthesize_local(text, ref_wav, ref_text, style=None):
    """Clone one narration chunk locally. Returns float32 mono at 44.1 kHz."""
    style = style or {}
    model = _load_model()
    spoken = (text or "").strip()
    if not spoken:
        return np.zeros(0, dtype=np.float32)

    kwargs = {
        "cfg_value": float(style.get("cfg", 2.0)),
        "inference_timesteps": int(os.environ.get("VOXCPM_TIMESTEPS", "8")),
    }
    ref = str(ref_wav)
    if style.get("ultimate", False) and ref_text:
        kwargs["prompt_wav_path"] = ref
        kwargs["prompt_text"] = ref_text
        kwargs["reference_wav_path"] = ref
        prompt = spoken
    else:
        kwargs["reference_wav_path"] = ref
        control = (style.get("control") or "").strip()
        prompt = f"({control}){spoken}" if control else spoken

    wav = model.generate(text=prompt, **kwargs)
    sr = int(getattr(getattr(model, "tts_model", None), "sample_rate", 48000) or 48000)
    return _to_engine_float(wav, sr, 44100)


def make_generate_fn(ref_wav, ref_text, style=None):
    ref_wav = Path(ref_wav)

    def _generate(narr):
        return synthesize_local(narr, ref_wav, ref_text, style)

    return _generate
