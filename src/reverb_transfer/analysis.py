"""Blind decay estimation from free speech decays and delayed linear prediction."""

from dataclasses import dataclass, field
from math import gcd

import numpy as np
from scipy import signal

OCTAVES = (125, 250, 500, 1000, 2000, 4000, 8000, 16000)
FRAME = 0.005


@dataclass
class Room:
    rt: float
    bands: dict[int, float]
    drr: float
    mix_ms: float
    eq: dict[int, float]
    mode: str
    confidence: float
    warnings: list[str]
    # Wet gain in dB per octave, applied after DRR scaling. DRR excludes it.
    damping: dict[int, float] = field(default_factory=dict)


def _envelope(x, sr, center, dead=None):
    """5 ms octave powers in dB relative to active speech, with floor subtraction."""
    edges = center * np.array([2**-0.5, 2**0.5])
    sos = signal.butter(3, edges, btype="bandpass", fs=sr, output="sos")
    y = signal.sosfilt(sos, x)
    hop = round(FRAME * sr)
    power = np.mean(y[:len(y) // hop * hop].reshape(-1, hop) ** 2, axis=1)
    if dead is not None and np.sum(~dead) >= 20:
        floor = float(np.percentile(power[~dead], 10))
        active = float(np.percentile(power[~dead], 95))
    else:
        floor, active = np.percentile(power, [10, 95])
    floor = max(floor, 1e-12)
    active = max(active, floor)
    level = 10 * np.log10(np.maximum(power - .8 * floor, .2 * floor) / active)
    return np.convolve(level, np.ones(3) / 3, "valid"), 10 * np.log10(active / floor)


def _drop(level, frames):
    """Strong offsets beginning within 15 dB of the active speech level."""
    start = level[:-frames]
    drops = (start - level[frames:])[start > -15]
    return np.percentile(drops, 98) if len(drops) else 0.


def _fit_decay(level, frames, *, gated=False, dead_sm=None):
    """Fit linear log-energy slopes. Reject renewed speech and floor plateaus."""
    windows = np.lib.stride_tricks.sliding_window_view(level, frames)
    t = (np.arange(frames) - (frames - 1) / 2) * FRAME
    slope = windows @ t / (t @ t)
    corr = -slope * t.std() / np.maximum(windows.std(axis=1), 1e-6)
    keep = ((windows[:, 0] > -17) & (windows[:, -1] > level.min() + 2)
            & (corr > .8) & (slope * frames * FRAME < -6))
    if gated:
        # Exclude non-physical stem-gated cliffs (> 42 dB in 60 ms = 700 dB/s)
        # and windows that plunge into hard-gated digital silence.
        keep = keep & (slope > -700.0)
        if dead_sm is not None and len(dead_sm) == len(level):
            win_dead = np.lib.stride_tricks.sliding_window_view(dead_sm, frames).any(axis=1)
            keep = keep & (~win_dead)
    if keep.sum() < 4:
        return None
    # Continued excitation slows apparent decay. Use the faster, well-fit offsets.
    return float(np.percentile(-60 / slope[keep], 25 if gated else 10))


def _wpe_ratio(x, sr, rt, dynamics):
    """Single-channel iterative WPE. Predict only late energy in speech bins."""
    divisor = gcd(sr, 16000)
    up, down = 16000 // divisor, sr // divisor
    y = (signal.resample_poly(x, up, down) if max(up, down) <= 1000
         else signal.resample(x, max(1, round(len(x) * 16000 / sr))))
    hop = 128 if rt < .65 else 192
    size = 4 * hop
    freq, _, stft = signal.stft(y, 16000, nperseg=size, noverlap=size - hop,
                                padded=False, boundary=None)
    z = stft[(freq >= 300) & (freq <= 5000)]
    taps = int(np.clip(round(rt * 12), 5, 16))
    delay = int(np.ceil(np.clip(.016 + .04 * rt, .024, .055) * 16000 / hop))
    past = np.lib.stride_tricks.sliding_window_view(z[:, :-delay], taps, axis=1)
    target = z[:, taps + delay - 1:]
    early = target
    ridge = .01 if dynamics > 30 else .04
    for _ in range(3):
        power = np.abs(early) ** 2
        weights = 1 / np.maximum(power, .01 * power.mean(axis=1, keepdims=True) + 1e-12)
        adjoint = (past.conj() * weights[..., None]).transpose(0, 2, 1)
        covariance = adjoint @ past
        load = ridge * covariance.trace(axis1=1, axis2=2).real / taps + 1e-8
        covariance += load[:, None, None] * np.eye(taps)
        filt = np.linalg.solve(covariance, adjoint @ target[..., None])
        early = target - (past @ filt)[..., 0]
    ratio = np.sum(np.abs(early) ** 2) / (np.sum(np.abs(target - early) ** 2) + 1e-18)
    return float(10 * np.log10(max(ratio, 1e-12)))


def analyze(x, sr, output_sr, mode):
    warnings = []
    x = x - x.mean()
    duration = len(x) / sr
    peak = np.max(np.abs(x))
    if duration < .3 or peak < 1e-8:
        warnings.append("Insufficient reference signal. Using a near-dry response.")
        x = np.zeros(sr)
    else:
        x = x / peak

    hop = round(FRAME * sr)
    n_frm = len(x) // hop
    bb_pow = np.mean(x[:n_frm * hop].reshape(-1, hop) ** 2, axis=1)
    p95_bb = max(float(np.percentile(bb_pow, 95)), 1e-12)
    dead = bb_pow < max(p95_bb * 1e-6, 1e-12)
    has_dead = float(np.mean(dead)) >= 0.05
    dead_sm = np.convolve(dead.astype(float), np.ones(3), "valid") > 0 if has_dead else None

    envelopes = {f: _envelope(x, sr, f, dead if has_dead else None)
                 for f in OCTAVES if f * np.sqrt(2) < sr / 2}
    speech = [f for f in envelopes if 500 <= f <= 4000]
    dynamics = np.median([envelopes[f][1] for f in speech])
    # Use the time to a strong 25 dB drop to choose a common regression window.
    # Shorten the span for noisy recordings before the noise floor flattens it.
    lags = np.array([4, 8, 12, 16, 20, 24, 32, 40, 50, 64, 80, 100, 128, 160])
    lags = lags[lags < len(envelopes[500][0]) * .6]
    curve = np.median([[_drop(envelopes[f][0], k) for k in lags] for f in speech], axis=0)
    # Detect vocal-stem separation / hard noise gating: either non-physical
    # >42 dB 60 ms cliffs or >=5% dead digital silence paired with steep drops.
    is_gated = (len(curve) > 2) and (float(curve[2]) > 42.0 or (has_dead and float(curve[2]) > 25.0))
    target = np.clip(.72 * dynamics, 12, 25)
    span = np.interp(target, np.maximum.accumulate(curve), lags)
    # If more than half the 80 ms fall occurs in the first 20 ms, the
    # direct sound can dominate the slope. Extend only above a clean floor.
    initial_fraction = curve[0] / max(curve[3], 1.)
    span *= 1 + np.clip(6 * (initial_fraction - .5), 0, 1) * np.clip((dynamics - 30) / 15, 0, 1)
    frames = int(np.clip(round(span), 10, lags[-1]))
    fitted = {f: _fit_decay(level, frames, gated=is_gated, dead_sm=dead_sm)
              for f, (level, dyn) in envelopes.items() if dyn >= 10}
    usable = [fitted[f] for f in speech if fitted.get(f)]
    # Continuous reverberant speech may lack 4 unbroken pauses at the full span.
    # Back off to shorter windows before declaring unreliable.
    while len(usable) < 2 and frames > 20:
        frames = max(20, int(round(frames * 0.7)))
        fitted = {f: _fit_decay(level, frames, gated=is_gated, dead_sm=dead_sm)
                  for f, (level, dyn) in envelopes.items() if dyn >= 10}
        usable = [fitted[f] for f in speech if fitted.get(f)]
    reliable = len(usable) >= 2 and dynamics >= 14 and duration >= .6
    if reliable:
        rt = float(np.clip(np.median(usable), .05, 3.5))
        spread = np.median(np.abs(np.log(np.array(usable) / rt)))
        confidence = float(np.clip((dynamics - 10) / 27, .15, .95)
                           * np.exp(-spread) * min(1., duration / 3))
    else:
        rt, confidence = .08, .05
        warnings.append("Few reliable speech offsets. Applying minimal ambience.")
    if dynamics < 26:
        warnings.append("Limited speech dynamics or high noise floor. Decay is uncertain.")

    used = "parametric" if mode == "parametric" else "parametric_fallback"
    ratio = None
    if mode != "parametric" and reliable and duration >= 1.5 and dynamics >= 24:
        try:
            ratio = _wpe_ratio(x, sr, rt, dynamics)
            if np.isfinite(ratio):
                used = "hybrid_wpe"
            else:
                ratio = None
        except np.linalg.LinAlgError:
            pass
    if used == "parametric_fallback":
        warnings.append("WPE unavailable or unreliable. Using speech-offset fallback.")

    # DRR prior for dialogue. A WPE residual misses the entire early field, so
    # its contribution is bounded, especially for short rooms. Use a shallower
    # short-room slope so subtle rooms (T60 = 0.13-0.35 s) remain audible, and
    # slightly rein in long-tail wet gain above 0.6 s.
    slope = 5.0 if rt < .5 else 12.0
    drr = 5.8 - slope * np.log10(rt / .5) + 1.1 * np.clip((rt - .6) / .3, 0, 1)
    if ratio is not None:
        drr += np.clip(.5 * (ratio - 16), -4.0, 2.5)
    if not reliable or confidence < .15:
        drr += 3.0
    elif confidence < .5:
        drr += 1.0
    if not reliable:
        dry = 1.0
    elif is_gated:
        # On gated/stem-separated audio, measure 60 ms drops excluding gated cliffs
        # (> 42 dB) and dead-silence frames, and require corroboration before
        # collapsing an audible room to near-dry.
        vals = []
        for f in speech:
            lvl = envelopes[f][0]
            s, e = lvl[:-12], lvl[12:]
            d = s - e
            m = (s > -15) & (d <= 42.0)
            if dead_sm is not None and len(dead_sm) == len(lvl):
                win_dead = np.lib.stride_tricks.sliding_window_view(dead_sm, 13).any(axis=1)
                m = m & (~win_dead)
            if m.sum() >= 5:
                vals.append(float(np.percentile(d[m], 90)))
        c2_dry = float(np.median(vals)) if vals else 29.0
        dry = float(np.clip((c2_dry - 29) / 9, 0, 1))
        if rt > 0.085 and (ratio is None or ratio < 23.0):
            dry *= 0.25
    else:
        dry = float(np.clip((curve[2] - 29) / 9, 0, 1))
    # Clean dry speech leaves a WPE residual of about 25 dB or more, while the
    # calibration rooms with T60 above .1 s stay below 23 dB. A short decay with
    # no late energy is therefore a dry recording or one whose tail was stripped.
    # These cannot be told apart, so ramp down both wet gain and confidence.
    # Without a WPE check a short decay stays ambiguous, so only cap confidence.
    if reliable:
        short = float(np.clip((.20 - rt) / .04, 0, 1))
        if ratio is None:
            confidence = min(confidence, .95 - .3 * short)
    if reliable and ratio is not None:
        dry = max(dry, .55 * short * float(np.clip((ratio - 22) / 6, 0, 1)))
        doubt = short * float(np.clip((ratio - 22) / 3, 0, 1))
        confidence = min(confidence, .95 - .6 * doubt)
        if doubt > .75:
            warnings.append("Weak late-tail evidence (dry or stem-separated reference). "
                            "Room estimate is uncertain.")
    if confidence < .5:
        warnings.append("Low confidence. Wet EQ disabled and wet gain reduced.")
    drr = float(np.clip(drr + 14 * dry, -6, 32))
    fitted_rt = rt
    rt *= 1 - .3 * float(dry)
    mix = float(np.clip(17 + 44 * rt, 19, 50))

    bands, eq = {}, {}
    for f in OCTAVES:
        if f * np.sqrt(2) >= output_sr / 2:
            break
        if f not in envelopes:
            bands[f] = bands[f // 2] * .75
            eq[f] = max(-3., eq[f // 2] - 1.5) if confidence >= .5 else 0.
            continue
        # Shrink isolated slope outliers toward broadband decay. Never copy
        # speech formants or the reference microphone's spectral envelope.
        relative = (fitted.get(f) or fitted_rt) / fitted_rt if reliable else 1.
        weight = confidence * (.35 if f < 500 else .7)
        bands[f] = float(rt * (1 + weight * np.clip(relative - 1, -.55, .55)))
        eq[f] = float(np.clip(4 * np.log2(bands[f] / rt), -3, 2)) if confidence >= .5 else 0.
    if max(bands) > max(envelopes):
        warnings.append(f"Reference bandwidth ends at the {max(envelopes)} Hz octave. "
                        "Higher output bands use extrapolated decay.")
    elif sr <= 22050:
        warnings.append(f"Limited reference bandwidth. Analysis through {max(envelopes)} Hz octave.")
    return Room(rt, bands, drr, mix, eq, used, confidence, warnings)
