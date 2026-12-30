"""Full-timeline transfer with one room setting per vocal region."""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

from . import core
from .analysis import OCTAVES, analyze
from .equalizer import apply_fir, match_eq
from .synthesis import limit_true_peak, synthesize

FALLBACK_CONFIDENCE = .5
FALLBACK_DAMPING_DB = dict(zip(OCTAVES, (-3., -1.5, 0., 0., -1., -3., -6., -9.)))
PAD_BEFORE, PAD_AFTER = .04, .10  # Seconds kept around detected speech.


@dataclass
class TrackRegion:
    """Sample span [start, end), its reference evidence, and the applied room."""
    start: int
    end: int
    scene: int
    rt60: float
    drr_db: float
    confidence: float
    mode_used: str
    fallback_used: bool
    pool_s: float
    pool_spans_s: list[tuple[float, float]]
    direct_eq_db: dict[int, float] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass
class TrackResult:
    audio: np.ndarray
    sample_rate: int
    regions: list[TrackRegion]
    scene_count: int
    peak_dbfs: float
    clipped_samples: int

    @property
    def scene_break_count(self):
        return max(0, self.scene_count - 1)

    @property
    def fallback_count(self):
        return sum(r.fallback_used for r in self.regions)


def _read_track(value):
    """Read float32 (frames, channels) and whether the input was one-dimensional."""
    if isinstance(value, tuple):
        data, sr = value
        data = np.asarray(data)
    elif core.sf is None:
        sr, data = wavfile.read(value)
    else:
        data, sr = core.sf.read(value, dtype="float32")
    if data.dtype.kind in "iu":
        scale = 2. ** (8 * data.itemsize - 1)
        unsigned = data.dtype.kind == "u"
        data = data.astype(np.float32)
        data /= scale
        data -= unsigned
    elif data.dtype.kind == "f":
        data = data.astype(np.float32, copy=False)
    else:
        raise ValueError("Expected real float or integer PCM samples")
    if data.ndim not in (1, 2) or not data.size or not np.isfinite(data).all():
        raise ValueError("Audio must contain finite samples in (frames,) or (frames, channels)")
    if not isinstance(sr, (int, np.integer)) or sr < 8000:
        raise ValueError("Sample rate must be an integer of at least 8000 Hz")
    return data.reshape(len(data), -1), int(sr), data.ndim == 1


