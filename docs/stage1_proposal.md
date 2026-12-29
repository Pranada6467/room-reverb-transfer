# Stage 1 Proposal: Reference-Based Room Reverb Transfer

**Status:** Ready for sample & approach review (implementation begins after approval)

---

## 1. Goal & Scope

Given two monaural speech clips:
- **Reference:** Speech recorded in a real room with noticeable reverb and room ambience.
- **Source:** Clean, dry speech without room effects.

**Objective:** Extract the acoustic signature of the reference room from the reference speech alone and apply it to the dry source so it sounds recorded in the same space, while preserving speech clarity and speaker identity.

Reverberant speech follows `y(t) = (s * h)(t) + n(t)`, where `h(t)` is the room impulse response (RIR) and `n(t)` is ambient noise.
- **Transferred:** Early reflections, frequency-dependent decay time (`T60(f)`), early-to-late energy balance (DRR / `C50`), and coarse wet-path tonal coloration.
- **Excluded by default:** Background noise `n(t)`, competing speakers, and the reference speaker's vocal timbre.

---

## 2. Proposed Technical Approach

Naive spectral deconvolution (`Y / S_hat`) amplifies speech formant nulls and pauses, causing metallic ringing and breaking down on long reverb tails. End-to-end neural RIR models are typically locked to 16 kHz and 1–2 s windows and degrade on real-world recordings.

We propose a **Hybrid Dereverb-Guided Parametric RIR Pipeline**: use lightweight dereverberation (WPE) as an estimation aid to separate early speech from the late reverb tail, extract calibrated room parameters, synthesize a clean deterministic RIR, and convolve it with the dry source.

```mermaid title="Reference-Based Room Reverb Transfer Pipeline"
flowchart LR
    Ref["Reference Speech"] --> Pre["Preprocess (VAD, Noise Floor, Bandwidth)"]
    Pre --> WPE["Adaptive WPE Separation"]
    WPE --> Early["Early + Direct Estimate"]
    WPE --> Late["Late Reverb Tail"]
    Early --> Analyze["Multi-Band Acoustic Analysis"]
    Late --> Analyze
    Analyze --> Synth["Parametric RIR Synthesis"]
    Dry["Dry Source Speech"] --> Conv["FFT Convolution + Loudness Match"]
    Synth --> Conv
    Conv --> Out["Processed Output + Diagnostics"]
```

### Key Safeguards
- **Calibrated early-to-late ratio:** Because WPE keeps early reflections with the direct voice, the separated energy ratio is calibrated against measured RIRs rather than treated as raw DRR.
- **Adaptive WPE + confidence fallback:** WPE window, delay, and tap settings adapt to room decay and SNR. On noisy or pause-free clips, the pipeline falls back to noise-floor-compensated speech-offset decay fitting and flags low-confidence estimates.
- **Speaker-timbre protection:** The dry source's direct path (`t = 0`) stays uncolored. Bounded tonal shaping applies only to the wet reverb tail (disabled when confidence is low).
- **Bandwidth-aware across sample rates:** Analysis runs only on octave bands supported below the reference Nyquist frequency (e.g., up to 4 kHz for 16 kHz clips). Output preserves the dry source's native sample rate (24–48 kHz), with explicit high-frequency decay extrapolation above the reference bandwidth.
- **Reproducible API:** A reusable Python function returning the processed waveform, synthesized RIR (seeded for determinism), estimated room parameters (`T60` bands, early-to-late ratio, mixing time, wet coloration), and confidence diagnostics.

### Evaluation Plan (Stage 2)
1. **Controlled RIR benchmark:** Calibrate on development rooms and evaluate on held-out rooms by comparing outputs against the **same dry utterance** convolved with the known measured RIR (subband `T60` error, DRR/`C50` error, STOI, Log-Spectral Distance).
2. **Real-room validation:** Evaluate across all 20 genuine room recordings with independent blind metrics, loudness/peak checks, and a blinded listening pass for room similarity, speaker preservation, and intelligibility.

---

## 3. Selected Reference Samples (20 Genuine Real-Room Recordings)

All 20 clips are **real human speech recorded in physical spaces** (4 clips per room regime), standardized to mono 16-bit PCM WAV (6.6–9.5 s), verified for zero clipping, active speech, clean pause/decay endings, and explicit open licenses (`CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0`, or `Public Domain`).

