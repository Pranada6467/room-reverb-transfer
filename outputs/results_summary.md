# Stage 3 · Real-room comparisons

Open [the offline player](listen_comparisons.html) and start with cases 01–12. Listen for room presence in short pauses, changes to consonants and excessive wetness. These are model estimates and automated observations. The real recordings have no measured T60 labels.

Cases follow the Stage 1 proposal. Each primary VCTK or EARS speaker appears four times. Cases 05, 10, 15 and 20 each use a different restored LibriTTS-R voice. Pairings use manifest IDs and seed 42. EARS is licensed CC-BY-NC-4.0. The player includes source and reference credits.

## Subtle / Real-World Dialogue Cases (01–12)

Median estimated T60 is 0.19 s. Case 09 has the lowest estimated DRR (6.1 dB). Saved outputs contain 0 clipped samples and 0 sample rate mismatches.

| Case | Source | T60 s | DRR dB | Early/late dB | Mix ms | Mode | Confidence | Peak dBFS | Δ RMS dB | Time s |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| [01 Small Office](cases/case_01_small_office/diagnostics.json) | src_01 | 0.118 | 11.44 | 21.29 | 22.18 | hybrid_wpe | 0.81 | -1.10 | -0.01 | 0.30 |
| [02 Small Apartment](cases/case_02_small_apartment/diagnostics.json) | src_05 | 0.256 | 9.75 | 15.82 | 28.26 | hybrid_wpe | 0.89 | -4.57 | 0.00 | 0.17 |
| [03 Small Home](cases/case_03_small_home/diagnostics.json) | src_02 | 0.158 | 9.30 | 17.71 | 23.94 | parametric_fallback | 0.44 | -2.60 | -0.00 | 0.15 |
| [04 Microphone Test](cases/case_04_microphone_test/diagnostics.json) | src_06 | 0.143 | 12.47 | 20.90 | 23.29 | hybrid_wpe | 0.71 | -3.11 | 0.00 | 0.23 |
| [05 Kitchen Conversation](cases/case_05_kitchen_conversation/diagnostics.json) | src_03 | 0.165 | 9.26 | 16.82 | 24.25 | hybrid_wpe | 0.91 | -1.10 | -0.01 | 0.19 |
| [06 Kitchen Dialogue](cases/case_06_kitchen_dialogue/diagnostics.json) | src_05 | 0.303 | 7.57 | 14.54 | 30.32 | hybrid_wpe | 0.93 | -4.75 | 0.00 | 0.19 |
| [07 Reflective Kitchen Room](cases/case_07_reflective_kitchen_room/diagnostics.json) | src_01 | 0.102 | 14.18 | 24.34 | 21.50 | hybrid_wpe | 0.55 | -1.10 | -0.01 | 0.32 |
| [08 Reflective Walled Room](cases/case_08_reflective_walled_room/diagnostics.json) | src_06 | 0.067 | 25.90 | 37.88 | 19.93 | hybrid_wpe | 0.35 | -2.89 | -0.00 | 0.21 |
| [09 Edinburgh Meeting Room](cases/case_09_edinburgh_meeting_room/diagnostics.json) | src_02 | 0.427 | 6.06 | 13.32 | 35.78 | hybrid_wpe | 0.84 | -2.71 | 0.00 | 0.17 |
| [10 IDIAP Conference Room](cases/case_10_idiap_conference_room/diagnostics.json) | src_07 | 0.211 | 8.67 | 16.15 | 26.28 | parametric_fallback | 0.36 | -1.11 | -0.00 | 0.13 |
| [11 TNO Conference Room](cases/case_11_tno_conference_room/diagnostics.json) | src_01 | 0.362 | 7.50 | 14.97 | 32.91 | parametric_fallback | 0.29 | -1.10 | -0.01 | 0.23 |
| [12 University Classroom](cases/case_12_university_classroom/diagnostics.json) | src_05 | 0.366 | 7.48 | 13.86 | 33.09 | parametric_fallback | 0.48 | -4.68 | 0.00 | 0.13 |