def detect_vocal_regions(audio, sr, threshold_db=-55., merge_gap_ms=300.):
    """Return padded [start, end) speech spans from 10 ms RMS frames.

    Pauses up to merge_gap_ms stay inside a region. Padding never reaches
    past the middle of the pause between two regions.
    """
    x = np.asarray(audio).reshape(len(audio), -1)
    hop = round(.01 * sr)
    count = -(-len(x) // hop)
    power = np.empty(count)
    for i in range(0, count, 4096):
        part = np.square(x[i * hop:(i + 4096) * hop], dtype=np.float64).max(axis=1)
        starts = np.arange(0, len(part), hop)
        power[i:i + len(starts)] = (np.add.reduceat(part, starts)
                                    / np.diff(np.r_[starts, len(part)]))
    active = np.flatnonzero(power > 10 ** (threshold_db / 10))
    if not len(active):
        return []
    cuts = np.flatnonzero(np.diff(active) - 1 > merge_gap_ms / 10)
    first = active[np.r_[0, cuts + 1]] * hop
    last = np.minimum((active[np.r_[cuts, len(active) - 1]] + 1) * hop, len(x))
    keep = last - first >= 2 * hop  # A single frame is a click, not speech.
    first, last = first[keep], last[keep]
    if not len(first):
        return []
    middle = (last[:-1] + first[1:]) // 2
    start = np.maximum(first - round(PAD_BEFORE * sr), np.r_[0, middle])
    end = np.minimum(last + round(PAD_AFTER * sr), np.r_[middle, len(x)])
    return [(int(a), int(b)) for a, b in zip(start, end)]


def _scenes(regions, sr, scene_break_s):
    """Number each region's contiguous block."""
    limit = scene_break_s - PAD_BEFORE - PAD_AFTER  # Spans already include padding.
    labels = []
    for i, (start, _) in enumerate(regions):
        new = i > 0 and (start - regions[i - 1][1]) / sr > limit
        labels.append(labels[-1] + new if labels else 0)
    return labels


def _pool(span, scene, ref_regions, target_s, break_s):
    """Choose reference spans in seconds around one source region.

    Expansion takes the nearer neighbor first and stops at a scene edge, at a
    long reference pause, or once target_s seconds are available.
    """
    clipped = [(max(a, scene[0]), min(b, scene[1])) for a, b in ref_regions
               if min(b, scene[1]) - max(a, scene[0]) > .05]
    if not clipped:
        return []

    def distance(r):
        return max(r[0] - span[1], span[0] - r[1], 0.)

    near = [i for i, r in enumerate(clipped) if distance(r) == 0]
    if not near:
        nearest = min(range(len(clipped)), key=lambda i: distance(clipped[i]))
        if distance(clipped[nearest]) > break_s:
            return []
        near = [nearest]
    lo, hi = near[0], near[-1]
    total = sum(b - a for a, b in clipped[lo:hi + 1])
    pause = break_s - PAD_BEFORE - PAD_AFTER
    while total < target_s:
        options = []
        if lo > 0 and clipped[lo][0] - clipped[lo - 1][1] <= pause:
            options.append((distance(clipped[lo - 1]), lo - 1))
        if hi + 1 < len(clipped) and clipped[hi + 1][0] - clipped[hi][1] <= pause:
            options.append((distance(clipped[hi + 1]), hi + 1))
        if not options:
            break
        pick = min(options)[1]
        lo, hi = min(lo, pick), max(hi, pick)
        total += clipped[pick][1] - clipped[pick][0]
    return clipped[lo:hi + 1]


def _fallback_room(room, rt60, drr_db, sr):
    """Use the caller's interior room where the reference carries no evidence.

    Furnishings and air shorten and darken the treble. The low cut avoids boom.
    drr_db is the level before that damping, so treble loss never raises the
    speech band.
    """
    rt = room.rt if rt60 is None else float(rt60)
    shape = dict(zip(OCTAVES, (1.05, 1.05, 1., 1., .95, .8, .6, .45)))
    bands = {f: rt * shape[f] for f in OCTAVES if f * np.sqrt(2) < sr / 2}
    return replace(room, rt=rt, bands=bands, eq={f: 0. for f in bands},
                   damping={f: FALLBACK_DAMPING_DB[f] for f in bands},
                   drr=room.drr if drr_db is None else float(drr_db),
                   mix_ms=float(np.clip(17 + 44 * rt, 19, 50)), mode="fallback_preset",
                   warnings=room.warnings + ["Uncertain reference. Applied the fallback room."])


def transfer_reverb_track(
    reference_path: str | os.PathLike | tuple[np.ndarray, int],
    source_path: str | os.PathLike | tuple[np.ndarray, int],
    output_path: str | os.PathLike | None = None,
    *,
    vad_threshold_db: float = -55.0,
    merge_gap_ms: float = 300.0,
    scene_break_s: float = 3.0,
    target_pool_s: float = 8.0,
    eq_match_strength: float = 0.0,
    fallback_rt60: float | None = None,
    fallback_drr_db: float | None = None,
    mode: str = "auto",
    wet_scale: float = 1.0,
    drr_offset_db: float = 0.0,
    seed: int = 42,
) -> TrackResult:
    """Transfer changing rooms across two time-aligned dialogue tracks.

    Source speech regions define the processing windows. Each one receives a
    single room, estimated from reference speech pooled inside the same scene.
    A source or reference pause longer than scene_break_s ends a pool. Decays
    overlap-add into the following audio. Sound outside the regions passes
    through dry. The output keeps the source length, rate and channel count, so
    a decay is cut only at the end of the file.

    Set fallback_rt60 and/or fallback_drr_db to use a chosen room for regions
    whose estimate has confidence below 0.5. TrackRegion.fallback_used marks
    those. Otherwise they keep the conservative near-dry estimate.
    """
    core._check_controls(mode, wet_scale, drr_offset_db, eq_match_strength)
    if not np.isfinite(vad_threshold_db):
        raise ValueError("vad_threshold_db must be finite")
    if not all(np.isfinite(v) and v >= 0 for v in (merge_gap_ms, scene_break_s, target_pool_s)):
        raise ValueError("Gap and pool durations must be finite and nonnegative")
    if fallback_rt60 is not None and not .05 <= fallback_rt60 <= 3.5:
        raise ValueError("fallback_rt60 must be between 0.05 and 3.5 seconds")
    if fallback_drr_db is not None and not np.isfinite(fallback_drr_db):
        raise ValueError("fallback_drr_db must be finite")

    ref, ref_sr, _ = _read_track(reference_path)
    source, sr, flat = _read_track(source_path)
    spans = detect_vocal_regions(source, sr, vad_threshold_db, merge_gap_ms)
    ref_spans = [(a / ref_sr, b / ref_sr) for a, b in
                 detect_vocal_regions(ref, ref_sr, vad_threshold_db, merge_gap_ms)]
    labels = _scenes(spans, sr, scene_break_s)
    limits = {}
    for (a, b), label in zip(spans, labels):
        limits[label] = (limits.get(label, (a / sr,))[0], b / sr)

    def excerpt(data, rate, a, b):
        return data[round(a * rate):round(b * rate)].mean(axis=1, dtype=np.float64)

    estimates, impulses = {}, {}
    regions, rendered = [], []
    output = source.copy()

    def flush():
        """Sum and limit one stretch of overlapping decays."""
        lo = rendered[0][0]
        hi = max(a + len(y) for a, y in rendered)
        mix = source[lo:hi].astype(np.float64)
        for a, y in rendered:
            mix[a - lo:a - lo + len(y)] += y
        output[lo:hi] = limit_true_peak(mix, sr)
        rendered.clear()

    for (start, end), label in zip(spans, labels):
        pool = _pool((start / sr, end / sr), limits[label], ref_spans,
                     target_pool_s, scene_break_s)
        key = tuple(pool)
        if key not in estimates:
            clips = [(excerpt(ref, ref_sr, a, b), ref_sr) for a, b in pool]
            pooled = core._read_reference(clips)[0] if clips else np.zeros(ref_sr)
            estimates[key] = pooled, analyze(pooled, ref_sr, sr, mode)
        pooled, room = estimates[key]
        fallback = (room.confidence < FALLBACK_CONFIDENCE
                    and (fallback_rt60 is not None or fallback_drr_db is not None))
        if fallback:
            room = _fallback_room(room, fallback_rt60, fallback_drr_db, sr)
        shape = (room.rt, room.drr, tuple(room.bands.items()), tuple(room.eq.items()),
                 tuple(room.damping.items()))
        if shape not in impulses:
            impulses[shape] = synthesize(room, sr, seed, wet_scale, drr_offset_db)
        rir = impulses[shape]

        # Short fades hand over to the dry track without a step at either edge.
        dry = source[start:end].astype(np.float64)
        fade = min(round(.005 * sr), len(dry) // 4)
        weight = np.ones(len(dry))
        weight[:fade] = np.sin(np.pi / 2 * (np.arange(fade) + .5) / fade) ** 2
        weight[len(dry) - fade:] = weight[:fade][::-1]
        dry *= weight[:, None]
        voice, direct_eq = dry, {}
        if eq_match_strength > 0 and pool:
            # Compare the same stretch of both tracks instead of single lines.
            near = [(a / sr, b / sr) for (a, b), other in zip(spans, labels)
                    if other == label and (a == start or (a / sr < pool[-1][1]
                                                          and b / sr > pool[0][0]))]
            peer = core._read_reference([(excerpt(source, sr, a, b), sr) for a, b in near])[0]
            taps, direct_eq = match_eq(pooled, ref_sr, peer, sr, eq_match_strength)
            voice = apply_fir(dry, taps)
        wet = signal.oaconvolve(voice, rir[:, None], axes=0)
        energy = np.linalg.norm(wet[:len(dry)])
        if energy:
            wet *= np.linalg.norm(dry) / energy
        wet = wet[:len(source) - start]
        wet[:len(dry)] -= dry  # flush() adds this change to the source timeline.
        if rendered and start >= max(a + len(y) for a, y in rendered):
            flush()
        rendered.append((start, wet))
        regions.append(TrackRegion(start, end, label, room.rt, room.drr, room.confidence,
                                   room.mode, fallback, sum(b - a for a, b in pool),
                                   list(pool), direct_eq, list(room.warnings)))
    if rendered:
        flush()

    peak, clipped = 0., 0
    for i in range(0, len(output), 1 << 22):
        level = np.abs(output[i:i + (1 << 22)])
        peak = max(peak, float(level.max()))
        clipped += int(np.sum(level >= 32767 / 32768))
    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        pcm = np.empty(output.shape, dtype=np.int16)
        for i in range(0, len(output), 1 << 22):
            part = np.rint(output[i:i + (1 << 22)] * 32768)
            pcm[i:i + (1 << 22)] = np.clip(part, -32768, 32767)
        wavfile.write(path, sr, pcm[:, 0] if output.shape[1] == 1 else pcm)
    return TrackResult(output[:, 0] if flat else output, sr, regions, len(limits),
                       float(20 * np.log10(max(peak, 1e-12))), clipped)
