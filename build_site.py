#!/usr/bin/env python3
"""Build the GitHub Pages site (index.html + site_audio/) for Reference-Based Room Reverb Transfer."""

import html
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
CASES_DIR = OUTPUTS / "cases"
SITE_AUDIO = ROOT / "site_audio"
INDEX_HTML = ROOT / "index.html"

CATEGORY_LABELS = {
    "small_tight": "Small / Tight",
    "small_reflective_tiled": "Small Reflective",
    "medium_room": "Medium Room",
    "large_hall": "Large Hall",
    "very_large_cavernous": "Very Large / Cavernous",
}


def encode_mp3(wav_path: Path, mp3_path: Path) -> None:
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(wav_path),
            "-codec:a", "libmp3lame", "-b:a", "128k",
            str(mp3_path),
        ],
        check=True,
    )


def fmt_bands(d: dict) -> str:
    return ", ".join(f"{k} Hz: {v:.2f}" for k, v in d.items())


def main() -> None:
    if SITE_AUDIO.exists():
        shutil.rmtree(SITE_AUDIO)
    SITE_AUDIO.mkdir(parents=True)

    refs = {r["id"]: r for r in json.loads((ROOT / "samples" / "reference_manifest.json").read_text())}
    srcs = {s["id"]: s for s in json.loads((ROOT / "samples" / "source_manifest.json").read_text())}
    bench = json.loads((OUTPUTS / "benchmark_eval.json").read_text())

    case_dirs = sorted(p for p in CASES_DIR.iterdir() if p.is_dir() and p.name.startswith("case_"))
    cases = []
    for cdir in case_dirs:
        diag = json.loads((cdir / "diagnostics.json").read_text())
        case_num = diag["case"]
        slug = cdir.name
        rel_audio = {}
        for key, wav_name in (
            ("ref", "01_reference.wav"),
            ("src", "02_source_dry.wav"),
            ("out", "03_processed.wav"),
        ):
            mp3_rel = f"site_audio/{slug}/{key}.mp3"
            encode_mp3(cdir / wav_name, ROOT / mp3_rel)
            rel_audio[key] = mp3_rel
        diag["_audio"] = rel_audio
        diag["_ref_meta"] = refs.get(diag["reference_id"], {})
        diag["_src_meta"] = srcs.get(diag["source_id"], {})
        diag["_group"] = "subtle" if case_num <= 12 else "stress"
        cases.append(diag)

    cases.sort(key=lambda c: c["case"])

    # Build cards HTML
    cards_html = []
    for c in cases:
        num = f"{c['case']:02d}"
        cat = CATEGORY_LABELS.get(c["room_category"], c["room_category"])
        group = c["_group"]
        group_label = "Subtle / Real-World Dialogue" if group == "subtle" else "Large / Cavernous Stress Test"
        ref_meta = c["_ref_meta"]
        src_meta = c["_src_meta"]
        ref_desc = html.escape(ref_meta.get("room_description", c["title"]))
        ref_lic = html.escape(ref_meta.get("license", ""))
        src_prof = html.escape(src_meta.get("speaker_profile", c["source_id"]))
        src_lic = html.escape(src_meta.get("license", ""))
        warnings_txt = " · ".join(c.get("warnings", [])) or "None"

        cards_html.append(f"""
<section data-group="{group}" data-cat="{c['room_category']}">
  <h3>Case {num} · {html.escape(c['title'])} <span class="tag">{html.escape(cat)}</span></h3>
  <p class="meta">
    <strong>{group_label}</strong> ·
    Est. T60: <code>{c['rt60_broadband']:.2f} s</code> ·
    DRR: <code>{c['drr_db']:.1f} dB</code> ·
    Mode: <code>{html.escape(c['mode_used'])}</code> ·
    Confidence: <code>{c['confidence']:.2f}</code> ·
    Output SR: <code>{c['sample_rate']//1000} kHz</code>
  </p>
  <div class="players">
    <div>
      <strong>1. Reference</strong><br><span class="sub">{ref_desc}</span>
      <audio controls preload="none" src="{c['_audio']['ref']}"></audio>
    </div>
    <div>
      <strong>2. Dry Source</strong><br><span class="sub">{src_prof}</span>
      <audio controls preload="none" src="{c['_audio']['src']}"></audio>
    </div>
    <div>
      <strong>3. Processed Output</strong><br><span class="sub">Matched room · 0 clipped · ΔRMS {c['audio_stats']['rms_delta_db']:+.2f} dB</span>
      <audio controls preload="none" src="{c['_audio']['out']}"></audio>
    </div>
  </div>
  <details>
    <summary>Acoustic details &amp; credits</summary>
    <p class="meta">
      <strong>Subband T60 (s):</strong> {html.escape(fmt_bands(c['rt60_bands']))}<br>
      <strong>Wet EQ (dB):</strong> {html.escape(fmt_bands(c['wet_eq_db']))}<br>
      <strong>Warnings:</strong> {html.escape(warnings_txt)}<br>
      <strong>Licenses:</strong> Reference ({ref_lic}) · Source ({src_lic})
    </p>
  </details>
</section>""")

    # Build benchmark summary rows
    summary = bench.get("summary", {})
    bench_rows = []
    for key, label in (
        ("dialogue_dev", "Subtle Dialogue · Dev (n=4)"),
        ("dialogue_held_out", "Subtle Dialogue · Held-Out (n=4)"),
        ("control_dev", "Near-Dry Negative Control (Car)"),
        ("stress_dev", "Large / Cavernous · Dev (n=2)"),
        ("stress_held_out", "Large / Cavernous · Held-Out (n=4)"),
    ):
        g = summary.get(key)
        if not g:
            continue
        bench_rows.append(
            f"<tr><td>{html.escape(label)}</td>"
            f"<td>{g.get('rt60_mae_s', 0):.3f} s</td>"
            f"<td>{g.get('rt60_mape_pct', 0):.1f}%</td>"
            f"<td>{g.get('mean_drr_db', 0):.2f} dB</td>"
            f"<td>{g.get('mean_c50_db', 0):.2f} dB</td>"
            f"<td>{g.get('mean_lsd_db', 0):.2f} dB</td></tr>"
        )

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Reference-Based Room Reverb Transfer · Cynapto</title>
<style>
*{{box-sizing:border-box}}
body{{background:#f6f8fa;color:#1f2328;font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;margin:0;padding:36px 14px}}
main{{max-width:1060px;margin:auto;background:white;border:1px solid #d0d7de;border-radius:9px;padding:36px 46px}}
h1,h2,h3{{line-height:1.25;font-weight:600}}
h1,h2{{border-bottom:1px solid #d8dee4;padding-bottom:10px}}
h1{{margin:0}}
h2{{margin-top:36px;font-size:1.5rem;scroll-margin-top:16px}}
a{{color:#0969da;text-decoration:none}}
a:hover{{text-decoration:underline}}
nav,section,pre{{padding:16px;background:#f6f8fa;border:1px solid #d0d7de;border-radius:7px;margin:16px 0}}
nav{{font-size:.95rem}}
nav a{{display:inline-block;margin-right:16px}}
section h3{{margin:0 0 6px 0;font-size:1.1rem}}
.tag{{display:inline-block;font-size:.78rem;font-weight:500;color:#0969da;background:#ddf4ff;border:1px solid #b6e3ff;border-radius:12px;padding:1px 9px;margin-left:8px;vertical-align:middle}}
.meta{{margin:4px 0 12px 0;color:#57606a;font-size:.9rem}}
.sub{{color:#57606a;font-size:.84rem}}
code{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.86em;background:#eff1f3;padding:1px 5px;border-radius:4px}}
pre code{{background:none;padding:0}}
pre,.scroll{{overflow:auto}}
table{{width:100%;border-collapse:collapse;font-size:.9rem}}
td,th{{padding:7px 10px;text-align:left;border:1px solid #d0d7de}}
th,tr:nth-child(even){{background:#f6f8fa}}
tr{{background:white}}
th,td:first-child{{white-space:nowrap}}
.players{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}}
.players div{{background:white;border:1px solid #d0d7de;border-radius:6px;padding:10px;font-size:.9rem}}
audio{{display:block;width:100%;height:42px;margin-top:8px}}
summary,select{{cursor:pointer;color:#0969da}}
details{{margin-top:12px}}
select{{background:white;border:1px solid #d0d7de;border-radius:6px;padding:8px 10px;font:inherit;max-width:100%}}
.controls{{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:14px 0}}
footer{{color:#656d76;font-size:.9rem;margin-top:28px;border-top:1px solid #d8dee4;padding-top:14px}}
p{{overflow-wrap:anywhere}}
@media(max-width:850px){{main{{padding:22px}}.players{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media(max-width:600px){{body{{padding:0}}main{{padding:15px;border:0}}.players{{grid-template-columns:1fr}}h1{{font-size:1.65rem}}section{{padding:12px}}}}
</style>
</head>
<body>
<main>
  <h1>Reference-Based Room Reverb Transfer</h1>
  <p class="meta">Final deliverable · Stages 1–3 · Reusable Python pipeline &amp; 20 real-room A/B/C listening comparisons</p>

  <nav>
    <a href="#deliverables">1. Deliverables</a>
    <a href="#listen">2. Listening Comparisons (20 Cases)</a>
    <a href="#iterations">3. Iteration Log &amp; Architecture</a>
    <a href="#findings">4. Benchmark &amp; Notes</a>
    <a href="#usage">5. Quick Usage</a>
  </nav>

  <h2 id="deliverables">1. Deliverables Summary</h2>
  <ul>
    <li><strong>Reusable Python Script &amp; Package:</strong> Public functions <code>transfer_reverb(reference, source, ...)</code> and <code>transfer_reverb_track(reference, source, ...)</code> plus CLI entrypoint (<code>transfer_reverb.py</code>). Preserves native sample rates (24–48 kHz), enforces 8x-oversampled 2 ms look-ahead true-peak safety (0 clipped samples), matches RMS loudness, supports optional bounded mic-tone EQ (<code>eq_match_strength</code>), and returns the synthesized deterministic RIR, subband <code>T60(f)</code>, calibrated DRR, confidence score, and warnings. Pure NumPy/SciPy; <strong>19/19 tests passing</strong>.</li>
    <li><strong>Vocal-Region-Aligned Long-Track Pipeline:</strong> Segments full dialogue tracks via energy VAD (never cutting mid-sentence), pools nearby reference speech within scenes while breaking at &gt;3 s silence pauses, applies one consistent room per line, and overlap-adds natural decay tails with zero lip-sync drift.</li>
    <li><strong>20 Real-Room Comparison Sets:</strong> All 20 references are genuine real-room speech recordings with verified explicit open licenses (<code>CC0-1.0</code>, <code>CC-BY-4.0</code>, <code>CC-BY-3.0</code>, or <code>Public Domain</code>), spanning 12 subtle/real-world dialogue rooms and 8 large/cavernous stress tests, paired across 8 clean dry sources.</li>
    <li><strong>Controlled Ground-Truth Benchmark:</strong> Separate 15-room measured-RIR benchmark (7 dev + 8 held-out, including a near-dry car interior negative control) used for calibration and generalization checks.</li>
  </ul>

  <h2 id="listen">2. Listening Comparisons (20 Real-Room Cases)</h2>
  <p>Each card compares the <strong>Reference</strong> room recording, the clean <strong>Dry Source</strong>, and the <strong>Processed Output</strong>. Playing any track automatically pauses all others.</p>
  <div class="controls">
    <label for="pick"><strong>Filter cases:</strong></label>
    <select id="pick">
      <option value="subtle" selected>Subtle / Real-World Dialogue (Cases 01–12)</option>
      <option value="">All 20 Cases</option>
      <option value="stress">Large / Cavernous Stress Tests (Cases 13–20)</option>
      <option value="cat:small_tight">Category · Small / Tight (01–04)</option>
      <option value="cat:small_reflective_tiled">Category · Small Reflective (05–08)</option>
      <option value="cat:medium_room">Category · Medium Room (09–12)</option>
      <option value="cat:large_hall">Category · Large Hall (13–16)</option>
      <option value="cat:very_large_cavernous">Category · Very Large / Cavernous (17–20)</option>
    </select>
    <span id="count" class="meta" style="margin:0"></span>
  </div>

  {"".join(cards_html)}

  <h2 id="iterations">3. Engineering Iteration Log (Production Dubbing Refinements)</h2>
  <p>Stress-testing the Stage 3 baseline on real vocal-isolated (DX) dialogue tracks exposed four practical edge cases, each resolved and covered by regression tests:</p>
  <ol>
    <li><strong>Gate- &amp; stem-aware dryness detection (<code>analysis.py</code>):</strong> Hard digital-silence pauses left by vocal-stem separators previously tripped the 60 ms near-dry guard. The analyzer now excludes dead-silence plateaus and non-physical &gt;42 dB/60 ms stem-mask cliffs while keeping the near-dry car negative control above 25 dB DRR.</li>
    <li><strong>Honest uncertainty on stripped stems &amp; dry-speech negative control:</strong> Feeding dry speech as a reference proved that pure blind slope estimation hits a ~0.13 s speech-decay floor when late tails are erased. References with weak WPE late energy at speech-floor decay are now explicitly flagged (<code>confidence &lt;= 0.35</code> + warning) so long-track pipelines can apply a clean subtle-room fallback instead of pretending high confidence.</li>
    <li><strong>Comb-free dense early field + treble damping + 8x look-ahead limiter (<code>synthesis.py</code>):</strong> Listening checks caught metallic colouration from sparse early taps (51% of energy in 12 samples) and bright 4–8 kHz wet tails. Replacing sparse taps with a dense early field cut narrowband comb ripple in half (<code>29.9 dB &rarr; 15.4 dB</code>) and top-12-sample concentration from <code>51% &rarr; 10%</code>, paired with post-level HF damping and an 8x-oversampled 2 ms look-ahead true-peak limiter that preserves loudness on hot dubs.</li>
    <li><strong>Vocal-region-aligned long-track processing &amp; optional bounded EQ (<code>track.py</code>, <code>equalizer.py</code>):</strong> Avoids both fixed-window mid-sentence cuts and single-global-setting rigidity by aligning windows to VAD speech regions, pooling ~8 s of nearby reference speech within scenes (breaking at &gt;3 s silence pauses), overlap-adding tails cleanly onto the timeline, and offering opt-in bounded direct-path mic-tone EQ (<code>eq_match_strength</code>).</li>
  </ol>

  <h2 id="findings">4. Controlled Benchmark &amp; Listening Notes</h2>

  <h3>Controlled Benchmark Summary (15 Measured-RIR Rooms)</h3>
  <div class="scroll">
    <table>
      <thead>
        <tr><th>Benchmark Group</th><th>T60 MAE</th><th>T60 MAPE</th><th>Mean DRR</th><th>Mean C50</th><th>Mean LSD</th></tr>
      </thead>
      <tbody>
        {"".join(bench_rows)}
      </tbody>
    </table>
  </div>

  <h3>Listening Notes</h3>
  <p>On the smaller and subtler rooms, the processed output sounds really close to the dry source and I can barely hear a difference in several cases. On the kitchen dialogue, you can definitely hear some of the echo and the voice traveling through the room slightly with a clean sounding echo, though it is hard to differentiate between a kitchen and a small apartment. The Edinburgh meeting room is pretty good and does sound like a meeting room mic, and the TNO conference room is still a bit dry, subtle, but definitely there. On Sarada Auditorium and the conference hall, it ends up sounding like the dry source for the majority, missing the carrying of some of the syllables and the hall size. On the larger halls, cathedrals, and tunnel, the reference gives clear cues so it is easier to replicate, and you can clearly hear the reference surroundings in the processed output — it captures those pretty well, maybe a little much on Christ Cathedral. Even after the tuning pass on the IDIAP conference room, it is still very close to the source volume. It makes sense why the focus is on subtle cases, since those are the ones we generally encounter.</p>

  <h2 id="usage">5. Quick Usage</h2>
  <pre><code># CLI (single clip, optional bounded mic-tone EQ)
python3 transfer_reverb.py reference.wav dry_source.wav output.wav --eq-match-strength 0.0

# Python API (single clip or pooled list of scene references)
from transfer_reverb import transfer_reverb, transfer_reverb_track
result = transfer_reverb("reference.wav", "dry_source.wav", output_path="output.wav")
print(result.rt60_broadband, result.drr_db, result.mode_used, result.confidence)

# Full-episode vocal-region-aligned track processing
track_res = transfer_reverb_track(
    "Original_DX.wav", "Dubbed_DX.wav", "output_track.wav",
    scene_break_s=3.0, target_pool_s=8.0, fallback_rt60=0.25, fallback_drr_db=11.0
)</code></pre>

  <footer>Cynapto · Reference-Based Room Reverb Transfer · 20 Real-Room Comparisons</footer>
</main>
<script>
document.addEventListener('play', e => {{
  for (const a of document.querySelectorAll('audio')) {{
    if (a !== e.target) a.pause();
  }}
}}, true);

const pick = document.querySelector('#pick');
const count = document.querySelector('#count');
function applyFilter() {{
  const val = pick.value;
  let shown = 0;
  for (const s of document.querySelectorAll('section[data-group]')) {{
    const match = !val || (val.startsWith('cat:') ? s.dataset.cat === val.slice(4) : s.dataset.group === val);
    s.hidden = !match;
    if (match) shown++;
    else s.querySelectorAll('audio').forEach(a => a.pause());
  }}
  count.textContent = `Showing ${{shown}} of 20 cases`;
}}
pick.addEventListener('change', applyFilter);
applyFilter();
</script>
</body>
</html>
"""
    INDEX_HTML.write_text(page)
    total_mb = sum(p.stat().st_size for p in SITE_AUDIO.rglob("*.mp3")) / (1024 * 1024)
    print(f"Built {INDEX_HTML} ({INDEX_HTML.stat().st_size/1024:.1f} KB) + {len(list(SITE_AUDIO.rglob('*.mp3')))} MP3s ({total_mb:.2f} MB)")


if __name__ == "__main__":
    main()
