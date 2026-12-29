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