| # | Room Category | Space / Recording Context | Dur (s) | SR (kHz) | License |
| :--- | :--- | :--- | ---: | ---: | :--- |
| 01 | Small / Tight | Small county office interview (Las Animas County, CO) | 8.0 | 44.1 | Public Domain |
| 02 | Small / Tight | Small residential apartment interview | 7.0 | 44.1 | Public Domain |
| 03 | Small / Tight | Small residential home oral history interview | 7.5 | 44.1 | Public Domain |
| 04 | Small / Tight | Small residential room microphone voice test | 9.5 | 44.1 | CC0-1.0 |
| 05 | Small Reflective | Hard-surfaced residential kitchen conversation | 7.0 | 48.0 | CC-BY-4.0 |
| 06 | Small Reflective | Hard-surfaced residential kitchen dialogue | 9.0 | 44.1 | CC-BY-4.0 |
| 07 | Small Reflective | Marble/stone White House Grand Hallway remarks | 7.5 | 44.1 | Public Domain |
| 08 | Small Reflective | Marble/stone White House Grand Hallway Foyer remarks | 9.5 | 44.1 | Public Domain |
| 09 | Medium Room | University meeting room, distant tabletop mic (AMI Edinburgh) | 7.5 | 16.0 | CC-BY-4.0 |
| 10 | Medium Room | Instrumented conference room, distant mic (AMI IDIAP) | 6.6 | 16.0 | CC-BY-4.0 |
| 11 | Medium Room | Research conference room, distant mic (AMI TNO) | 7.6 | 16.0 | CC-BY-4.0 |
| 12 | Medium Room | University classroom session (Edwin Duncan 200) | 7.0 | 44.1 | Public Domain |
| 13 | Large Hall | Live public lecture in university auditorium | 9.0 | 48.0 | CC0-1.0 |
| 14 | Large Hall | Live public talk in Oxford Town Hall | 8.5 | 44.1 | CC-BY-4.0 |
| 15 | Large Hall | Live public discourse in Sarada Auditorium | 9.0 | 48.0 | CC0-1.0 |
| 16 | Large Hall | Live conference hall talk (New Orleans) | 8.5 | 44.1 | Public Domain |
| 17 | Very Large / Cavernous | Live sermon in Christ Cathedral Episcopal Church | 9.0 | 44.1 | CC0-1.0 |
| 18 | Very Large / Cavernous | Live homily in St. Augustine Cathedral | 7.0 | 48.0 | Public Domain |
| 19 | Very Large / Cavernous | Live sermon in Chapel of Saint Andrew Episcopal Church | 8.5 | 22.1 | CC0-1.0 |
| 20 | Very Large / Cavernous | Brick/concrete drain tunnel echo voice test | 8.0 | 44.1 | CC-BY-3.0 |

*Note on separate calibration set:* Alongside these 20 real-room references, we maintain a separate internal set of 15 measured-RIR convolutions (including a near-dry car interior negative control) solely for Stage 2 parameter calibration and ground-truth math verification.

---

## 4. Selected Clean, Dry Source Samples (8 Clips)

Mono 16-bit PCM WAV (7.1–10.0 s), zero clipping, grouped into primary studio/anechoic dry controls and secondary restored speech for speaker/style diversity.

| # | Tier | Speaker & Style | Dataset | SR (kHz) | Dur (s) | License |
| :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| S1 | Primary dry | Female, British English, studio articulation | VCTK | 48.0 | 9.7 | CC-BY-4.0 |
| S2 | Primary dry | Undisclosed demographics, anechoic read speech | EARS | 48.0 | 10.0 | CC-BY-NC-4.0 |
| S3 | Primary dry | Male, British English, studio articulation | VCTK | 48.0 | 7.4 | CC-BY-4.0 |
| S4 | Primary dry | Male, American English, anechoic conversational | EARS | 48.0 | 10.0 | CC-BY-NC-4.0 |
| S5 | Secondary (restored) | Female, English, calm measured narration | LibriTTS-R | 24.0 | 8.8 | CC-BY-4.0 |
| S6 | Secondary (restored) | Female, American English, expressive storytelling | LibriTTS-R | 24.0 | 7.1 | CC-BY-4.0 |
| S7 | Secondary (restored) | Male, American English, dramatic baritone narration | LibriTTS-R | 24.0 | 9.8 | CC-BY-4.0 |
| S8 | Secondary (restored) | Male, American English, documentary narration | LibriTTS-R | 24.0 | 9.0 | CC-BY-4.0 |

---

## 5. Next Step

Please review the technical approach and sample selections above. Once approved, we will proceed to **Stage 2 (Python implementation)** and **Stage 3 (20 reference / source / processed comparison sets)**.
