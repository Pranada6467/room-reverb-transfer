"""Optional broad, bounded tone match for the direct voice."""

import numpy as np
from scipy import signal

BANDS = (125, 250, 500, 1000, 2000, 4000, 8000, 16000)
MIN_DB, MAX_DB = -4.5, 4.0
# Steps of 1/12 octave from 62.5 Hz to 16 kHz.
GRID = 62.5 * 2 ** (np.arange(97) / 12)


def _speech_envelope(x, sr):
    """Active-speech level over GRID with 1-octave smoothing, relative to 500-2000 Hz."""
    size = min(len(x), round(.046 * sr))
    if size < 64:
        return None
    freq, _, z = signal.stft(x - x.mean(), sr, nperseg=size, noverlap=size // 2,
                             boundary=None, padded=False)
    power = np.abs(z) ** 2
    frames = power.sum(axis=0)
    if frames.max() <= 1e-16:
        return None
    spectrum = power[:, frames > frames.max() * 1e-3].mean(axis=1)
    total = np.r_[0., np.cumsum(spectrum)]
    edge = np.r_[freq, freq[-1] + freq[1]] - freq[1] / 2
    lo, hi = GRID / np.sqrt(2), np.minimum(GRID * np.sqrt(2), sr / 2)
    valid = GRID * np.sqrt(2) <= sr / 2 * 1.01
    width = np.maximum(hi - lo, 1.)
    level = 10 * np.log10(np.maximum((np.interp(hi, edge, total)
                                      - np.interp(lo, edge, total)) / width, 1e-20))
    level -= level[(GRID >= 500) & (GRID <= 2000)].mean()
    # A codec or resampling cutoff leaves only noise. That is not microphone tone.
    valid &= level > -60
    return level, valid


def match_eq(reference, ref_sr, source, sr, strength):
    """Return linear-phase taps and the applied gain at octave centers."""
    ref, src = _speech_envelope(reference, ref_sr), _speech_envelope(source, sr)
    gain = np.zeros(len(GRID))
    if ref is not None and src is not None:
        diff = strength * (ref[0] - src[0])
        good = ref[1] & src[1]
        if good.any():
            # Hold the last supported gain beyond the reference bandwidth.
            gain = np.clip(np.interp(np.log2(GRID), np.log2(GRID[good]), diff[good]),
                           MIN_DB, MAX_DB)
            # Pitch and rumble dominate the lowest octave. Return to unity there.
            gain *= np.clip(np.log2(GRID / 62.5), 0, 1)
    count = 2 * round(.012 * sr) + 1
    freq = np.linspace(0, sr / 2, 1025)
    curve = np.interp(np.log2(np.maximum(freq, GRID[0])), np.log2(GRID), gain)
    taps = signal.firwin2(count, freq, 10 ** (curve / 20), fs=sr, window="hann")
    centers = [f for f in BANDS if f < sr / 2]
    _, response = signal.freqz(taps, worN=centers, fs=sr)
    return taps, {f: float(20 * np.log10(abs(h))) for f, h in zip(centers, response)}


def apply_fir(x, taps):
    """Filter without delay, keeping the input length."""
    half = len(taps) // 2
    kernel = taps.reshape((-1,) + (1,) * (x.ndim - 1))
    return signal.oaconvolve(x, kernel, axes=0)[half:half + len(x)]
