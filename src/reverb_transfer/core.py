"""Public transfer API."""

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

try:
    import soundfile as sf
except (ImportError, OSError):  # Keep PCM WAV usable without libsndfile.
    sf = None

from .analysis import analyze
from .synthesis import condition, synthesize


@dataclass
class TransferResult:
    audio: np.ndarray
    sample_rate: int
    rir: np.ndarray
    rt60_bands: dict[int, float]
    rt60_broadband: float
    drr_db: float
    early_to_late_db: float
    mixing_time_ms: float
    wet_eq_db: dict[int, float]
    mode_used: str
    confidence: float
    warnings: list[str]


def _read(value):
    if sf is None and not isinstance(value, tuple):
        rate, pcm = wavfile.read(value)
        value = (pcm, rate)
    if isinstance(value, tuple):
        data, sr = value
        data = np.asarray(data)
        if data.dtype.kind in "iu":
            scale = float(2 ** (8 * data.itemsize - 1))
            data = data.astype(np.float64) / scale - (data.dtype.kind == "u")
        elif data.dtype.kind != "f":
            raise ValueError("Expected real float or integer PCM samples")
        data = data.astype(np.float64, copy=False)
    else:
        data, sr = sf.read(value, dtype="float64")
    if data.ndim == 2 and data.shape[1] > 0:
        data = data.mean(axis=1)
    if data.ndim != 1 or not data.size or not np.isfinite(data).all():
        raise ValueError("Audio must contain finite samples in (frames,) or (frames, channels)")
    if not isinstance(sr, (int, np.integer)) or sr < 8000:
        raise ValueError("Sample rate must be an integer of at least 8000 Hz")
    return data, int(sr)


def transfer_reverb(
    reference: str | os.PathLike | tuple[np.ndarray, int],
    source: str | os.PathLike | tuple[np.ndarray, int],
    *,
    output_path: str | os.PathLike | None = None,
    mode: str = "auto",
    wet_scale: float = 1.0,
    drr_offset_db: float = 0.0,
    seed: int = 42,
    match_loudness: bool = True,
) -> TransferResult:
    """Apply a reference room to mono speech, retaining the full decay.

    Positive drr_offset_db reduces ambience. drr_db describes the reference
    before user adjustments. early_to_late_db measures the synthesized impulse
    (direct plus early energy vs. energy after mixing_time_ms). Confidence is
    a heuristic based on speech dynamics, duration and cross-band agreement.
    """
    if mode not in ("auto", "parametric", "hybrid_wpe"):
        raise ValueError("mode must be auto, parametric or hybrid_wpe")
    if not np.isfinite(wet_scale) or wet_scale < 0 or not np.isfinite(drr_offset_db):
        raise ValueError("Expected finite controls and nonnegative wet_scale")
    ref, ref_sr = _read(reference)
    dry, sr = _read(source)
    room = analyze(ref, ref_sr, sr, mode)
    rir = synthesize(room, sr, seed, wet_scale, drr_offset_db)
    split = round(room.mix_ms * sr / 1000)
    ratio = np.sum(rir[:split] ** 2) / max(np.sum(rir[split:] ** 2), 1e-15)
    rendered = signal.fftconvolve(dry, rir)
    audio = condition(rendered, dry, match_loudness)
    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if sf is None:
            wavfile.write(path, sr, np.rint(audio * 32768).astype(np.int16))
        else:
            sf.write(path, audio, sr, format="WAV", subtype="PCM_16")
    return TransferResult(audio, sr, rir, room.bands, room.rt, room.drr,
                          float(10 * np.log10(ratio)), room.mix_ms, room.eq,
                          room.mode, room.confidence, room.warnings)
