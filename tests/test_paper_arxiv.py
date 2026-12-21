"""paper/scripts/make_arxiv.py and check_log.py: arXiv bundle rules and log checks (no TeX needed)."""

import importlib.util
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "paper" / "scripts"


def _load(name):
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.remove(str(SCRIPTS))


arx = _load("make_arxiv")
chk = _load("check_log")
pages = _load("check_pages")


def test_strip_comments_keeps_output():
    src = "% header\nText 50\\% done % note\n  % indented\n\\foo{a}%\nend"
    assert arx.strip_comments(src) == "Text 50\\% done %\n\\foo{a}%\nend"
    assert arx.strip_comments("a \\\\% comment") == "a \\\\%"
    verb = "\\begin{verbatim}\n50% kept\n\\end{verbatim}"
    assert arx.strip_comments(verb) == verb


def _paper(tmp_path, draft=True, sim=True, date="\\today"):
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "sections").mkdir()
    (tmp_path / "figures").mkdir()
    (tmp_path / "tables").mkdir()
    (tmp_path / "main.tex").write_text(
        "% private: do not ship\n\\documentclass{article}\n"
        f"\\newif\\ifdraft \\draft{'true' if draft else 'false'}\n"
        f"\\date{{{date}}}\n\\begin{{document}}\n\\input{{sections/a}}\n"
        "\\bibliographystyle{plainnat}\n\\bibliography{references}\n\\end{document}\n")
    (tmp_path / "sections" / "a.tex").write_text("Hello % secret note\n\\input{sections/b}\n")
    (tmp_path / "sections" / "b.tex").write_text("Nested.\n")
    (tmp_path / "sections" / "unused.tex").write_text("Not in the paper.\n")
    (tmp_path / "tables" / "t.tex").write_text("% generated\na & b \\\\\n")
    (tmp_path / "figures" / "fig.pdf").write_bytes(b"%PDF-1.5\n")
    (tmp_path / "figures" / "unused.pdf").write_bytes(b"%PDF-1.5\n")
    (tmp_path / "figures" / "source.tex").write_text("\\simfigstrue\n" if sim else "\\simfigsfalse\n")
    (tmp_path / "main.bbl").write_text("\\begin{thebibliography}{1}\n\\bibitem{x} X.\n\\end{thebibliography}\n")
    (tmp_path / "references.bib").write_text("@misc{x}\n")
    (tmp_path / "main.fls").write_text(
        "PWD /x\nINPUT /usr/share/texlive/article.cls\nINPUT main.tex\nINPUT ./main.aux\n"
        "INPUT ./sections/a.tex\nINPUT sections/b.tex\nINPUT ./tables/t.tex\nINPUT ./figures/fig.pdf\n"
        "INPUT ./figures/source.tex\nOUTPUT main.pdf\n")
    return tmp_path


def test_bundle_contents(tmp_path):
    root = _paper(tmp_path)
    files = arx.collect(root)
    assert sorted(files) == ["figures/fig.pdf", "figures/source.tex", "main.tex", "tables/t.tex"]
    main = files["main.tex"].decode()
    assert main.startswith("\\pdfoutput=1\n")
    assert "Hello %" in main and "Nested." in main and "\\bibitem{x}" in main
    assert "secret" not in main and "private" not in main
    assert "\\bibliography{" not in main and "\\bibliographystyle" not in main
    assert files["tables/t.tex"] == b"a & b \\\\\n"
    assert arx.validate(files) == []


def test_validate_flags_bad_files():
    files = {"main.tex": b"x", "figures/a.eps": b"", "figures/.hidden.pdf": b"", "my fig.png": b"",
             "main.aux": b""}
    problems = "\n".join(arx.validate(files))
    for what in ("a.eps", ".hidden.pdf", "my fig.png", "main.aux"):
        assert what in problems


def test_final_guards(tmp_path):
    root = _paper(tmp_path)
    reasons = arx.final_guards(root)
    assert len(reasons) == 3  # draft, simulated figures, \today
    ready = _paper(tmp_path / "ok", draft=False, sim=False, date="December 2026")
    assert arx.final_guards(ready) == []


def test_main_refuses_placeholder_figures(tmp_path, capsys):
    root = _paper(tmp_path, draft=False, sim=True, date="December 2026")
    assert arx.main(["--root", str(root), "--no-compile"]) == 2
    assert "simulated" in capsys.readouterr().err
    assert not (root / "arxiv.tar.gz").exists()


def test_draft_bundle_written(tmp_path):
    root = _paper(tmp_path)
    assert arx.main(["--root", str(root), "--draft", "--no-compile"]) == 0
    with tarfile.open(root / "arxiv-draft.tar.gz") as tar:
        assert sorted(tar.getnames()) == ["figures/fig.pdf", "figures/source.tex", "main.tex", "tables/t.tex"]


LOG_OK = "Overfull \\hbox (3.24394pt too wide) in paragraph at lines 81--83\nOutput written on main.pdf (48 pages, 1 bytes).\n"


@pytest.mark.parametrize("extra,ok", [
    ("", True),
    ("Overfull \\hbox (12.5pt too wide) in paragraph at lines 1--2\n", False),
    ("LaTeX Warning: Citation `smith2020' on page 3 undefined on input line 12.\n", False),
    ("LaTeX Warning: Reference `fig:x' on page 3 undefined on input line 12.\n", False),
    ("LaTeX Warning: There were undefined references.\n", False),
    ("LaTeX Warning: Label `sec:a' multiply defined.\n", False),
])
def test_check_log(extra, ok):
    failures, _ = chk.check(LOG_OK + extra, overfull_pt=5)
    assert (failures == []) is ok


def test_check_log_unwraps_long_lines():
    line = "LaTeX Warning: Citation `a_really_long_citation_key_that_wraps_the_log_line_at' on page 3 undefined on input line 9."
    wrapped = line[:79] + "\n" + line[79:] + "\n"
    failures, _ = chk.check(wrapped)
    assert failures and "a_really_long" in failures[0]


def test_check_pages_reads_main_text_end(tmp_path):
    aux = tmp_path / "neurips.aux"
    aux.write_text("\\newlabel{maintext:end}{{6}{9}{Limitations}{section*.3}{}}\n")
    assert pages.end_page(aux.read_text()) == 9
    assert pages.main([str(aux), "--max-pages", "9"]) == 0
    assert pages.main([str(aux), "--max-pages", "8"]) == 1
    aux.write_text("\\newlabel{other}{{1}{2}}\n")
    assert pages.main([str(aux)]) == 2

