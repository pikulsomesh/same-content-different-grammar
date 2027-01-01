# Build the paper: make        Clean: make clean
# Check the log (undefined refs/cites, overfull boxes > OVERFULL_PT): make check
# arXiv bundle: make arxiv (final; refuses drafts and placeholder figures), make arxiv-draft (test bundle)
# Results from the interim analysis: make results (paper/scripts/integrate_results.py)
# Regenerate inputs: make tables (from the repo's CSVs), make figures (simulated placeholders),
# make figures-real (from results/, once the registered runs are in).
# NeurIPS-length build (same sections, NeurIPS layout, checklist): make neurips; page limit: make check-neurips
# ACL Rolling Review build (primary submission; official acl.sty in acl_style/): make acl; 8-page limit: make check-acl
# Paper figures and numbers from the results (Atlas style): make paper-figures, make numbers (both need the
# analysis; default: the interim build on the progress branch)
OVERFULL_PT ?= 5
MAX_PAGES ?= 9
PYTHON ?= python3

all: main.pdf

main.pdf: main.tex preamble.tex references.bib sections/*.tex tables/*.tex generated/*.tex $(wildcard figures/*.pdf figures/*.png) figures/source.tex
	latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex

neurips: neurips.pdf

neurips.pdf: neurips.tex preamble.tex references.bib sections/*.tex tables/*.tex generated/*.tex $(wildcard figures/*.pdf figures/*.png) figures/source.tex
	latexmk -pdf -interaction=nonstopmode -halt-on-error neurips.tex

ACL_ENV = TEXINPUTS=./acl_style//: BSTINPUTS=./acl_style//:
acl: acl.pdf

acl.pdf: acl.tex preamble.tex references.bib sections/*.tex generated/*.tex $(wildcard figures/*.pdf) acl_style/acl.sty
	$(ACL_ENV) latexmk -pdf -interaction=nonstopmode -halt-on-error acl.tex

check-acl: acl.pdf
	$(PYTHON) scripts/check_log.py acl.log --overfull-pt $(OVERFULL_PT)
	$(PYTHON) scripts/check_pages.py acl.aux --max-pages 8

numbers:
	$(PYTHON) make_numbers.py

paper-figures:
	$(PYTHON) figures.py

# Main text within MAX_PAGES pages, plus the same log checks as the arXiv build.
check-neurips: neurips.pdf
	$(PYTHON) scripts/check_log.py neurips.log --overfull-pt $(OVERFULL_PT)
	$(PYTHON) scripts/check_pages.py neurips.aux --max-pages $(MAX_PAGES)

# Wire the latest interim analysis (progress branch) into generated/ and figures/.
results:
	$(PYTHON) scripts/integrate_results.py

tables:
	python scripts/make_tables.py

figures:
	scripts/make_figures.sh

figures-real:
	scripts/make_figures.sh --real

check: main.pdf
	$(PYTHON) scripts/check_log.py main.log --overfull-pt $(OVERFULL_PT)

# Flattened main.tex with the .bbl inlined and comments stripped, plus only the files pdflatex read;
# checked against arXiv's rules and test-compiled on its own. See scripts/make_arxiv.py.
arxiv: main.pdf
	$(PYTHON) scripts/make_arxiv.py --overfull-pt $(OVERFULL_PT)

arxiv-draft: main.pdf
	$(PYTHON) scripts/make_arxiv.py --draft --overfull-pt $(OVERFULL_PT)

clean:
	latexmk -C
	latexmk -C neurips.tex
	$(ACL_ENV) latexmk -C acl.tex
	rm -f main.bbl arxiv.tar.gz arxiv-draft.tar.gz

.PHONY: results all acl check-acl numbers paper-figures neurips check-neurips check arxiv arxiv-draft clean tables figures figures-real