| Case | T60 by band (Hz=s) | Wet EQ (Hz=dB) | Warnings |
|---|---|---|---|
| 01 | 125=0.111, 250=0.114, 500=0.112, 1000=0.133, 2000=0.124, 4000=0.112, 8000=0.110, 16000=0.083 | 125=-0.334, 250=-0.180, 500=-0.303, 1000=0.715, 2000=0.282, 4000=-0.297, 8000=-0.387, 16000=-1.887 | Reference bandwidth ends at the 8000 Hz octave. Higher output bands use extrapolated decay. |
| 02 | 125=0.266, 250=0.253, 500=0.253, 1000=0.252, 2000=0.275, 4000=0.259, 8000=0.308, 16000=0.231 | 125=0.225, 250=-0.065, 500=-0.063, 1000=-0.088, 2000=0.406, 4000=0.063, 8000=1.070, 16000=-0.430 | Reference bandwidth ends at the 8000 Hz octave. Higher output bands use extrapolated decay. |
| 03 | 125=0.164, 250=0.156, 500=0.150, 1000=0.163, 2000=0.160, 4000=0.156, 8000=0.159, 16000=0.119 | 125=0.000, 250=0.000, 500=0.000, 1000=0.000, 2000=0.000, 4000=0.000, 8000=0.000, 16000=0.000 | Limited speech dynamics or high noise floor. Decay is uncertain. · WPE unavailable or unreliable. Using speech-offset fallback. · Low confidence. Wet EQ disabled and wet gain reduced. · Reference bandwidth ends at the 8000 Hz octave. Higher output bands use extrapolated decay. |
| 04 | 125=0.138, 250=0.135, 500=0.124, 1000=0.138, 2000=0.147, 4000=0.151, 8000=0.144, 16000=0.108 | 125=-0.217, 250=-0.330, 500=-0.817, 1000=-0.184, 2000=0.178, 4000=0.332, 8000=0.045, 16000=-1.455 | Reference bandwidth ends at the 8000 Hz octave. Higher output bands use extrapolated decay. |
| 05 | 125=0.142, 250=0.148, 500=0.159, 1000=0.171, 2000=0.168, 4000=0.162, 8000=0.162 | 125=-0.859, 250=-0.611, 500=-0.205, 1000=0.207, 2000=0.104, 4000=-0.106, 8000=-0.078 | — |
| 06 | 125=0.298, 250=0.274, 500=0.261, 1000=0.304, 2000=0.301, 4000=0.311, 8000=0.277, 16000=0.208 | 125=-0.099, 250=-0.574, 500=-0.865, 1000=0.032, 2000=-0.032, 4000=0.154, 8000=-0.516, 16000=-2.016 | Reference bandwidth ends at the 8000 Hz octave. Higher output bands use extrapolated decay. |
| 07 | 125=0.110, 250=0.100, 500=0.102, 1000=0.108, 2000=0.103, 4000=0.102, 8000=0.096, 16000=0.092 | 125=0.415, 250=-0.118, 500=-0.021, 1000=0.319, 2000=0.021, 4000=-0.033, 8000=-0.341, 16000=-0.629 | — |
| 08 | 125=0.066, 250=0.067, 500=0.066, 1000=0.067, 2000=0.065, 4000=0.067, 8000=0.075, 16000=0.076 | 125=0.000, 250=0.000, 500=0.000, 1000=0.000, 2000=0.000, 4000=0.000, 8000=0.000, 16000=0.000 | Weak late-tail evidence (dry or stem-separated reference). Room estimate is uncertain. · Low confidence. Wet EQ disabled and wet gain reduced. |
| 09 | 125=0.465, 250=0.414, 500=0.433, 1000=0.437, 2000=0.420, 4000=0.400, 8000=0.300, 16000=0.225 | 125=0.499, 250=-0.181, 500=0.084, 1000=0.137, 2000=-0.085, 4000=-0.380, 8000=-1.880, 16000=-3.000 | Reference bandwidth ends at the 4000 Hz octave. Higher output bands use extrapolated decay. |
| 10 | 125=0.207, 250=0.207, 500=0.198, 1000=0.218, 2000=0.214, 4000=0.208, 8000=0.156 | 125=0.000, 250=0.000, 500=0.000, 1000=0.000, 2000=0.000, 4000=0.000, 8000=0.000 | Limited speech dynamics or high noise floor. Decay is uncertain. · WPE unavailable or unreliable. Using speech-offset fallback. · Low confidence. Wet EQ disabled and wet gain reduced. · Reference bandwidth ends at the 4000 Hz octave. Higher output bands use extrapolated decay. |
| 11 | 125=0.350, 250=0.354, 500=0.341, 1000=0.362, 2000=0.362, 4000=0.361, 8000=0.271, 16000=0.203 | 125=0.000, 250=0.000, 500=0.000, 1000=0.000, 2000=0.000, 4000=0.000, 8000=0.000, 16000=0.000 | Limited speech dynamics or high noise floor. Decay is uncertain. · WPE unavailable or unreliable. Using speech-offset fallback. · Low confidence. Wet EQ disabled and wet gain reduced. · Reference bandwidth ends at the 4000 Hz octave. Higher output bands use extrapolated decay. |
| 12 | 125=0.354, 250=0.350, 500=0.330, 1000=0.362, 2000=0.370, 4000=0.372, 8000=0.366, 16000=0.274 | 125=0.000, 250=0.000, 500=0.000, 1000=0.000, 2000=0.000, 4000=0.000, 8000=0.000, 16000=0.000 | Limited speech dynamics or high noise floor. Decay is uncertain. · WPE unavailable or unreliable. Using speech-offset fallback. · Low confidence. Wet EQ disabled and wet gain reduced. · Reference bandwidth ends at the 8000 Hz octave. Higher output bands use extrapolated decay. |

