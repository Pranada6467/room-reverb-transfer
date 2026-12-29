"""Evaluate controlled rooms and build the offline real-room listening set."""

from __future__ import annotations

import argparse
import base64
import json
import re
import shutil
import sys
from html import escape
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory
from time import perf_counter

try:
    import numpy as np
    from scipy.io import wavfile
except ImportError as exc:
    # Keep the CLI help available before installing project dependencies.
    dependency_error = str(exc)
else:
    dependency_error = None

try:
    from pystoi import stoi
except ImportError:
    stoi = None

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs"
SEED = 42
CONTROL_MIN_DRR_DB = 10

SPLITS = {
    "dev": (1, 2, 3, 5, 12, 14, 18),
    "held_out": (4, 6, 7, 8, 15, 16, 19, 20),
}
GROUPS = {
    "dialogue": "Primary Target: Subtle / Natural Dialogue Rooms",
    "control": "Negative Control",
    "stress": "Secondary Stress Tests: Large / Cavernous Rooms",
}
CATEGORIES = {
    "small_tight": "Small / Tight",
    "small_reflective_tiled": "Small Reflective",
    "medium_room": "Medium Room",
    "large_hall": "Large Hall",
    "very_large_cavernous": "Very Large / Cavernous",
}
DIALOGUE = {"small_tight", "small_reflective_tiled", "medium_room"}
SECTIONS = (
    "Subtle / Real-World Dialogue Cases (01–12)",
    "Large / Cavernous Stress Tests (13–20)",
)
# Stage 1 order is neither lexical ID order nor the numeric suffix alone.
# Use manifest source IDs, which differ from the proposal's S1–S8 order.
PAIRINGS = (
    ("ref_real_01", "small_office", 1),
    ("ref_real_02", "small_apartment", 5),
    ("ref_real_03", "small_home", 2),
    ("ref_real_04", "microphone_test", 6),
    ("ref_real_05", "kitchen_conversation", 3),
    ("ref_real_06", "kitchen_dialogue", 5),
    ("ref_real_07", "reflective_kitchen_room", 1),
    ("ref_real_08", "reflective_walled_room", 6),
    ("ref_09", "edinburgh_meeting_room", 2),
    ("ref_10", "idiap_conference_room", 7),
    ("ref_11", "tno_conference_room", 1),
    ("ref_real_09", "university_classroom", 5),
    ("ref_13", "lecture_hall", 2),
    ("ref_real_10", "oxford_town_hall", 6),
    ("ref_real_11", "sarada_auditorium", 4),
    ("ref_real_12", "decus_conference_hall", 5),
    ("ref_real_13", "christ_cathedral", 1),
    ("ref_real_14", "st_augustine_cathedral", 6),
    ("ref_real_15", "st_andrew_chapel", 2),
    ("ref_real_16", "brick_drain_tunnel", 8),
)
TRACKS = (
    ("Reference", "01_reference.wav"),
    ("Dry Source", "02_source_dry.wav"),
    ("Processed Output", "03_processed.wav"),
)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--eval", dest="mode", action="store_const", const="eval",
                      help="score 15 benchmarks by group and split")
    mode.add_argument("--generate", dest="mode", action="store_const", const="generate",
                      help="create 20 listening cases and an offline player")
    mode.add_argument("--all", dest="mode", action="store_const", const="all",
                      help="run both stages (default)")
    parser.set_defaults(mode="all")
    args = parser.parse_args()
    if dependency_error:
        parser.error(f"{dependency_error}. Install the project dependencies before running.")
    return args


def manifest(kind):
    rows = json.loads((ROOT / "samples" / f"{kind}_manifest.json").read_text(encoding="utf-8"))
    by_id = {r["id"]: r for r in rows}
    if len(rows) != len(by_id):
        raise ValueError(f"Duplicate IDs in {kind} manifest")
    return by_id


