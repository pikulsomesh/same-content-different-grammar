# Build the paper: make        Clean: make clean
# Check the log (undefined refs/cites, overfull boxes > OVERFULL_PT): make check
# arXiv bundle: make arxiv (final; refuses drafts and placeholder figures), make arxiv-draft (test bundle)
# Regenerate inputs: make tables (from the repo's CSVs), make figures (simulated placeholders),
# make figures-real (from results/, once the registered runs are in).
OVERFULL_PT ?= 5
PYTHON ?= python3

all: main.pdf

main.pdf: main.tex references.bib sections/*.tex tables/*.tex figures/*.pdf figures/source.tex
	latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex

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
	rm -f main.bbl arxiv.tar.gz arxiv-draft.tar.gz

.PHONY: all check arxiv arxiv-draft clean tables figures figures-real
