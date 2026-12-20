# Build the paper: make        Clean: make clean
# arXiv bundle (sources + .bbl): make arxiv
all: main.pdf

main.pdf: main.tex references.bib sections/*.tex
	latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex

arxiv: main.pdf
	rm -f arxiv.tar.gz
	tar czf arxiv.tar.gz main.tex main.bbl references.bib sections figures

clean:
	latexmk -C
	rm -f main.bbl arxiv.tar.gz

.PHONY: all arxiv clean
