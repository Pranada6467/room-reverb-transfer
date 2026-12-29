# Stage 2 · Controlled benchmark

Each room uses the same dry VCTK utterance (src_01) and seed 42. T60 targets are approximate labels from the benchmark manifest. MAE and MAPE compare broadband estimates with those labels.

The original measured impulses and paired clean benchmark utterances are unavailable. RIR diagnostics describe the synthesized impulse. Speech metrics compare the processed and dry source over their common duration and do not measure room similarity.

Schroeder T60 extrapolates a −5 to −25 dB decay fit, excluding the direct spike when it skips −5 dB. DRR uses the first 2.5 ms as direct energy. C50 splits at 50 ms. Ratios are capped at ±120 dB.

LSD is mean frame-wise RMS log-magnitude difference over 100 Hz–8 kHz (32 ms Hann, 16 ms hop, 80 dB floor, dry frames within 40 dB of peak RMS). Envelope correlation and modulation depth (RMS envelope SD / mean, processed divided by dry) include pauses. RMS change excludes the extra tail. Peaks and clip counts cover the entire saved file.

STOI skipped because pystoi is unavailable. A dash marks an unavailable measurement.

## Primary Target: Subtle / Natural Dialogue Rooms

### Development · 4 rooms

T60 MAE **0.022 s** · MAPE **7.7%** · mean LSD 6.49 dB · mean STOI —

| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench_01_small_office | 0.15 | 0.125 | 0.025 | 16.4 | 0.113 | 32.53 | 9.69 |
| bench_02_bedroom | 0.29 | 0.276 | 0.014 | 4.9 | 0.266 | 17.39 | 7.37 |
| bench_05_small_bathroom | 0.51 | 0.545 | 0.035 | 7.0 | 0.557 | 9.61 | 4.31 |
| bench_12_living_room | 0.52 | 0.508 | 0.012 | 2.3 | 0.464 | 12.47 | 5.96 |

| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| bench_01 | 0 | -2.01 | 0.00 | yes | 4.09 | 0.973 | 1.01 | — |
| bench_02 | 0 | -2.78 | -0.00 | yes | 5.92 | 0.949 | 0.97 | — |
| bench_05 | 0 | -1.67 | 0.00 | yes | 8.28 | 0.949 | 0.88 | — |
| bench_12 | 0 | -1.13 | -0.73 | yes | 7.68 | 0.945 | 0.90 | — |

### Held-out · 4 rooms

T60 MAE **0.149 s** · MAPE **22.9%** · mean LSD 7.19 dB · mean STOI —

| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench_04_small_hotel_room | 0.35 | 0.339 | 0.011 | 3.2 | 0.321 | 14.76 | 5.89 |
| bench_06_tiled_shower | 1.06 | 0.864 | 0.196 | 18.5 | 0.936 | 6.14 | 1.92 |
| bench_07_kitchen | 0.50 | 0.430 | 0.070 | 14.1 | 0.387 | 12.93 | 5.49 |
| bench_08_tiled_hallway | 0.57 | 0.251 | 0.319 | 56.0 | 0.222 | 21.94 | 9.30 |

| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| bench_04 | 0 | -1.21 | 0.00 | yes | 6.68 | 0.957 | 0.94 | — |
| bench_06 | 0 | -2.82 | 0.00 | yes | 9.79 | 0.907 | 0.76 | — |
| bench_07 | 0 | -1.94 | -0.00 | yes | 7.45 | 0.966 | 0.88 | — |
| bench_08 | 0 | -1.11 | -0.42 | yes | 4.87 | 0.982 | 1.00 | — |

## Negative Control

### Development · 1 rooms

T60 MAE **0.010 s** · MAPE **17.4%** · mean LSD 0.71 dB · mean STOI —

| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench_03_car_interior_negctrl | 0.06 | 0.070 | 0.010 | 17.4 | 0.069 | 64.24 | 25.28 |

| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| bench_03 | 0 | -1.10 | -0.06 | yes | 0.71 | 0.999 | 1.00 | — |

**Pass** for the near-dry car. The diagnostic threshold is RIR DRR ≥ 10 dB (reflected energy ≤ 10% of direct energy).

## Secondary Stress Tests: Large / Cavernous Rooms

### Development · 2 rooms

T60 MAE **0.115 s** · MAPE **7.0%** · mean LSD 12.73 dB · mean STOI —

| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench_14_concert_hall | 1.29 | 1.172 | 0.118 | 9.2 | 0.991 | 5.62 | 1.40 |
| bench_18_concrete_stairwell | 2.29 | 2.401 | 0.111 | 4.9 | 2.173 | -0.08 | -3.28 |

| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| bench_14 | 0 | -3.59 | 0.00 | yes | 11.10 | 0.829 | 0.68 | — |
| bench_18 | 0 | -3.90 | -0.00 | yes | 14.37 | 0.713 | 0.54 | — |

### Held-out · 4 rooms

T60 MAE **0.321 s** · MAPE **21.8%** · mean LSD 11.82 dB · mean STOI —

| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench_15_gymnasium | 1.56 | 1.491 | 0.069 | 4.4 | 1.385 | 2.91 | -0.71 |
| bench_16_atrium | 1.07 | 0.335 | 0.735 | 68.6 | 0.305 | 16.88 | 8.20 |
| bench_19_parking_garage_stairwell | 2.89 | 2.845 | 0.045 | 1.5 | 2.382 | -0.72 | -4.16 |
| bench_20_cavernous_dome | 3.41 | 2.976 | 0.434 | 12.7 | 2.404 | -0.76 | -4.40 |

| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| bench_15 | 0 | -3.59 | 0.00 | yes | 12.75 | 0.840 | 0.66 | — |
| bench_16 | 0 | -1.13 | -0.85 | yes | 5.66 | 0.972 | 0.97 | — |
| bench_19 | 0 | -4.33 | 0.00 | yes | 14.69 | 0.625 | 0.50 | — |
| bench_20 | 0 | -4.59 | 0.00 | yes | 14.18 | 0.575 | 0.48 | — |
