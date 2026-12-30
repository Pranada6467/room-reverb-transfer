# Stage 2 · Controlled benchmark

Each room uses the same dry VCTK utterance (src_01) and seed 42. T60 targets are approximate labels from the benchmark manifest. MAE and MAPE compare broadband estimates with those labels.

The original measured impulses and paired clean benchmark utterances are unavailable. RIR diagnostics describe the synthesized impulse. Speech metrics compare the processed and dry source over their common duration and do not measure room similarity.

Schroeder T60 extrapolates a −5 to −25 dB decay fit, excluding the direct spike when it skips −5 dB. DRR uses the first 2.5 ms as direct energy. C50 splits at 50 ms. Ratios are capped at ±120 dB.

LSD is mean frame-wise RMS log-magnitude difference over 100 Hz–8 kHz (32 ms Hann, 16 ms hop, 80 dB floor, dry frames within 40 dB of peak RMS). Envelope correlation and modulation depth (RMS envelope SD / mean, processed divided by dry) include pauses. RMS change excludes the extra tail. Peaks and clip counts cover the entire saved file.

STOI skipped because pystoi is unavailable. A dash marks an unavailable measurement.

## Primary Target: Subtle / Natural Dialogue Rooms

### Development · 4 rooms

T60 MAE **0.021 s** · MAPE **7.5%** · mean LSD 6.41 dB · mean STOI —

| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench_01_small_office | 0.15 | 0.125 | 0.025 | 16.4 | 0.111 | 34.29 | 9.91 |
| bench_02_bedroom | 0.29 | 0.276 | 0.014 | 4.9 | 0.269 | 18.69 | 7.44 |
| bench_05_small_bathroom | 0.51 | 0.542 | 0.032 | 6.2 | 0.548 | 10.78 | 4.08 |
| bench_12_living_room | 0.52 | 0.508 | 0.012 | 2.3 | 0.465 | 13.53 | 6.02 |

| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| bench_01 | 0 | -1.10 | -0.01 | yes | 3.91 | 0.986 | 0.98 | — |
| bench_02 | 0 | -1.10 | -0.01 | yes | 5.74 | 0.977 | 0.94 | — |
| bench_05 | 0 | -1.12 | -0.01 | yes | 8.27 | 0.947 | 0.86 | — |
| bench_12 | 0 | -1.12 | -0.01 | yes | 7.73 | 0.953 | 0.88 | — |

### Held-out · 4 rooms

T60 MAE **0.143 s** · MAPE **22.4%** · mean LSD 7.33 dB · mean STOI —

| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench_04_small_hotel_room | 0.35 | 0.339 | 0.011 | 3.2 | 0.322 | 15.66 | 5.70 |
| bench_06_tiled_shower | 1.06 | 0.888 | 0.172 | 16.2 | 0.949 | 5.49 | 0.19 |
| bench_07_kitchen | 0.50 | 0.430 | 0.070 | 14.1 | 0.389 | 13.94 | 5.33 |
| bench_08_tiled_hallway | 0.57 | 0.251 | 0.319 | 56.0 | 0.219 | 23.11 | 9.80 |

| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| bench_04 | 0 | -1.10 | -0.01 | yes | 6.71 | 0.963 | 0.92 | — |
| bench_06 | 0 | -1.26 | -0.00 | yes | 10.35 | 0.856 | 0.72 | — |
| bench_07 | 0 | -1.10 | -0.01 | yes | 7.35 | 0.952 | 0.89 | — |
| bench_08 | 0 | -1.10 | -0.01 | yes | 4.92 | 0.983 | 0.96 | — |

## Negative Control

### Development · 1 rooms

T60 MAE **0.010 s** · MAPE **17.4%** · mean LSD 0.75 dB · mean STOI —

| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench_03_car_interior_negctrl | 0.06 | 0.070 | 0.010 | 17.4 | 0.066 | 64.22 | 25.78 |

| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| bench_03 | 0 | -1.13 | -0.00 | yes | 0.75 | 1.000 | 1.00 | — |

**Pass** for the near-dry car. The diagnostic threshold is RIR DRR ≥ 10 dB (reflected energy ≤ 10% of direct energy).

## Secondary Stress Tests: Large / Cavernous Rooms

### Development · 2 rooms

T60 MAE **0.070 s** · MAPE **5.0%** · mean LSD 12.59 dB · mean STOI —

| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench_14_concert_hall | 1.29 | 1.175 | 0.115 | 8.9 | 0.994 | 5.99 | 1.12 |
| bench_18_concrete_stairwell | 2.29 | 2.316 | 0.026 | 1.1 | 2.118 | 0.18 | -3.85 |

| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| bench_14 | 0 | -1.68 | 0.00 | yes | 11.01 | 0.820 | 0.67 | — |
| bench_18 | 0 | -3.15 | -0.00 | yes | 14.17 | 0.685 | 0.53 | — |

### Held-out · 4 rooms

T60 MAE **0.319 s** · MAPE **21.8%** · mean LSD 11.74 dB · mean STOI —

| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench_15_gymnasium | 1.56 | 1.491 | 0.069 | 4.4 | 1.381 | 3.14 | -1.19 |
| bench_16_atrium | 1.07 | 0.335 | 0.735 | 68.6 | 0.307 | 18.56 | 8.58 |
| bench_19_parking_garage_stairwell | 2.89 | 2.851 | 0.039 | 1.3 | 2.376 | -0.55 | -4.93 |
| bench_20_cavernous_dome | 3.41 | 2.976 | 0.434 | 12.7 | 2.398 | -0.68 | -5.40 |

| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| bench_15 | 0 | -1.62 | 0.00 | yes | 12.69 | 0.817 | 0.64 | — |
| bench_16 | 0 | -1.10 | -0.01 | yes | 5.63 | 0.974 | 0.93 | — |
| bench_19 | 0 | -4.17 | 0.00 | yes | 14.55 | 0.598 | 0.49 | — |
| bench_20 | 0 | -4.86 | -0.00 | yes | 14.07 | 0.549 | 0.48 | — |
