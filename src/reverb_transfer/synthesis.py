"""Seeded, mono room synthesis. No reference speech enters the convolution."""

import numpy as np
from scipy import signal

from .analysis import Room


def synthesize(room: Room, sr: int, seed: int, wet_scale: float, drr_offset_db: float):
    rng = np.random.default_rng(seed)
    onset = round(.005 * sr)
    mixing = round(.001 * room.mix_ms * sr)
    size = round(1.15 * max(room.bands.values()) * sr) + onset + 1
    t = np.arange(size) / sr
    elapsed = np.maximum(t - onset / sr, 0.)

    # Reflection density rises toward the mixing time. Random polarity, spacing
    # and bounded tap amplitudes avoid a dominant echo or periodic comb.
    early = np.zeros(size)
    phase = np.linspace(0, 1, mixing - onset)
    density = 1400 + 8500 * phase**2
    hits = rng.random(len(phase)) < np.minimum(density / sr, 1.)
    early[onset:mixing] = hits * rng.uniform(-1, 1, len(phase)) * np.sqrt(3 * sr / density)
    diffuse = rng.standard_normal(size)
    blend = np.clip((t - .65 * mixing / sr) / (.35 * mixing / sr), 0., 1.)
    field = early * np.sqrt(1 - blend) + diffuse * np.sqrt(blend)

    # Complementary FIR differences sum to unity before applying the per-band
    # envelopes. Filter the wet field alone, then restore the 5 ms onset.
    wet = np.zeros(size)
    previous = np.zeros(size)
    highest = max(room.bands)
    for center, rt in room.bands.items():
        if center == highest:
            low = field
        else:
            cutoff = center * np.sqrt(2)
            taps = signal.firwin(2 * round(sr / center) + 1, cutoff, fs=sr)
            low = signal.fftconvolve(field, taps, mode="same")
        decay = np.exp(-np.log(1000) * elapsed / rt)
        wet += (low - previous) * decay * 10 ** (room.eq[center] / 20)
        previous = low

    wet[:onset] = 0.
    wet = signal.sosfilt(signal.butter(2, 80, fs=sr, btype="highpass", output="sos"), wet)
    wet /= max(np.linalg.norm(wet), 1e-12)
    wet *= wet_scale * 10 ** (-(room.drr + drr_offset_db) / 20)
    wet[0] = 1.
    return wet


def condition(audio, source, match_loudness):
    """Match RMS over source duration, preserving the entire trailing decay."""
    if match_loudness:
        energy = np.linalg.norm(audio[:len(source)])
        if energy:
            audio *= np.linalg.norm(source) / energy
    # Fourfold interpolation includes inter-sample peaks. Keep a small guard
    # for PCM16 rounding and differences between reconstruction filters.
    peak = np.max(np.abs(signal.resample_poly(audio, 4, 1, window=("kaiser", 8.6))))
    if peak > 0:
        audio *= min(1., 10 ** (-1.1 / 20) / peak)
    return audio.astype(np.float32)
