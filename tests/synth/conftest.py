import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from scdg.synth.concepts import ConceptPool


@pytest.fixture(scope="session")
def pool():
    return ConceptPool.load()


@pytest.fixture
def example_spec():
    return json.loads((ROOT / "tests" / "fixtures" / "synth" / "example_spec.json").read_text())
