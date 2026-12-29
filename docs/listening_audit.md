# Stage 3 Perceptual Listening Audit (All 20 Cases)

**Date:** 2026-12-29  
**Listener:** Project Owner (A/B/C listening: Reference vs. Dry Source vs. Processed Output)

## Summary
- **Large / Cavernous Stress Tests (Cases 13–20):** 6/8 passed cleanly (`13, 14, 17, 18, 19, 20`); 2 were too dry (`15` at 15.2 dB DRR, `16` at 11.8 dB DRR).
- **Subtle / Natural Dialogue Rooms (Cases 01–12 — Cynapto Primary Target):** Only 4/12 passed cleanly (`02` partial, `06`, `09`, `11`). Two exact root causes emerged:
  1. **Subtle-room DRR too dry (`DRR > 11.5 dB`):** Every case where DRR exceeded ~11.5 dB (`01, 03, 04, 05, 10, 15, 16`) sounded barely distinguishable from the dry source. Every clean case in `DRR = 6.7–10.7 dB` (`06, 09, 11, 13, 14, 19`) sounded natural and convincingly in-room.
  2. **Unusable reference slices:** Four references had no clear speech or heavy distortion/noise (`07` no speaker, `08` distorted/crowded, `12` no speaker, `03` wind/noise blur), plus `01` was too close-miked to hear the room.

## Full 20-Case Log

| Case | Room | Est T60 (s) | DRR (dB) | Mode | Verdict | Listening Notes |
| :---: | :--- | ---: | ---: | :--- | :--- | :--- |
| 01 | Small Office | 0.20 | 12.1 | hybrid_wpe | Too dry / weak ref | Cannot hear room even in reference; processed very close to dry. |
| 02 | Small Apartment | 0.26 | 11.5 | hybrid_wpe | Partial pass | Audible room shift closer to ref, though raspy reference voice makes exact match hard. |
| 03 | Small Home | 0.20 | 13.9 | fallback | Replace ref / too dry | Heavy background wind/noise blur in ref; processed identical to dry. |
| 04 | Mic Voice Test | 0.15 | 14.4 | hybrid_wpe | Too dry | Processed sounds nearly identical to dry source. |
| 05 | Kitchen Conv. | 0.16 | 12.6 | hybrid_wpe | Too dry | Barely audible difference between dry and processed. |
| 06 | Kitchen Dialogue | 0.30 | 9.2 | hybrid_wpe | **Pass** | Clean, natural room echo; voice travels through room slightly. |
| 07 | Grand Hallway | 1.49 | 1.3 | hybrid_wpe | **Replace ref** | No speech in reference clip (processed output itself sounded bouncy/good). |
| 08 | Hallway Foyer | 0.17 | 13.6 | hybrid_wpe | **Replace ref** | Reference clip distorted/crowded; hard to compare. |
| 09 | Edinburgh Meeting | 0.43 | 6.8 | hybrid_wpe | **Pass** | Convincing meeting-room mic sound; accurate room feel. |
| 10 | IDIAP Conference | 0.21 | 13.5 | fallback | Too dry | Too dry; `+3 dB` low-confidence DRR penalty choked out conference room sound. |
| 11 | TNO Conference | 0.36 | 10.7 | fallback | **Pass** | Subtle conference room; audible and natural ("sort of ideal"). |
| 12 | Univ. Classroom | 0.58 | 8.2 | fallback | **Replace ref** | Processed sounds convincingly like a large classroom, but no speaker in reference. |
| 13 | Lecture Hall | 0.78 | 6.7 | fallback | **Pass** | Clear cues in reference; clearly audible match in processed output. |
| 14 | Oxford Town Hall | 0.36 | 7.0 | hybrid_wpe | **Pass** | Clearly hears the reference surroundings in processed output. |
| 15 | Sarada Auditorium | 0.13 | 15.2 | hybrid_wpe | Too dry | Missed the subtle syllable carry present in reference. |
| 16 | DECUS Hall | 0.24 | 11.8 | hybrid_wpe | Too dry | Still too close to dry; doesn't convey hall size. |
| 17 | Christ Cathedral | 0.91 | 4.1 | hybrid_wpe | **Pass** (slightly hot) | Definitely captures cathedral; maybe a touch too wet. |
| 18 | St. Augustine Cath. | 1.64 | -0.9 | hybrid_wpe | **Pass** | Captures cathedral well. |
| 19 | St. Andrew Chapel | 0.38 | 9.1 | hybrid_wpe | **Pass** | Solid match. |
| 20 | Brick Drain Tunnel | 1.99 | 0.0 | hybrid_wpe | **Pass** | Captures tunnel reverb well. |

## Action Plan (Driven by Cynapto Feedback + Listening Audit)
1. **Tune subtle-room DRR & early-reflection audibility (`src/reverb_transfer/analysis.py`):**
   - Flatten the DRR prior slope for short rooms (`T60 = 0.15–0.35 s`) so real subtle rooms land in the audible `~7.5–10.5 dB` sweet spot instead of `12–15 dB`, while keeping the near-dry car negative control (`bench_03`) at `> 22 dB` via the `dry` detector.
   - Reduce/remove the `+3 dB` low-confidence DRR penalty on noisy real rooms (like Case 10 IDIAP) so moderate-SNR conference rooms don't collapse toward dry.
   - Slightly soften extreme cathedral wet gain by ~1 dB (per Case 17 "maybe a little much").
2. **Replace the 5 weak/bad subtle-room reference clips (`01, 03, 07, 08, 12`)** with clean, single-speaker real-room recordings that have clearly audible subtle room presence (TV/film interior dialogue feel).
3. **Re-run tests, benchmark eval, and regenerate all 20 Stage 3 outputs** for a quick re-listen on the updated subtle cases.

## Post-Tuning Final Pass (2026-12-29)
- Recalibrated subtle-room DRR (`slope = 5.0` for `rt < 0.5 s`, softened `+1.0 dB` low-confidence penalty, `+0.9 dB` cathedral rein-in) and replaced the 5 flagged references (`01, 03, 07, 08, 12`) with auditioned single-speaker real-room recordings.
- Re-listened to **Case 10 (IDIAP Conference Room)** at `DRR = 8.67 dB` (down from `13.50 dB`): still perceived as very close to the dry source volume. Keeping this pass as final and documenting the subtle-dialogue loudness/early-reflection gap transparently in `docs/final_report.md`.
