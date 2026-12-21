#!/usr/bin/env python3
"""Entry point for the synthetic-corpus tools: ``python scripts/synth.py --help``."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scdg.synth.__main__ import main

sys.exit(main())
