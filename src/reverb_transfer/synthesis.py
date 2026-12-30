"""Seeded, mono room synthesis. No reference speech enters the convolution."""

import numpy as np
from scipy import signal
from scipy.ndimage import maximum_filter1d

from .analysis import Room


CEILING_DB = -1.1  # Guard below -1 dBTP for PCM16 rounding and filter differences.
EARLY_BOOST = .3  # Amplitude. Offsets the early energy lost to the fade-in (keeps C50).


def synthesize(room: Room, sr: int, seed: int, wet_scale: float, drr_offset_db: float):
    rng = np.random.default_rng(seed)
    onset = round(.005 * sr)
    size = round(1.15 * max(room.bands.values()) * sr) + onset + 1
    t = np.arange(size) / sr
    elapsed = np.maximum(t - onset / sr, 0.)

    # Dense noise has no isolated arrivals. A few sharp taps would each repeat
    # the voice audibly in mono and sound metallic. The field fades in over the
    # initial time gap, which grows with decay time as a proxy for room size.
    gap = np.clip(4 + 9 * np.sqrt(room.rt), 5.5, 14.) / 1000
    field = rng.standard_normal(size) * np.sin(np.pi / 2 * np.clip(elapsed / gap, 0., 1.))
    # Early reflections stand above the late decay until the mixing time.
    late = np.clip((t / (.001 * room.mix_ms) - .65) / .35, 0., 1.)
    field *= 1 + EARLY_BOOST * (1 - late)

    # Complementary FIR differences sum to unity before applying the per-band
    # envelopes. Filter the wet field alone, then restore the 5 ms onset.
    wet = np.zeros((2, size))  # Without and with surface damping.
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
        band = (low - previous) * decay * 10 ** (room.eq[center] / 20)
        wet[0] += band
        wet[1] += band * 10 ** (room.damping.get(center, 0.) / 20)
        previous = low

    wet[:, :onset] = 0.
    wet = signal.sosfilt(signal.butter(2, 80, fs=sr, btype="highpass", output="sos"), wet)
    # Scale by the undamped energy. Scaling after damping would turn the lost
    # treble into a louder speech band.
    wet = wet[1] / max(np.linalg.norm(wet[0]), 1e-12)
    wet *= wet_scale * 10 ** (-(room.drr + drr_offset_db) / 20)
    wet[0] = 1.
    return wet


def _true_peak_envelope(audio, block=1 << 18):
    """Largest 8x-interpolated magnitude within half a sample of each input sample.

    A 4x grid can miss a mid-band peak by 0.17 dB, more than the ceiling's guard.
    """
    x = audio.reshape(len(audio), -1)
    out = np.empty(len(x))
    pad = 64
    for start in range(0, len(x), block):
        stop = min(start + block, len(x))
        lo, hi = max(0, start - pad), min(len(x), stop + pad)
        up = np.abs(signal.resample_poly(x[lo:hi], 8, 1, axis=0,
                                         window=("kaiser", 8.6))).max(axis=1)
        near = maximum_filter1d(up, 9, mode="constant")[::8]
        out[start:stop] = near[start - lo:stop - lo]
    return out


def limit_true_peak(audio, sr, ceiling_db=CEILING_DB, look_ms=2., release_db_s=120.):
    """Zero-latency offline limiter with look-ahead and linear-in-dB release.

    Channels share one gain. Samples away from peaks above the ceiling are
    returned unchanged.
    """
    audio = np.array(audio, dtype=np.float64)
    if not audio.size:
        return audio
    ceiling = 10 ** (ceiling_db / 20)
    look = max(1, round(look_ms * sr / 1000))
    window = signal.windows.hann(2 * look + 1, sym=True)
    window /= window.sum()
    ramp = np.arange(len(audio)) * (release_db_s / sr)
    for _ in range(4):
        peaks = _true_peak_envelope(audio)
        if peaks.max() <= ceiling * 1.0001:
            return audio
        need = 20 * np.log10(np.maximum(peaks / ceiling, 1.))
        held = maximum_filter1d(need, 2 * look + 1, mode="constant")
        held = np.maximum.accumulate(held + ramp) - ramp
        held[held < 1e-9] = 0.
        # Every value under the window covers this sample's required reduction,
        # so their weighted mean does too. Repeat only for modulation overshoot.
        held = np.pad(held, look, mode="edge")
        gain = 10 ** (-np.maximum(signal.oaconvolve(held, window, "valid"), 0.) / 20)
        gain[gain > 1 - 1e-9] = 1.
        audio *= gain.reshape((-1,) + (1,) * (audio.ndim - 1))
    return audio * min(1., ceiling / _true_peak_envelope(audio).max())


def condition(audio, source, sr, match_loudness):
    """Match RMS over source duration, then limit only around true peaks."""
    if match_loudness:
        energy = np.linalg.norm(audio[:len(source)])
        if energy:
            audio *= np.linalg.norm(source) / energy
    return limit_true_peak(audio, sr).astype(np.float32)
