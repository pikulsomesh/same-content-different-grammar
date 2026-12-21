from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


import os

# Unit tests score toy "test" splits; the prereg-v1 guard in scdg.train is for real data. Set at import
# time so module- and session-scoped fixtures that train toy models see it too.
os.environ.setdefault("SCDG_ALLOW_UNTAGGED_TEST", "1")