## Large / Cavernous Stress Tests (13–20)

Median estimated T60 is 0.58 s. Case 18 has the lowest estimated DRR (-0.2 dB). Saved outputs contain 0 clipped samples and 0 sample rate mismatches.

| Case | Source | T60 s | DRR dB | Early/late dB | Mix ms | Mode | Confidence | Peak dBFS | Δ RMS dB | Time s |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| [13 Lecture Hall](cases/case_13_lecture_hall/diagnostics.json) | src_02 | 0.782 | 5.14 | 10.24 | 50.00 | parametric_fallback | 0.39 | -3.04 | -0.00 | 0.18 |
| [14 Oxford Town Hall](cases/case_14_oxford_town_hall/diagnostics.json) | src_06 | 0.359 | 5.60 | 12.41 | 32.82 | hybrid_wpe | 0.87 | -4.64 | 0.00 | 0.21 |
| [15 Sarada Auditorium](cases/case_15_sarada_auditorium/diagnostics.json) | src_04 | 0.124 | 12.32 | 20.93 | 22.44 | hybrid_wpe | 0.79 | -1.13 | -0.01 | 0.18 |
| [16 DECUS Conference Hall](cases/case_16_decus_conference_hall/diagnostics.json) | src_05 | 0.240 | 9.83 | 17.03 | 27.56 | hybrid_wpe | 0.73 | -4.61 | 0.00 | 0.17 |
| [17 Christ Cathedral](cases/case_17_christ_cathedral/diagnostics.json) | src_01 | 0.915 | 5.32 | 10.36 | 50.00 | hybrid_wpe | 0.62 | -1.12 | -0.00 | 0.63 |
| [18 St Augustine Cathedral](cases/case_18_st_augustine_cathedral/diagnostics.json) | src_06 | 1.636 | -0.18 | 3.38 | 50.00 | hybrid_wpe | 0.58 | -5.34 | 0.00 | 0.55 |
| [19 St Andrew Chapel](cases/case_19_st_andrew_chapel/diagnostics.json) | src_02 | 0.382 | 8.57 | 15.45 | 33.83 | hybrid_wpe | 0.93 | -3.00 | 0.00 | 0.18 |
| [20 Brick Drain Tunnel](cases/case_20_brick_drain_tunnel/diagnostics.json) | src_08 | 1.987 | 1.15 | 4.04 | 50.00 | hybrid_wpe | 0.57 | -1.88 | -0.00 | 0.42 |

