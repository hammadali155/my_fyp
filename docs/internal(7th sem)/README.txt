Jawhar - FYP Documentation (LaTeX project)
==========================================

Main file:  COMSATS MS Format Thesis.tex   (same structure as the department template)
Compiled:   Jawhar_FYP_Documentation.pdf

How to build
------------
Overleaf: upload this folder (or the zip), set "COMSATS MS Format Thesis.tex" as the main
document, compiler pdfLaTeX. Bibliography is BibTeX (project_references.bib).

Local:   latexmk -pdf "COMSATS MS Format Thesis.tex"
   or:   pdflatex -> bibtex -> pdflatex -> pdflatex

Folders
-------
sections/         initial_pages, chapter1-4, conclusions, appendix
images/           all diagrams as vector PDFs (used by the document)
diagram_sources/  editable sources of every diagram
                  *.dot -> Graphviz:  dot -Tpdf usecase.dot -o ../images/usecase.pdf
                  *.tex -> TikZ / pgf-umlsd standalone files: pdflatex layered.tex

Please check before submission
------------------------------
- Supervisor designation (e.g. Lecturer / Assistant Professor) is not written; add it on
  the third page (sections/initial_pages.tex, "Supervisor" block) if required.
- External examiner and HOD names on the Certificate of Approval are kept from the
  department template; confirm them for your group.
- Dates are set to "Fall, 2026" / "December, 2026".
