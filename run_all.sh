#!/usr/bin/env bash
# Full pipeline: prepare data -> notebook -> animation -> paper -> slides -> README -> site -> checks.
#
#   ./run_all.sh                      # inside the activated environment (environment.yml)
#   CONDA_ENV=<name> ./run_all.sh     # wraps every step in `conda run -n <name>`
#
# Every number in the paper and slides comes from results/results_summary.json, written by the notebook.
set -euo pipefail
cd "$(dirname "$0")"

run() {
  if [[ -n "${CONDA_ENV:-}" ]]; then conda run -n "$CONDA_ENV" --no-capture-output "$@"; else "$@"; fi
}
step() { printf '\n==> %s\n' "$*"; }

step "1/10 Prepare derived data (data/raw -> data/processed)"
run python scripts/prepare_data.py

step "2/10 Execute the notebook (figures/, results/results_summary.json)"
run jupyter nbconvert --to notebook --execute --inplace notebooks/mtr_network_analysis.ipynb \
  --ExecutePreprocessor.timeout=1800 --ExecutePreprocessor.record_timing=False

step "3/10 Render the PageRank animation (slides/anim_pagerank.mp4, docs/assets/pagerank.gif)"
run python scripts/build_animations.py

step "4/10 Build the paper (paper/paper.html -> paper/paper.pdf)"
run python scripts/build_paper.py
run python scripts/export_pdf.py paper/paper.html paper/paper.pdf --format a4

step "5/10 Build the slides (slides/slides.html -> slides/slides.pdf)"
run python scripts/build_slides.py
run python scripts/export_pdf.py slides/slides.html slides/slides.pdf --format slides

step "6/10 Generate README.md from its template and results_summary.json"
run python scripts/build_readme.py

step "7/10 Build the website in docs/ (index, interactive map, standalone slides, paper)"
run python scripts/build_site.py

step "8/10 Check the website in a headless browser (JS-vs-JSON parity, contrast, overflow, MathML)"
run python scripts/check_site.py

step "9/10 Check every number in the PDFs against results_summary.json"
run python scripts/check_numbers.py

step "10/10 Privacy scan: no student IDs anywhere (files, notebook outputs, PDF text)"
hits=0
if grep -rIlE --exclude-dir=build --exclude=run_all.sh '\b[0-9]{8}D\b|Student ID' . ; then hits=1; fi
for pdf in paper/paper.pdf slides/slides.pdf; do
  if run pdftotext "$pdf" - | grep -E '\b[0-9]{8}D\b|Student ID'; then echo "  ^ in $pdf"; hits=1; fi
  if run pdfinfo "$pdf" | grep -E '\b[0-9]{8}D\b|Student ID'; then echo "  ^ in $pdf metadata"; hits=1; fi
done
if [[ $hits -ne 0 ]]; then echo "PRIVACY SCAN FAILED"; exit 1; fi
echo "Privacy scan passed: 0 hits."

printf '\nAll steps completed.\n'