| Case | T60 by band (Hz=s) | Wet EQ (Hz=dB) | Warnings |
|---|---|---|---|
| 13 | 125=0.761, 250=0.779, 500=0.761, 1000=0.770, 2000=0.795, 4000=0.812, 8000=0.734, 16000=0.727 | 125=0.000, 250=0.000, 500=0.000, 1000=0.000, 2000=0.000, 4000=0.000, 8000=0.000, 16000=0.000 | Limited speech dynamics or high noise floor. Decay is uncertain. · WPE unavailable or unreliable. Using speech-offset fallback. · Low confidence. Wet EQ disabled and wet gain reduced. |
| 14 | 125=0.372, 250=0.362, 500=0.360, 1000=0.374, 2000=0.359, 4000=0.352, 8000=0.340, 16000=0.255 | 125=0.203, 250=0.043, 500=0.003, 1000=0.236, 2000=-0.003, 4000=-0.121, 8000=-0.318, 16000=-1.818 | Reference bandwidth ends at the 8000 Hz octave. Higher output bands use extrapolated decay. |
| 15 | 125=0.125, 250=0.124, 500=0.125, 1000=0.133, 2000=0.121, 4000=0.122, 8000=0.128 | 125=0.053, 250=0.017, 500=0.070, 1000=0.424, 2000=-0.138, 4000=-0.071, 8000=0.212 | — |
| 16 | 125=0.256, 250=0.225, 500=0.220, 1000=0.251, 2000=0.244, 4000=0.237, 8000=0.229, 16000=0.172 | 125=0.371, 250=-0.369, 500=-0.511, 1000=0.259, 2000=0.085, 4000=-0.086, 8000=-0.263, 16000=-1.763 | Reference bandwidth ends at the 8000 Hz octave. Higher output bands use extrapolated decay. |
| 17 | 125=0.908, 250=0.889, 500=0.879, 1000=0.934, 2000=1.008, 4000=0.896, 8000=0.776, 16000=0.582 | 125=-0.044, 250=-0.168, 500=-0.230, 1000=0.119, 2000=0.560, 4000=-0.122, 8000=-0.952, 16000=-2.452 | Reference bandwidth ends at the 8000 Hz octave. Higher output bands use extrapolated decay. |
| 18 | 125=1.640, 250=1.614, 500=1.516, 1000=1.652, 2000=1.693, 4000=1.619, 8000=1.664, 16000=1.513 | 125=0.014, 250=-0.078, 500=-0.438, 1000=0.058, 2000=0.199, 4000=-0.059, 8000=0.100, 16000=-0.448 | — |
| 19 | 125=0.398, 250=0.368, 500=0.364, 1000=0.384, 2000=0.381, 4000=0.390, 8000=0.292, 16000=0.219 | 125=0.224, 250=-0.227, 500=-0.289, 1000=0.017, 2000=-0.017, 4000=0.110, 8000=-1.390, 16000=-2.890 | Reference bandwidth ends at the 4000 Hz octave. Higher output bands use extrapolated decay. |
| 20 | 125=1.987, 250=1.911, 500=1.982, 1000=2.060, 2000=1.991, 4000=1.847, 8000=1.626 | 125=0.000, 250=-0.224, 500=-0.013, 1000=0.210, 2000=0.013, 4000=-0.420, 8000=-1.156 | — |

## Speaker key

- **src_01** · female, British English, clear studio articulation (VCTK p233) · primary_dry · CC-BY-4.0
- **src_02** · Undisclosed gender/native language (per EARS speaker_statistics.json), anechoic read speech (p103) · primary_dry · CC-BY-NC-4.0
- **src_03** · female, English, calm measured narration (LibriTTS-R speaker 2961) · secondary_restored · CC-BY-4.0
- **src_04** · female, American English, warm expressive storytelling (LibriTTS-R speaker 8555) · secondary_restored · CC-BY-4.0
- **src_05** · male, British English, clear studio articulation (VCTK p259) · primary_dry · CC-BY-4.0
- **src_06** · male, American English, natural conversational freeform speech (EARS p102) · primary_dry · CC-BY-NC-4.0
- **src_07** · male, American English, rich baritone dramatic narration (LibriTTS-R speaker 260) · secondary_restored · CC-BY-4.0
- **src_08** · male, American English, authoritative documentary narration (LibriTTS-R speaker 2300) · secondary_restored · CC-BY-4.0
