# Final Report: Reference-Based Room Reverb Transfer

**Status:** Stages 1, 2, and 3 complete — ready for final review

---

## 1. Deliverables Summary

1. **Reusable Python Script & Package**
   - Public Python function `transfer_reverb(reference, source, ...)` and CLI entrypoint (`transfer_reverb.py`) accepting any monaural or stereo audio file/array.
   - Returns processed audio (preserving the dry source's native sample rate, zero clipping, matched RMS), synthesized deterministic RIR, estimated subband `T60(f)`, calibrated DRR, early-to-late ratio, mixing time, bounded wet-path coloration, confidence score, and explicit warnings.
   - Zero heavy ML dependencies (`numpy`, `scipy`, optional `soundfile` with SciPy WAV fallback); runs in ~0.05–0.35 s per clip on CPU (up to ~2.4 s for 2 s cavernous tails).
   - **11/11 automated unit & integration tests passing** (determinism, oversampled true-peak safety, sample-rate preservation, monotonic room ordering, near-dry negative control, noisy/silent/clipped edge cases, CLI).

2. **20 Real-Room Comparison Sets (Reference / Dry Source / Processed Output)**
   - All 20 references are **genuine real-room speech recordings** with verified explicit open licenses (`CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0`, or `Public Domain`), covering 5 room regimes (12 Subtle/Real-World Dialogue cases + 8 Large/Cavernous Stress Tests).
   - Paired across 8 clean dry source clips (4 primary studio/anechoic VCTK/EARS controls + 4 secondary LibriTTS-R diversity voices).
   - Includes a self-contained offline A/B/C browser player defaulting to **Subtle Dialogue (Cases 01–12)**, with a toggle for **Large / Cavernous Stress Tests (Cases 13–20)**.

3. **Controlled Ground-Truth Benchmark Evaluation**
   - Separate 15-room measured-RIR benchmark (7 development rooms + 8 held-out rooms, including a near-dry car interior negative control) used for calibration and generalization checks.

---

## 2. Honest Findings & Observed Limitations

### Objective Benchmark Results (15 Controlled Rooms)
- **Subtle Dialogue Dev (n=4):** `T60` MAE `0.022 s` (`7.7%` MAPE), mean DRR `6.83 dB`, mean `C50` `18.00 dB`.
- **Subtle Dialogue Held-Out (n=4):** `T60` MAE `0.149 s` (`22.9%` MAPE), mean DRR `5.65 dB`, mean `C50` `13.94 dB` (driven by high-DRR close-miked `bench_08` tiled hallway where steep direct-to-tail drop underestimates late decay).
- **Near-Dry Negative Control (`bench_03` car interior):** `T60 = 0.070 s`, `DRR = 25.28 dB`, `C50 = 64.2 dB` — zero hallucinated reverb.
- **Technical integrity (all 20 Stage 3 cases + 15 benchmarks):** 0 clipped samples, 100% native sample-rate preservation (24 kHz / 48 kHz), tight loudness matching (`|ΔRMS| ≤ 0.68 dB`).

### Perceptual Listening Findings & Remaining Gaps
1. **Medium, Large & Cavernous rooms work reliably:** Real-room cases with clear reverberation cues (`Cases 06, 09, 11, 13, 14, 17, 18, 19, 20`) transferred cleanly with natural room presence and zero metallic artifacts.
2. **Subtle TV/film rooms remain genuinely subtle (sometimes still close to dry):** Even after recalibrating Case 10 (IDIAP Conference Room) from `13.5 dB` to `8.7 dB` DRR, A/B listening still felt quite close to the dry source because the direct-path speech dominates loudness-matched dialogue. Users can optionally adjust `drr_offset_db` (e.g., `-2.0` to `-3.0 dB`) or `wet_scale` in the API/CLI when a more pronounced room feel is desired.
3. **Room-type timbre vs. generic room presence:** Parametric synthesis cleanly captures *room size, decay length, and wet/dry distance*, but does not clone exact room-specific early-reflection geometry (e.g., distinguishing a specific kitchen's cabinets from an apartment of similar `T60`).
4. **Known edge cases from adversarial review:**
   - **Very clean, sharp-pause reflective clips (`Case 08`):** A steep `>29 dB` drop in 60 ms triggered the near-dry detector (`DRR = 25.4 dB`).
   - **Noisy near-dry speech:** Adding heavy `10 dB` SNR white noise to the near-dry car clip drops estimated DRR from `25.3 dB` to `~9.3 dB` because noise masks the fast decay cliff.
   - **Perceptual metrics:** Objective `STOI` was skipped because `pystoi` is not installed in the base environment; perceptual quality was verified via direct A/B/C listening across all 20 cases.
