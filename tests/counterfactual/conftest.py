import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

FIXTURES = ROOT / "tests" / "fixtures" / "counterfactual"


@pytest.fixture(scope="session")
def eng():
    from scdg.counterfactual import read_conllu

    return list(read_conllu(FIXTURES / "eng.conllu"))


@pytest.fixture(scope="session")
def hin():
    from scdg.counterfactual import read_conllu

    return list(read_conllu(FIXTURES / "hin.conllu"))
