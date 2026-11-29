#!/bin/bash
# The firmware design diagrams: every *.dot here (Graphviz) drawn as one page of ../firmware-design.pdf, in name order.
# Change a diagram's .dot when the firmware changes, then run this.
set -e
cd "$(dirname "$0")"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
for f in *.dot; do dot -Tpdf "$f" -o "$T/${f%.dot}.pdf"; done
pdfunite "$T"/*.pdf ../firmware-design.pdf
echo "../firmware-design.pdf: $(ls *.dot | wc -l) pages"
