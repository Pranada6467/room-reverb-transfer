"""Regression tests use development rooms only. Run with python -m unittest discover -s tests."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from transfer_reverb import TransferResult, transfer_reverb
import reverb_transfer
from reverb_transfer import transfer_reverb_track
from reverb_transfer.analysis import Room
from reverb_transfer.synthesis import limit_true_peak, synthesize
from reverb_transfer.track import _fallback_room


def sample(folder, pattern):
    return next((ROOT / "samples" / folder).glob(pattern))


def bench(number):
    return sample("benchmark", f"bench_{number:02d}_*.wav")


def real(pattern):
    return sample("reference", pattern)


SOURCE = sample("source", "src_01_*.wav")


class TransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rate, pcm = wavfile.read(SOURCE)
        cls.source = (pcm[:2 * rate].astype(float) / 65536, rate)
        cls.dev = {i: transfer_reverb(bench(i), cls.source) for i in (1, 2, 3, 5, 12, 14, 18)}

    def test_contract_and_determinism(self):
        self.assertIs(TransferResult, reverb_transfer.TransferResult)
        self.assertIs(transfer_reverb, reverb_transfer.transfer_reverb)
        first = self.dev[2]
        second = transfer_reverb(bench(2), self.source, seed=42)
        np.testing.assert_array_equal(first.audio, second.audio)
        np.testing.assert_array_equal(first.rir, second.rir)
        other = transfer_reverb(bench(2), self.source, seed=43)
        self.assertFalse(np.array_equal(first.rir, other.rir))
        self.assertEqual(first.rt60_bands, other.rt60_bands)

    def test_development_room_order_and_approximate_decay(self):
        for i, target in {1: .15, 2: .29, 3: .06, 5: .51, 12: .52, 14: 1.29, 18: 2.29}.items():
            with self.subTest(room=i):
                r = self.dev[i]
                self.assertAlmostEqual(r.rt60_broadband, target, delta=max(.045, .25 * target))
                self.assertEqual(r.mode_used, "hybrid_wpe")
                self.assertTrue(0 <= r.confidence <= 1)
        for i, j in ((3, 1), (1, 2), (2, 5), (2, 12), (12, 14), (5, 14), (14, 18)):
            self.assertLess(self.dev[i].rt60_broadband, self.dev[j].rt60_broadband)
            self.assertGreater(self.dev[i].drr_db, self.dev[j].drr_db)

    def test_negative_control_and_subtle_reflections(self):
        car = self.dev[3]
        self.assertGreater(car.drr_db, 22)
        self.assertLess(np.linalg.norm(car.rir[1:]), .08)
        for i in (1, 2, 5, 12):
            r = self.dev[i]
            h = r.rir
            self.assertEqual(h[0], 1.)
            self.assertFalse(h[1:240].any())
            self.assertGreater(np.linalg.norm(h[240:2400]), .1)
            self.assertGreater(10 * np.log10(np.sum(h[:2400]**2) / np.sum(h[2400:]**2)), 7.)
            self.assertAlmostEqual(-20 * np.log10(np.linalg.norm(h[1:])), r.drr_db, places=6)
            self.assertTrue(all(abs(g) <= 3 for g in r.wet_eq_db.values()))

    def test_fallback_room_is_dense_and_dark(self):
        # Regression: sparse full-band taps sounded metallic on dubbed dialogue.
        sr = 44100
        blank = Room(.1, {}, 19., 20., {}, "auto", .3, [])
        room = _fallback_room(blank, .25, 9., sr)
        freq = np.fft.rfftfreq(1 << 16, 1 / sr)

        def level(h, lo, hi):
            power = np.abs(np.fft.rfft(h, 1 << 16))**2
            return 10 * np.log10(power[(freq >= lo) & (freq < hi)].mean())

        for seed in range(42, 50):
            wet = synthesize(room, sr, seed, 1., 0.)
            wet[0] = 0.
            energy = np.sort(wet**2)[::-1]
            self.assertLess(energy[:12].sum() / energy.sum(), .15)
            self.assertLess(level(wet, 4000, 8000) - level(wet, 500, 2000), -3.)
            # Treble damping must not be paid back as a louder speech band.
            room.damping, saved = {}, room.damping
            flat = synthesize(room, sr, seed, 1., 0.)
            room.damping = saved
            flat[0] = 0.
            self.assertAlmostEqual(level(wet, 500, 1000), level(flat, 500, 1000), delta=.5)

    def test_waveform_and_loudness(self):
        dry, sr = self.source
        for r in self.dev.values():
            self.assertEqual(r.sample_rate, sr)
            self.assertEqual(r.audio.dtype, np.float32)
            self.assertEqual(r.audio.shape, (len(dry) + len(r.rir) - 1,))
            self.assertTrue(np.isfinite(r.audio).all())
            self.assertLessEqual(np.max(np.abs(r.audio)), 10**(-1/20))
            self.assertAlmostEqual(np.linalg.norm(r.audio[:len(dry)]) / np.linalg.norm(dry),
                                   1., places=5)

    def test_bandwidth_and_noisy_references(self):
        for pattern in ("ref_09_*", "ref_10_*", "ref_11_*", "ref_real_15_*", "ref_real_01_*"):
            with self.subTest(reference=pattern):
                r = transfer_reverb(real(pattern), self.source)
                self.assertEqual(r.sample_rate, 48000)
                self.assertLess(r.rt60_bands[16000], r.rt60_bands[8000])
                self.assertIn("bandwidth", " ".join(r.warnings))
                self.assertTrue(0 <= r.confidence <= 1)
                if pattern in ("ref_09_*", "ref_10_*", "ref_11_*", "ref_real_15_*"):
                    self.assertLess(r.rt60_bands[8000], r.rt60_bands[4000])
                if pattern in ("ref_10_*", "ref_11_*"):
                    self.assertLess(r.confidence, .5)
                    self.assertEqual(r.mode_used, "parametric_fallback")
                    self.assertFalse(any(r.wet_eq_db.values()))

    def test_synthetic_decay_order(self):
        sr = 16000
        rng = np.random.default_rng(8831)
        dry = np.zeros(sr * 6)
        for start in range(0, len(dry), sr):
            dry[start:start + 6400] = rng.normal(0, .02, 6400)
        results = []
        for rt, drr in ((.3, 10), (1.5, 0)):
            t = np.arange(2 * sr) / sr
            h = rng.standard_normal(len(t)) * 10**(-3 * t / rt)
            h[:80] = 0.
            h *= 10**(-drr / 20) / np.linalg.norm(h)
            h[0] = 1.
            ref = signal.fftconvolve(dry, h)[:len(dry)]
            r = transfer_reverb((ref, sr), (dry, sr))
            self.assertEqual(max(r.rt60_bands), 4000)
            self.assertEqual(r.sample_rate, sr)
            self.assertAlmostEqual(r.rt60_broadband, rt, delta=.35 * rt)
            results.append(r)
        small, large = results
        self.assertLess(small.rt60_broadband, large.rt60_broadband)
        self.assertGreater(small.drr_db, large.drr_db)

    def test_fallback(self):
        manual = transfer_reverb(bench(2), self.source, mode="parametric")
        self.assertEqual(manual.mode_used, "parametric")
        with patch("reverb_transfer.analysis._wpe_ratio", side_effect=np.linalg.LinAlgError):
            fallback = transfer_reverb(bench(2), self.source, mode="hybrid_wpe")
        self.assertEqual(fallback.mode_used, "parametric_fallback")
        self.assertTrue(fallback.warnings)
        np.testing.assert_array_equal(fallback.audio, manual.audio)
        for x in (np.zeros(10), np.random.default_rng(42).standard_normal(48000)):
            r = transfer_reverb((x, 16000), self.source)
            self.assertEqual(r.mode_used, "parametric_fallback")
            self.assertLess(r.confidence, .2)
            self.assertGreater(r.drr_db, 20)

    def test_peak_safety_and_pcm16(self):
        sr = 24000
        # Between-sample maxima exceed the sampled peak by about 3 dB.
        hot = np.sin(np.arange(sr) * np.pi / 2 + np.pi / 4) * 1.3
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "result.wav"
            r = transfer_reverb(bench(2), (hot, sr), output_path=path, match_loudness=False)
            rate, data = wavfile.read(path)
            self.assertEqual(rate, sr)
            self.assertEqual(data.ndim, 1)
            self.assertEqual(data.dtype, np.int16)
            np.testing.assert_allclose(data / 32768, r.audio, atol=1 / 32768)
            for x in (data / 32768, r.audio):
                self.assertLessEqual(np.max(np.abs(signal.resample_poly(x, 8, 1))), 10**(-1/20))

    def test_wet_controls_and_invalid_inputs(self):
        dry, sr = self.source
        bypass = transfer_reverb(bench(1), (np.column_stack((dry, dry)), sr), wet_scale=0)
        np.testing.assert_allclose(bypass.audio[:len(dry)], dry, atol=1e-7)
        reduced = transfer_reverb(bench(1), self.source, wet_scale=.5, drr_offset_db=6)
        np.testing.assert_allclose(reduced.rir[1:], self.dev[1].rir[1:] * .5 * 10**(-6/20))
        for controls in (dict(wet_scale=-1), dict(mode="bad"), dict(drr_offset_db=np.inf)):
            with self.assertRaises(ValueError):
                transfer_reverb(self.source, self.source, **controls)
        for bad in (np.array([]), np.array([np.nan]), np.ones((3, 3, 3))):
            with self.assertRaises(ValueError):
                transfer_reverb((bad, sr), self.source)

    def test_slow_decay_continuous_speech_and_edge_cases(self):
        # Regression: continuous reverberant speech without long pauses should
        # back off window span rather than collapsing to near-dry (DRR > 25 dB).
        sr = 16000
        rng = np.random.default_rng(7712)
        dry = np.zeros(sr * 6)
        for start in range(0, len(dry), int(sr * 0.70)):
            end = min(len(dry), start + int(sr * 0.30))
            dry[start:end] = rng.normal(0, .02, end - start)
        t = np.arange(2 * sr) / sr
        h = rng.standard_normal(len(t)) * 10**(-3 * t / 1.2)
        h[:80] = 0.
        h *= 10**(-1 / 20) / np.linalg.norm(h)
        h[0] = 1.
        ref = signal.fftconvolve(dry, h)[:len(dry)]
        res = transfer_reverb((ref, sr), (dry, sr))
        self.assertGreater(res.rt60_broadband, .4)
        self.assertLess(res.drr_db, 15.)
        self.assertGreater(res.confidence, .4)

        # Silent source and clipped/hot reference should both produce finite, safe audio.
        sr = 16000
        silent = transfer_reverb(bench(2), (np.zeros(sr), sr))
        self.assertTrue(np.isfinite(silent.audio).all())
        self.assertEqual(np.max(np.abs(silent.audio)), 0.)

        hot_ref = np.clip(self.source[0] * 10., -1., 1.)
        clipped = transfer_reverb((hot_ref, self.source[1]), self.source)
        self.assertTrue(np.isfinite(clipped.audio).all())
        self.assertLessEqual(np.max(np.abs(clipped.audio)), 10**(-1/20))

    def test_gated_pause_resilience_and_reference_pooling(self):
        # Hard-gated digital-silence pauses in a subtle room should not collapse
        # the estimate to near-dry, while bench_03 remains > 22 dB DRR.
        sr, pcm = wavfile.read(bench(1))
        ref = pcm.astype(np.float64) / 32768.0
        gated = ref.copy()
        # Insert 12% hard digital-zero silence pauses.
        for start in range(int(sr * 0.8), len(gated) - int(sr * 0.25), int(sr * 1.6)):
            gated[start:start + int(sr * 0.22)] = 0.0
        res = transfer_reverb((gated, sr), self.source)
        self.assertLess(res.drr_db, 16.0)
        self.assertGreater(res.rt60_broadband, 0.08)

        # Pooling short clips should raise confidence above isolated short clips.
        chunks = [(ref[i:i + int(sr * 0.9)], sr) for i in range(0, int(sr * 3.6), int(sr * 0.9))]
        pooled = transfer_reverb(chunks, self.source)
        self.assertGreater(pooled.confidence, 0.6)
        self.assertEqual(pooled.mode_used, "hybrid_wpe")
        with self.assertRaises(ValueError):
            transfer_reverb([], self.source)

    def test_dry_and_stripped_references_are_flagged(self):
        def check(ref, name):
            with self.subTest(reference=name):
                r = transfer_reverb(ref, self.source)
                self.assertLess(r.confidence, .5)
                self.assertGreater(r.drr_db, 14.)
                self.assertIn("Weak late-tail evidence", " ".join(r.warnings))
                self.assertFalse(any(r.wet_eq_db.values()))

        for pattern in ("src_01_*.wav", "src_02_*.wav", "src_05_*.wav", "src_06_*.wav"):
            check(sample("source", pattern), pattern)
        # A separator-like gate that zeros everything 34 dB below the loudest frame.
        sr, pcm = wavfile.read(SOURCE)
        x = pcm / 32768
        level = np.sqrt(np.convolve(x**2, np.ones(sr // 50) / (sr // 50), "same"))
        check((np.where(level > .02 * level.max(), x, 0.), sr), "gated")

        # Real and synthetic subtle rooms on the same voice stay confident and wetter.
        for i in (1, 2, 5, 12):
            self.assertGreater(self.dev[i].confidence, .6)
            self.assertLess(self.dev[i].drr_db, 12.)
        drr = []
        for rt, target in ((.15, 10), (.3, 5), (.3, 0), (.5, 5)):
            t = np.arange(sr) / sr
            h = np.random.default_rng(8831).standard_normal(sr) * 10**(-3 * t / rt)
            h[:sr // 200] = 0.
            h *= 10**(-target / 20) / np.linalg.norm(h)
            h[0] = 1.
            r = transfer_reverb((signal.fftconvolve(x, h)[:len(x)], sr), self.source)
            self.assertGreater(r.confidence, .6)
            drr.append(r.drr_db)
        self.assertLess(max(drr[1:]), 8.)
        self.assertLess(drr[2], drr[1])
        self.assertGreater(drr[0], max(drr[1:]) + 2)

    def test_limiter_preserves_loudness_of_hot_speech(self):
        dry, sr = self.source
        hot = dry / np.max(np.abs(dry)) * 1.1  # Isolated peaks exceed full scale.
        r = transfer_reverb(bench(2), (hot, sr))
        peak = np.max(np.abs(signal.resample_poly(r.audio.astype(float), 8, 1)))
        self.assertLessEqual(peak, 10**(-1/20))
        change = 20 * np.log10(np.linalg.norm(r.audio[:len(hot)]) / np.linalg.norm(hot))
        unlimited = signal.fftconvolve(hot, r.rir)
        unlimited *= np.linalg.norm(hot) / np.linalg.norm(unlimited[:len(hot)])
        whole_clip = -1.1 - 20 * np.log10(np.max(np.abs(unlimited)))
        self.assertLess(whole_clip, -2.)
        self.assertGreater(change, whole_clip / 5)

        # One gain serves both channels, and audio away from a peak is untouched.
        x = np.tile(.2 * np.sin(np.arange(sr) * .05)[:, None], (1, 2))
        x[sr // 2, 0] = 1.5
        y = limit_true_peak(x, sr)
        np.testing.assert_array_equal(y[:sr // 2 - sr // 50], x[:sr // 2 - sr // 50])
        np.testing.assert_array_equal(y[sr // 2 + sr // 5:], x[sr // 2 + sr // 5:])
        near = slice(sr // 2 + 5, sr // 2 + 50)
        np.testing.assert_allclose(y[near, 0], y[near, 1])
        self.assertLess(np.max(np.abs(y[near, 1] / x[near, 1])), .7)

    def test_optional_eq_match_is_bounded(self):
        dry, sr = self.source
        off = transfer_reverb(bench(2), self.source, eq_match_strength=0.)
        np.testing.assert_array_equal(off.audio, self.dev[2].audio)
        self.assertEqual(off.direct_eq_db, {})
        # The same voice with a 10 dB high shelf stands in for a bright booth mic.
        spectrum = np.fft.rfft(dry)
        freq = np.fft.rfftfreq(len(dry), 1 / sr)
        shelf = 10 * np.clip(np.log2(np.maximum(freq, 1) / 2500), 0, 1)
        bright = np.fft.irfft(spectrum * 10**(shelf / 20), len(dry)) * .3
        half = transfer_reverb(self.source, (bright, sr), eq_match_strength=.3, wet_scale=0)
        full = transfer_reverb(self.source, (bright, sr), eq_match_strength=1., wet_scale=0)
        self.assertAlmostEqual(half.direct_eq_db[8000], -3., delta=.7)
        self.assertAlmostEqual(full.direct_eq_db[8000], -4.5, delta=.2)
        self.assertLess(abs(full.direct_eq_db[1000]), 1.)
        for r in (half, full):
            self.assertTrue(all(-4.6 <= g <= 4.1 for g in r.direct_eq_db.values()))
        # Zero phase keeps lip sync.
        corr = signal.correlate(full.audio[:len(dry)], bright, "full", "fft")
        self.assertEqual(int(np.argmax(corr)) - len(dry) + 1, 0)
        same = transfer_reverb(self.source, self.source, eq_match_strength=1.)
        self.assertLess(max(map(abs, same.direct_eq_db.values())), .01)
        for bad in (-1., np.nan):
            with self.assertRaises(ValueError):
                transfer_reverb(self.source, self.source, eq_match_strength=bad)

    def make_track(self):
        """Two scenes, split by a 4 s pause, with different reference rooms."""
        rate, pcm = wavfile.read(SOURCE)
        voice = pcm[:, 0] if pcm.ndim == 2 else pcm
        voice = signal.resample_poly(voice / 32768, 16000, rate)
        sr = 16000
        line = voice[:int(2.5 * sr)] * np.hanning(int(2.5 * sr))**.05
        starts = [int(t * sr) for t in (.5, 3.8, 7.1, 13.6, 16.9, 20.2)]
        source = np.zeros(24 * sr)
        for start in starts:
            source[start:start + len(line)] = line
        refs = []
        for rt, drr in ((.2, 8), (1.2, 0)):
            t = np.arange(int(1.5 * sr)) / sr
            h = np.random.default_rng(5).standard_normal(len(t)) * 10**(-3 * t / rt)
            h[:80] = 0.
            h *= 10**(-drr / 20) / np.linalg.norm(h)
            h[0] = 1.
            refs.append(signal.fftconvolve(source, h)[:len(source)])
        cut = int(12.5 * sr)
        return np.r_[refs[0][:cut], refs[1][cut:]], source, sr, starts, len(line)

    def test_track_regions_scenes_length_and_tails(self):
        ref, source, sr, starts, size = self.make_track()
        r = transfer_reverb_track((ref, sr), (source, sr), merge_gap_ms=500.)
        self.assertEqual(r.audio.shape, source.shape)
        self.assertEqual((r.sample_rate, r.scene_count, r.scene_break_count), (sr, 2, 1))
        self.assertEqual([x.scene for x in r.regions], [0, 0, 0, 1, 1, 1])
        for region, start in zip(r.regions, starts):
            self.assertLessEqual(region.start, start + sr // 5)
            # No window edge touches audible speech.
            for edge in (region.start, region.end):
                self.assertLess(np.sqrt(np.mean(source[edge - 80:edge + 80]**2)), 10**(-55/20))
            for a, b in region.pool_spans_s:
                self.assertTrue(b < 12.5 if region.scene == 0 else a > 12.5)
            self.assertGreater(region.pool_s, 4.)
        self.assertLess(r.regions[0].rt60 * 2, r.regions[-1].rt60)
        # Decays continue past the region. Audio before the first one is untouched.
        first, last = r.regions[0], r.regions[-1]
        np.testing.assert_array_equal(r.audio[:first.start], source[:first.start].astype(np.float32))
        tail = r.audio[last.end:last.end + sr // 5]
        self.assertGreater(np.linalg.norm(tail), 10 * np.linalg.norm(source[last.end:last.end + sr // 5]))
        self.assertLess(np.max(np.abs(np.diff(tail))), .05)
        corr = signal.correlate(r.audio, source, "full", "fft")
        self.assertEqual(int(np.argmax(corr)) - len(source) + 1, 0)
        self.assertEqual(r.clipped_samples, 0)

    def test_track_overlap_add_matches_direct_sum(self):
        ref, source, sr, *_ = self.make_track()
        r = transfer_reverb_track((ref, sr), (source, sr), wet_scale=0)
        np.testing.assert_allclose(r.audio, source, atol=1e-6)
        # A fixed long room on closely spaced lines makes each decay overlap the
        # next region. The timeline must equal the sum of separately rendered lines.
        size = int(1.2 * sr)
        line = .15 * source[int(.6 * sr):int(.6 * sr) + size]
        parts = [np.zeros(9 * sr) for _ in range(4)]
        for i, part in enumerate(parts):
            start = int((.5 + 1.7 * i) * sr)
            part[start:start + size] = line
        controls = dict(fallback_rt60=1.5, fallback_drr_db=0.)
        silence = (np.zeros(sr), sr)
        whole = transfer_reverb_track(silence, (sum(parts), sr), **controls)
        single = [transfer_reverb_track(silence, (part, sr), **controls) for part in parts]
        self.assertEqual(len(whole.regions), 4)
        np.testing.assert_allclose(whole.audio, sum(r.audio for r in single), atol=1e-5)
        after = whole.regions[1].start
        self.assertGreater(np.max(np.abs(single[0].audio[after:])), .001)

    def test_track_channels_fallback_and_pcm(self):
        ref, source, sr, *_ = self.make_track()
        source = source[:12 * sr] / np.max(np.abs(source)) * .99
        stereo = np.column_stack((source, source))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "track.wav"
            # A dry reference must trigger the caller's room, and say so.
            r = transfer_reverb_track((stereo, sr), (stereo, sr), path,
                                      fallback_rt60=.25, fallback_drr_db=9.)
            rate, pcm = wavfile.read(path)
        self.assertEqual((rate, pcm.shape, pcm.dtype), (sr, stereo.shape, np.int16))
        np.testing.assert_allclose(pcm / 32768, r.audio, atol=1 / 32768)
        np.testing.assert_array_equal(r.audio[:, 0], r.audio[:, 1])
        self.assertEqual(r.fallback_count, len(r.regions))
        self.assertTrue(all(x.rt60 == .25 and x.drr_db == 9. and x.confidence < .5
                            for x in r.regions))
        peak = np.max(np.abs(signal.resample_poly(r.audio.astype(float), 8, 1, axis=0)))
        self.assertLessEqual(peak, 10**(-1/20))
        plain = transfer_reverb_track((stereo, sr), (stereo, sr))
        self.assertEqual(plain.fallback_count, 0)
        self.assertGreater(min(x.drr_db for x in plain.regions), 14.)
        silent = transfer_reverb_track((ref, sr), (np.zeros(sr), sr))
        self.assertFalse(silent.regions or silent.audio.any())
        for bad in (dict(fallback_rt60=0.), dict(scene_break_s=-1.), dict(mode="bad")):
            with self.assertRaises(ValueError):
                transfer_reverb_track((ref, sr), (source, sr), **bad)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cli.wav"
            output = subprocess.check_output([sys.executable, str(ROOT / "transfer_reverb.py"),
                                              str(bench(1)), str(SOURCE), str(path),
                                              "--mode", "parametric", "--seed", "7"])
            self.assertEqual(json.loads(output)["mode_used"], "parametric")
            self.assertEqual(wavfile.read(path)[0], 48000)


if __name__ == "__main__":
    unittest.main()
