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

### Full dialogue tracks

```python
from reverb_transfer import transfer_reverb_track

result = transfer_reverb_track("original_dialogue.wav", "dubbed_dialogue.wav", "result.wav",
                               fallback_rt60=0.25, fallback_drr_db=11.0)
print(len(result.regions), result.scene_break_count, result.fallback_count)
```

The tracks must share a timeline. Each speech region in the dub gets one room, estimated from reference speech in the same scene. Pauses longer than `scene_break_s` (3 s) separate scenes. Decays overlap-add, and the output keeps the source length and channel count. The optional fallback room applies only where confidence is below 0.5. It has built-in treble damping, applied after `fallback_drr_db` sets the level.

`eq_match_strength` (default 0, off) moves the voice's broad tone toward the reference within -4.5/+4 dB. Both functions accept it.

## Layout

- `transfer_reverb.py` — CLI entrypoint and public API re-export
- `src/reverb_transfer/` — acoustic analysis (`analysis.py`), parametric RIR synthesis (`synthesis.py`), optional tone match (`equalizer.py`), core pipeline (`core.py`), full-timeline processing (`track.py`), and CLI (`cli.py`)
- `tests/test_reverb_transfer.py` — unit & integration test suite (19/19 passing)
- `scripts/evaluate_and_generate.py` — benchmark evaluator & 20-case Stage 3 generator
- `build_site.py`, `index.html`, `site_audio/` — GitHub Pages A/B/C listening report
- `docs/final_report.md`, `outputs/results_summary.md`, `outputs/benchmark_eval.md` — reports and metrics

## Notes & Known Limitations

- **Short clips (< 1.5 s):** Blind single-clip estimation needs several seconds of speech with natural pauses; very short utterances fall back to conservative low-confidence estimates. For multi-line dialogue in the same room, pooling reference speech across the scene is recommended.
- **Preprocessed / gated references:** References with vocal-stem extraction or hard noise gates can drop pauses to digital silence, removing the decay before analysis. Such references look the same as dry speech, so both get low confidence, a warning and a conservative near-dry result. Set a fallback room for tracks, or supply an unprocessed mix.
- **DRR resolution:** At a fixed decay time the blind estimate follows only a small part of a true change in direct-to-reverberant ratio. Use `drr_offset_db` to adjust by ear.
- **Output tail length:** Convolution retains the full natural decay tail (~70–280 ms for subtle rooms), so timeline assembly should overlap-add tails rather than hard-truncating.
