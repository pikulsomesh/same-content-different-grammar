# Build the paper: make        Clean: make clean
# arXiv bundle (sources + .bbl): make arxiv
# Regenerate inputs: make tables (from the repo's CSVs), make figures (simulated placeholders),
# make figures-real (from results/, once the registered runs are in).
all: main.pdf

main.pdf: main.tex references.bib sections/*.tex tables/*.tex figures/*.pdf figures/source.tex
	latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex

tables:
	python scripts/make_tables.py

figures:
	scripts/make_figures.sh

figures-real:
	scripts/make_figures.sh --real

arxiv: main.pdf
	rm -f arxiv.tar.gz
	tar czf arxiv.tar.gz main.tex main.bbl references.bib sections tables figures

clean:
	latexmk -C
	rm -f main.bbl arxiv.tar.gz

.PHONY: all arxiv clean tables figures figures-real
