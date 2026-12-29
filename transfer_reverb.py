#!/usr/bin/env python3
"""Run from a checkout with python transfer_reverb.py reference.wav dry.wav result.wav."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from reverb_transfer import TransferResult, transfer_reverb
from reverb_transfer.cli import main

__all__ = ["TransferResult", "transfer_reverb"]

if __name__ == "__main__":
    main()