def plain(value):
    """Convert the API's NumPy scalars and frequency keys for JSON and display."""
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [plain(v) for v in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def write_json(path, data):
    path.write_text(json.dumps(plain(data), indent=2, allow_nan=False) + "\n", encoding="utf-8")


def db(amplitude):
    return 20 * np.log10(max(amplitude, 1e-12))


def rms(x):
    return np.sqrt(np.mean(x ** 2))


def read_audio(path):
    rate, data = wavfile.read(path)
    if data.ndim != 1 or not data.size or not np.isfinite(data).all():
        raise ValueError(f"Expected nonempty finite mono audio in {path}")
    x = data.astype(float)
    if data.dtype.kind == "i":
        x /= -np.iinfo(data.dtype).min
        at_rail = (data == np.iinfo(data.dtype).min) | (data == np.iinfo(data.dtype).max)
    elif data.dtype.kind == "f":
        at_rail = np.abs(x) >= 1
    else:
        raise ValueError(f"Unsupported WAV encoding: {data.dtype}")
    return x, {
        "sample_rate": rate, "duration_s": len(x) / rate,
        "peak_dbfs": db(np.max(np.abs(x))), "rms_dbfs": db(rms(x)),
        "clipped_samples": int(at_rail.sum()),
    }


def rir_metrics(rir, rate):
    """Schroeder integration, with a tail-relative fit for strong direct arrivals."""
    energy = rir ** 2
    edc = np.cumsum(energy[::-1])[::-1]
    if not edc.size or edc[0] <= 0 or not np.isfinite(edc[0]):
        raise ValueError("Empty or nonfinite RIR energy")

    def ratio(cut):
        # Bound an all-direct response at +120 dB instead of serializing infinity.
        return 10 * np.log10(max(energy[:cut].sum(), edc[0] * 1e-12)
                             / max(energy[cut:].sum(), edc[0] * 1e-12))

    # The synthetic direct path starts at sample zero. Exclude that spike if
    # its instantaneous drop would skip the start of the -5 to -25 dB fit.
    start = int(len(edc) > 1 and edc[1] < edc[0] * 10 ** -0.5)
    t60 = None
    if edc[start] > 0:
        level = 10 * np.log10(np.maximum(edc[start:] / edc[start], 1e-15))
        idx = np.flatnonzero((level <= -5) & (level >= -25))
        if idx.size >= 3 and np.ptp(level[idx]) >= 15:
            slope = np.polyfit(idx / rate, level[idx], 1)[0]
            if slope < 0:
                t60 = -60 / slope
    return {
        "schroeder_t60_s": t60, "fit_excludes_direct": bool(start),
        "c50_db": ratio(round(0.050 * rate)), "drr_db": ratio(round(0.0025 * rate)),
    }


def speech_metrics(dry, wet, rate):
    """Compare only aligned active speech spectra, retaining pauses for envelopes."""
    n = round(0.032 * rate)
    if len(dry) < n:
        return {}
    frames = np.lib.stride_tricks.sliding_window_view(np.stack([dry, wet]), n, axis=1)[:, ::n // 2]
    env = np.sqrt(np.mean(frames ** 2, axis=-1))
    active = env[0] > env[0].max() * 0.01
    if not active.any():
        return {}
    freq = np.fft.rfftfreq(n, 1 / rate)
    bins = (freq >= 100) & (freq <= 8000)
    spec = np.abs(np.fft.rfft(frames[:, active] * np.hanning(n), axis=-1))[:, :, bins]
    log_spec = 20 * np.log10(np.maximum(spec, max(spec.max() * 1e-4, 1e-12)))
    depth = env.std(axis=1) / np.maximum(env.mean(axis=1), 1e-12)
    return {
        "lsd_db": np.sqrt(np.mean((log_spec[1] - log_spec[0]) ** 2, axis=1)).mean(),
        "envelope_correlation": np.corrcoef(env)[0, 1] if np.all(depth > 0) else None,
        "modulation_depth_ratio": depth[1] / depth[0] if depth[0] > 0 else None,
        "stoi": stoi(dry, wet, rate, extended=False) if stoi and rms(wet) > 0 else None,
    }


def run_case(transfer, ref, src, destination, *, benchmark=False):
    ref_path, src_path = ROOT / ref["path"], ROOT / src["path"]
    started = perf_counter()
    result = transfer(ref_path, src_path, output_path=destination, seed=SEED)
    elapsed = perf_counter() - started
    _, ref_stats = read_audio(ref_path)
    dry, dry_stats = read_audio(src_path)
    wet, wet_stats = read_audio(destination)
    rate = dry_stats["sample_rate"]
    matches = rate == result.sample_rate == wet_stats["sample_rate"]
    common = min(len(dry), len(wet))
    stats = {
        "reference": ref_stats, "source": dry_stats, "output": wet_stats,
        "sample_rate_matches": matches, "zero_clipping": wet_stats["clipped_samples"] == 0,
        "rms_delta_db": db(rms(wet[:common])) - db(rms(dry[:common])) if matches else None,
        "truncated": len(wet) < len(dry) if matches else None,
    }
    rir = np.asarray(result.rir, dtype=float).reshape(-1)
    fields = ("rt60_bands", "rt60_broadband", "drr_db", "early_to_late_db",
              "mixing_time_ms", "wet_eq_db", "mode_used", "confidence", "warnings")
    row = {
        "reference_id": ref["id"], "room_category": ref["room_category"],
        "source_id": src["id"], "dryness_tier": src["dryness_tier"],
        "seed": SEED, "processing_time_s": elapsed, "sample_rate": result.sample_rate,
        "audio_stats": stats, "rir": rir_metrics(rir, result.sample_rate),
        **{field: getattr(result, field) for field in fields},
    }
    if benchmark:
        row["speech"] = speech_metrics(dry[:common], wet[:common], rate) if matches else {}
    else:
        normalized = rir / np.max(np.abs(rir))
        wavfile.write(destination.with_name("estimated_rir.wav"), result.sample_rate,
                      np.rint(normalized * 32767).astype(np.int16))
    return plain(row)


def fmt(value, precision=2):
    if value is None:
        return "—"
    if isinstance(value, (int, float)):
        return f"{value:.{precision}f}"
    return str(value).replace("|", "&#124;").replace("\n", " ")


def summarize(rows):
    def average(key, field):
        values = [r[key].get(field) for r in rows if r[key].get(field) is not None]
        return mean(values) if values else None

    return {
        "n": len(rows),
        "t60_mae_s": mean(r["t60_abs_error_s"] for r in rows),
        "t60_mape_pct": mean(r["t60_abs_relative_error_pct"] for r in rows),
        "mean_rir_drr_db": average("rir", "drr_db"),
        "mean_rir_c50_db": average("rir", "c50_db"),
        "mean_lsd_db": average("speech", "lsd_db"),
        "mean_envelope_correlation": average("speech", "envelope_correlation"),
        "mean_modulation_depth_ratio": average("speech", "modulation_depth_ratio"),
        "mean_stoi": average("speech", "stoi"),
        "clipped_cases": sum(not r["audio_stats"]["zero_clipping"] for r in rows),
        "rate_mismatches": sum(not r["audio_stats"]["sample_rate_matches"] for r in rows),
    }


def evaluate(transfer, sources):
    rooms = manifest("benchmark")
    expected = {f"bench_{n:02}" for ids in SPLITS.values() for n in ids}
    if set(rooms) != expected:
        raise ValueError("Benchmark manifest does not match the fixed dev/held-out split")
    rows = []
    with TemporaryDirectory() as tmp:
        for split, ids in SPLITS.items():
            for n in ids:
                key = f"bench_{n:02}"
                ref = rooms[key]
                print(f"{split}: {key}", flush=True)
                category = ref["room_category"]
                if category not in CATEGORIES:
                    raise ValueError(f"Unexpected benchmark category {category}")
                group = "dialogue" if category in DIALOGUE else "stress"
                match = re.search(r"RT60\s*~\s*([\d.]+)s", ref["room_description"])
                if not match:
                    raise ValueError(f"Missing approximate manifest RT60 for {key}")
                target = float(match[1])
                row = run_case(transfer, ref, sources["src_01"], Path(tmp) / f"{key}.wav", benchmark=True)
                error = abs(row["rt60_broadband"] - target)
                if key == "bench_03":
                    group = "control"
                    row["minimal_reverb"] = row["rir"]["drr_db"] >= CONTROL_MIN_DRR_DB
                rows.append(dict(row, group=group, split=split, reference_t60_s=target,
                                 t60_abs_error_s=error, t60_abs_relative_error_pct=100 * error / target))

    notes = [
        "Each room uses the same dry VCTK utterance (src_01) and seed 42. "
        "T60 targets are approximate labels from the benchmark manifest. "
        "MAE and MAPE compare broadband estimates with those labels.",
        "The original measured impulses and paired clean benchmark utterances are unavailable. "
        "RIR diagnostics describe the synthesized impulse. Speech metrics compare the processed "
        "and dry source over their common duration and do not measure room similarity.",
        "Schroeder T60 extrapolates a −5 to −25 dB decay fit, excluding the direct spike "
        "when it skips −5 dB. DRR uses the first 2.5 ms as direct energy. "
        "C50 splits at 50 ms. Ratios are capped at ±120 dB.",
        "LSD is mean frame-wise RMS log-magnitude difference over 100 Hz–8 kHz "
        "(32 ms Hann, 16 ms hop, 80 dB floor, dry frames within 40 dB of peak RMS). "
        "Envelope correlation and modulation depth (RMS envelope SD / mean, processed divided "
        "by dry) include pauses. RMS change excludes the extra tail. Peaks and clip counts "
        "cover the entire saved file.",
        ("STOI uses pystoi." if stoi else "STOI skipped because pystoi is unavailable.")
        + " A dash marks an unavailable measurement.",
    ]
    lines = ["# Stage 2 · Controlled benchmark", "", "\n\n".join(notes), ""]
    summaries = {}
    for group, title in GROUPS.items():
        lines.extend([f"## {title}", ""])
        summaries[group] = {}
        for split in SPLITS:
            subset = [r for r in rows if r["group"] == group and r["split"] == split]
            if not subset:
                continue
            summary = summarize(subset)
            summaries[group][split] = summary
            label = "Development" if split == "dev" else "Held-out"
            lines.extend([
                f"### {label} · {len(subset)} rooms", "",
                f"T60 MAE **{summary['t60_mae_s']:.3f} s** · MAPE **{summary['t60_mape_pct']:.1f}%** "
                f"· mean LSD {fmt(summary['mean_lsd_db'])} dB · mean STOI {fmt(summary['mean_stoi'], 3)}",
                "",
                "| Room | Target s | Estimate s | Abs. error s | Error % | RIR T60 s | C50 dB | RIR DRR dB |",
                "|---|---:|---:|---:|---:|---:|---:|---:|",
            ])
            for r in subset:
                name = Path(rooms[r["reference_id"]]["filename"]).stem
                rir = r["rir"]
                lines.append(f"| {name} | {r['reference_t60_s']:.2f} | {r['rt60_broadband']:.3f} "
                             f"| {r['t60_abs_error_s']:.3f} | {r['t60_abs_relative_error_pct']:.1f} "
                             f"| {fmt(rir['schroeder_t60_s'], 3)} | {rir['c50_db']:.2f} | {rir['drr_db']:.2f} |")
            lines.extend(["", "| ID | Clips | Peak dBFS | Δ RMS dB | Rate OK | LSD dB | Env. r | Mod. ratio | STOI |",
                          "|---|---:|---:|---:|---|---:|---:|---:|---:|"])
            for r in subset:
                a, s = r["audio_stats"], r["speech"]
                lines.append(f"| {r['reference_id']} | {a['output']['clipped_samples']} "
                             f"| {a['output']['peak_dbfs']:.2f} | {fmt(a['rms_delta_db'])} "
                             f"| {'yes' if a['sample_rate_matches'] else 'NO'} | {fmt(s.get('lsd_db'))} "
                             f"| {fmt(s.get('envelope_correlation'), 3)} | {fmt(s.get('modulation_depth_ratio'))} "
                             f"| {fmt(s.get('stoi'), 3)} |")
            lines.append("")
            if group == "control":
                verdict = "Pass" if subset[0]["minimal_reverb"] else "Review"
                lines.extend([f"**{verdict}** for the near-dry car. The diagnostic threshold is "
                              f"RIR DRR ≥ {CONTROL_MIN_DRR_DB} dB (reflected energy ≤ 10% of direct energy).", ""])
    write_json(OUTPUT / "benchmark_eval.json", {
        "method": notes, "control_min_drr_db": CONTROL_MIN_DRR_DB,
        "groups": GROUPS, "summary": summaries, "cases": rows,
    })
    (OUTPUT / "benchmark_eval.md").write_text("\n".join(lines), encoding="utf-8")


def bands(values):
    if isinstance(values, dict):
        return ", ".join(f"{k}={fmt(v, 3)}" for k, v in values.items()) or "—"
    return fmt(values)


def write_summary(rows, sources):
    lines = [
        "# Stage 3 · Real-room comparisons", "",
        "Open [the offline player](listen_comparisons.html) and start with cases 01–12. "
        "Listen for room presence in short pauses, changes to consonants and excessive wetness. "
        "These are model estimates and automated observations. The real recordings have no measured T60 labels.",
        "",
        "Cases follow the Stage 1 proposal. Each primary VCTK or EARS speaker appears four times. "
        "Cases 05, 10, 15 and 20 each use a different restored LibriTTS-R voice. "
        "Pairings use manifest IDs and seed 42. EARS is licensed CC-BY-NC-4.0. "
        "The player includes source and reference credits.", "",
    ]
    for title, group in zip(SECTIONS, (rows[:12], rows[12:])):
        wettest = min(group, key=lambda r: r["drr_db"])
        clips = sum(r["audio_stats"]["output"]["clipped_samples"] for r in group)
        mismatches = sum(not r["audio_stats"]["sample_rate_matches"] for r in group)
        lines.extend([
            f"## {title}", "",
            f"Median estimated T60 is {median(r['rt60_broadband'] for r in group):.2f} s. "
            f"Case {wettest['case']:02} has the lowest estimated DRR ({wettest['drr_db']:.1f} dB). "
            f"Saved outputs contain {clips} clipped samples and {mismatches} sample rate mismatches.",
            "",
            "| Case | Source | T60 s | DRR dB | Early/late dB | Mix ms | Mode | Confidence | Peak dBFS | Δ RMS dB | Time s |",
            "|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|",
        ])
        for r in group:
            a = r["audio_stats"]
            lines.append(f"| [{r['case']:02} {r['title']}](cases/{r['folder']}/diagnostics.json) "
                         f"| {r['source_id']} | {r['rt60_broadband']:.3f} | {r['drr_db']:.2f} "
                         f"| {fmt(r['early_to_late_db'])} | {fmt(r['mixing_time_ms'])} "
                         f"| {fmt(r['mode_used'])} | {fmt(r['confidence'])} "
                         f"| {a['output']['peak_dbfs']:.2f} | {fmt(a['rms_delta_db'])} "
                         f"| {r['processing_time_s']:.2f} |")
        lines.extend(["", "| Case | T60 by band (Hz=s) | Wet EQ (Hz=dB) | Warnings |", "|---|---|---|---|"])
        for r in group:
            warnings = " · ".join(map(fmt, r["warnings"])) or "—"
            lines.append(f"| {r['case']:02} | {bands(r['rt60_bands'])} | {bands(r['wet_eq_db'])} | {warnings} |")
        lines.append("")
    lines.extend(["## Speaker key", ""])
    for key, src in sources.items():
        lines.append(f"- **{key}** · {src['speaker_profile']} · {src['dryness_tier']} · {src['license']}")
    (OUTPUT / "results_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


PLAYER = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Room comparisons · Reverb transfer</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f4f5f0;color:#163632;font:16px/1.5 system-ui,sans-serif}
main,header,nav{max-width:1180px;margin:auto;padding:0 4%}
header{padding-top:40px}
h1,h2,h3,p{margin:0 0 12px}
h1{font-size:clamp(30px,5vw,52px);letter-spacing:-.05em}
h2{font-size:20px;margin:26px 0 16px}
h3{font-size:22px;letter-spacing:-.025em}
nav{position:sticky;top:0;z-index:1;background:#f4f5f0;padding-block:12px;display:flex;gap:8px}
button{cursor:pointer;border:1px solid #a5bcb7;border-radius:24px;padding:9px 16px;
font:inherit;font-weight:600;background:white;color:inherit}
button[aria-pressed=true]{background:#10594e;color:white;border-color:#10594e}
article{background:white;border:1px solid #dce3dd;border-radius:16px;padding:24px;margin-bottom:16px}
span{display:inline-block;color:#31544d;background:#edf3f0;font-size:14px;
font-variant-numeric:tabular-nums;border-radius:6px;padding:4px 9px;margin:0 5px 6px 0}
b{color:#287869;margin-right:12px}
.tracks{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;margin:16px 0}
audio{display:block;width:100%;margin-top:8px}
details{color:#51685f;font-size:14px;overflow-wrap:anywhere}
summary{cursor:pointer}
@media(max-width:880px){.tracks{grid-template-columns:1fr}article{padding:16px}button{font-size:14px}}
</style></head><body>
<header><strong>REVERB TRANSFER &nbsp; / &nbsp; STAGE 3</strong>
<h1>Room comparisons</h1>
<p>Listen to the room first. Compare the same voice dry and processed, especially in the pauses.
Starting a clip pauses the previous one.</p></header>
<nav aria-label="Filter cases">
<button aria-pressed="true" onclick="filterCases(false)">Subtle Dialogue (01–12)</button>
<button aria-pressed="false" onclick="filterCases(true)">All 20</button>
</nav><main>
"""

PLAYER_END = """</main><script>
let playing;
document.addEventListener('play', e => {
  if (playing && playing !== e.target) playing.pause();
  playing = e.target;
}, true);
function filterCases(all) {
  const stress = document.getElementById('stress');
  if (!all && playing && stress.contains(playing)) playing.pause();
  stress.hidden = !all;
  document.querySelectorAll('nav button').forEach((button, i) =>
    button.setAttribute('aria-pressed', String(i === Number(all))));
}
</script></body></html>
"""


def write_player(rows, refs, sources):
    # Stream one WAV at a time so the complete base64 page never sits in memory.
    with (OUTPUT / "listen_comparisons.html").open("w", encoding="utf-8") as page:
        page.write(PLAYER)
        for r in rows:
            n = r["case"]
            if n == 1:
                page.write(f"<section><h2>{SECTIONS[0]}</h2>")
            if n == 13:
                page.write(f'</section><section id="stress" hidden><h2>{SECTIONS[1]}</h2>')
            page.write(f"<article><h3><b>{n:02}</b>{escape(r['title'])}</h3>"
                       f"<span>{CATEGORIES[r['room_category']]}</span>"
                       f"<span>T60 {r['rt60_broadband']:.2f} s</span>"
                       f"<span>DRR {r['drr_db']:.1f} dB</span>"
                       f"<span>Confidence {escape(fmt(r['confidence']))}</span>"
                       '<div class="tracks">')
            for label, filename in TRACKS:
                path = OUTPUT / "cases" / r["folder"] / filename
                page.write(f'<div><strong>{label}</strong><audio controls preload="none" '
                           f'aria-label="Case {n:02} {label}" src="data:audio/wav;base64,')
                page.write(base64.b64encode(path.read_bytes()).decode("ascii"))
                page.write('"></audio></div>\n')
            ref, src = refs[r["reference_id"]], sources[r["source_id"]]
            page.write(f"</div><details><summary>{escape(src['speaker_profile'])} · Credits</summary>"
                       f"<p>{escape(ref['room_description'])}</p>")
            for clip in (ref, src):
                page.write(f"<p>{escape(clip['id'])} · {escape(clip['license'])} · "
                           f"{escape(clip['source_dataset_or_url'])}</p>")
            page.write("</details></article>\n")
        page.write("</section>" + PLAYER_END)


def generate(transfer, sources):
    refs = manifest("reference")
    if set(refs) != {key for key, _, _ in PAIRINGS} or len(refs) != 20:
        raise ValueError("Expected all 20 Stage 1 reference IDs")
    rows = []
    for n, (key, slug, speaker) in enumerate(PAIRINGS, 1):
        ref, src = refs[key], sources[f"src_{speaker:02}"]
        if ref["origin"] != "real_recording" or (ref["room_category"] in DIALOGUE) != (n <= 12):
            raise ValueError(f"Unexpected reference for case {n}: {key}")
        folder = OUTPUT / "cases" / f"case_{n:02}_{slug}"
        print(folder.name, flush=True)
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / ref["path"], folder / TRACKS[0][1])
        shutil.copyfile(ROOT / src["path"], folder / TRACKS[1][1])
        row = run_case(transfer, ref, src, folder / TRACKS[2][1])
        row.update(case=n, title=slug.replace("_", " ").title().replace("Idiap", "IDIAP")
                   .replace("Tno", "TNO").replace("Decus", "DECUS"), folder=folder.name)
        write_json(folder / "diagnostics.json", row)
        rows.append(row)
    write_summary(rows, sources)
    write_player(rows, refs, sources)


def main():
    options = parse_args()
    sys.path.insert(0, str(ROOT / "src"))
    from reverb_transfer import transfer_reverb

    OUTPUT.mkdir(parents=True, exist_ok=True)
    sources = manifest("source")
    if options.mode in ("all", "eval"):
        evaluate(transfer_reverb, sources)
    if options.mode in ("all", "generate"):
        generate(transfer_reverb, sources)
    print(f"Reports written to {OUTPUT}")


if __name__ == "__main__":
    main()
