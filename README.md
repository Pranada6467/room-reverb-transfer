# Reference-Based Room Reverb Transfer

**Live listening report (GitHub Pages):** https://pranada6467.github.io/room-reverb-transfer/

Reusable Python pipeline that estimates room acoustics from a reverberant reference speech recording and applies them to clean, dry speech while preserving speaker identity, sample rate, and intelligibility.

## Quick Usage

```bash
# CLI
python3 transfer_reverb.py reference.wav dry_source.wav output.wav

# Python API
python3 -c '
from transfer_reverb import transfer_reverb
result = transfer_reverb("reference.wav", "dry_source.wav", output_path="output.wav")
print(result.rt60_broadband, result.drr_db, result.mode_used, result.confidence)
'
```

## Layout

- `transfer_reverb.py` — CLI entrypoint and public API re-export
- `src/reverb_transfer/` — acoustic analysis (`analysis.py`), parametric RIR synthesis (`synthesis.py`), core pipeline (`core.py`), I/O & peak safety (`io_utils.py`)
- `tests/test_reverb_transfer.py` — unit & integration test suite (11/11 passing)
- `scripts/evaluate_and_generate.py` — benchmark evaluator & 20-case Stage 3 generator
- `build_site.py`, `index.html`, `site_audio/` — GitHub Pages A/B/C listening report
- `docs/final_report.md`, `outputs/results_summary.md`, `outputs/benchmark_eval.md` — reports and metrics
