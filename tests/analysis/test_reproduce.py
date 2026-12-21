import importlib.util
import shlex
from pathlib import Path

import pytest

from scdg.analysis.__main__ import build_parser


@pytest.mark.parametrize("extra, languages", [([], "auto"), (["--languages", "typology/langs.csv"], "typology/langs.csv")])
def test_reproduce_analysis_command_parses(tmp_path, capsys, extra, languages):
    # load by path: `scripts` is only importable when the repo root is on sys.path (not when running tests/analysis alone)
    spec = importlib.util.spec_from_file_location("reproduce", Path(__file__).resolve().parents[2] / "scripts" / "reproduce.py")
    reproduce = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reproduce)

    reproduce.main(["--from-results", str(tmp_path / "res"), "--print", *extra])
    line = next(l for l in capsys.readouterr().out.splitlines() if "scdg.analysis" in l)
    cmd = shlex.split(line.removeprefix("$ "))
    args = cmd[cmd.index("scdg.analysis") + 1:]
    a = build_parser().parse_args(args)
    assert a.cmd == "build" and a.results == str(tmp_path / "res") and a.languages == languages
