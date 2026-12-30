"""Command-line WAV renderer."""

import argparse
import json
from dataclasses import fields

from .core import transfer_reverb


def main():
    parser = argparse.ArgumentParser(description="Transfer a dialogue room to a dry voice.")
    parser.add_argument("reference")
    parser.add_argument("source")
    parser.add_argument("output_path", help="Output mono 16-bit WAV")
    parser.add_argument("--mode", choices=["auto", "hybrid_wpe", "parametric"], default="auto")
    parser.add_argument("--wet-scale", type=float, default=1.)
    parser.add_argument("--drr-offset-db", type=float, default=0., help="Positive values reduce reverb")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--eq-match-strength", type=float, default=0.,
                        help="Move broad voice tone toward the reference (0 is off, 0.4 is subtle)")
    parser.add_argument("--no-match-loudness", action="store_false", dest="match_loudness")
    result = transfer_reverb(**vars(parser.parse_args()))
    print(json.dumps({f.name: getattr(result, f.name) for f in fields(result)
                      if f.name not in ("audio", "rir")}, indent=2))
