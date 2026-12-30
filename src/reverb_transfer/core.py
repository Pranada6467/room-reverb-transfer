"""Public transfer API."""

import os
from dataclasses import dataclass, field
from math import gcd
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

try:
    import soundfile as sf
except (ImportError, OSError):  # Keep PCM WAV usable without libsndfile.
    sf = None

from .analysis import analyze
from .equalizer import apply_fir, match_eq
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
    direct_eq_db: dict[int, float] = field(default_factory=dict)


def _check_controls(mode, wet_scale, drr_offset_db, eq_match_strength):
    if mode not in ("auto", "parametric", "hybrid_wpe"):
        raise ValueError("mode must be auto, parametric or hybrid_wpe")
    if not np.isfinite(wet_scale) or wet_scale < 0 or not np.isfinite(drr_offset_db):
        raise ValueError("Expected finite controls and nonnegative wet_scale")
    if not np.isfinite(eq_match_strength) or eq_match_strength < 0:
        raise ValueError("eq_match_strength must be finite and nonnegative")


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


def _fade_and_normalize(data: np.ndarray, sr: int, fade_ms: float = 30.0) -> np.ndarray:
    """Apply short Hann boundary fades and RMS-normalize a clip before pooling."""
    y = data.astype(np.float64, copy=True)
    y -= y.mean()
    n = min(int(sr * fade_ms / 1000.0), len(y) // 4)
    if n >= 2:
        w = 0.5 * (1.0 - np.cos(np.pi * np.arange(n) / n))
        y[:n] *= w
        y[-n:] *= w[::-1]
    rms = float(np.sqrt(np.mean(y ** 2)))
    if rms > 1e-6:
        y *= 0.1 / rms
    return y


def _read_reference(reference):
    """Read a single reference or pool a non-empty list of scene references."""
    if isinstance(reference, list):
        if not reference:
            raise ValueError("Reference list must not be empty")
        clips = [_read(item) for item in reference]
        target_sr = max(sr for _, sr in clips)
        parts = []
        for data, sr in clips:
            if sr != target_sr:
                g = gcd(sr, target_sr)
                up, down = target_sr // g, sr // g
                data = (signal.resample_poly(data, up, down) if max(up, down) <= 1000
                        else signal.resample(data, max(1, round(len(data) * target_sr / sr))))
            parts.append(_fade_and_normalize(data, target_sr))
        return np.concatenate(parts), target_sr
    return _read(reference)


def transfer_reverb(
    reference: str | os.PathLike | tuple[np.ndarray, int] | list,
    source: str | os.PathLike | tuple[np.ndarray, int],
    *,
    output_path: str | os.PathLike | None = None,
    mode: str = "auto",
    wet_scale: float = 1.0,
    drr_offset_db: float = 0.0,
    seed: int = 42,
    match_loudness: bool = True,
    eq_match_strength: float = 0.0,
) -> TransferResult:
    """Apply a reference room to mono speech, retaining the full decay.

    Positive drr_offset_db reduces ambience. drr_db describes the reference
    before user adjustments. early_to_late_db measures the synthesized impulse
    (direct plus early energy vs. energy after mixing_time_ms). Confidence is
    a heuristic based on speech dynamics, duration and cross-band agreement.
    Passing a list of references pools their acoustic evidence for a shared
    local/scene room estimate. eq_match_strength above zero moves the voice's
    broad spectral tilt toward the reference, limited to -4.5/+4 dB. The
    default of zero leaves the direct path untouched.
    """
    _check_controls(mode, wet_scale, drr_offset_db, eq_match_strength)
    ref, ref_sr = _read_reference(reference)
    dry, sr = _read(source)
    room = analyze(ref, ref_sr, sr, mode)
    rir = synthesize(room, sr, seed, wet_scale, drr_offset_db)
    split = round(room.mix_ms * sr / 1000)
    ratio = np.sum(rir[:split] ** 2) / max(np.sum(rir[split:] ** 2), 1e-15)
    voice, direct_eq = dry, {}
    if eq_match_strength > 0:
        taps, direct_eq = match_eq(ref, ref_sr, dry, sr, eq_match_strength)
        voice = apply_fir(dry, taps)
    rendered = signal.fftconvolve(voice, rir)
    audio = condition(rendered, dry, sr, match_loudness)
    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if sf is None:
            wavfile.write(path, sr, np.rint(audio * 32768).astype(np.int16))
        else:
            sf.write(path, audio, sr, format="WAV", subtype="PCM_16")
    return TransferResult(audio, sr, rir, room.bands, room.rt, room.drr,
                          float(10 * np.log10(ratio)), room.mix_ms, room.eq,
                          room.mode, room.confidence, room.warnings, direct_eq)
