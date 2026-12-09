"""Check that every number in the paper and slide PDFs comes from results/results_summary.json.

    python scripts/check_numbers.py [paper/paper.pdf]

1. Freshness: paper/paper.html must be newer than the JSON, the section template and the builder; the PDF newer than
   paper.html. Otherwise the PDF may show stale numbers.
2. Template check (strict): the paper is built in memory with every {{placeholder}} replaced by a marker, so any
   digit still present was typed by hand; it must be removed by an allow-list rule.
3. PDF check: every number in the PDF text from the title to the end of the Conclusion (the reference list is bibliographic
   and is skipped) must either match a JSON value within the rounding it is shown at, or be removed first by a
   labelled allow-list rule (years, section/figure/table/equation numbers, chapter numbers, method parameters fixed
   by design). Anything left unmatched is printed and the script exits 1.
4. Slides: freshness of slides/slides.html and slides/slides.pdf; template check of build_slides.py (slides built
   with every placeholder masked); every number in slides/slides.pdf matched against the JSON like the paper.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import project_config as cfg  # noqa: E402

sys.path.insert(0, str(ROOT / "paper"))

JSON_PATH = cfg.RESULTS_JSON
HTML_PATH = cfg.PAPER_DIR / "paper.html"
PDF_PATH = cfg.PAPER_DIR / "paper.pdf"
SLIDES_PDF = cfg.SLIDES_DIR / "slides.pdf"
SOURCES = [JSON_PATH, ROOT / "paper" / "paper_sections.py", ROOT / "scripts" / "build_paper.py",
           ROOT / "scripts" / "paper_lib.py"]

MINUS = "−"
NUM = re.compile(r"(?<![\w.])[-−]?\d[\d,]*(?:\.\d+)?(?![\w])")

# (reason, regex) applied in order; each match is removed from the text before numbers are extracted
ALLOW = [
    ("course code", r"AMA\s?2233"),
    ("Wikidata property", r"P625"),
    ("date in the title block", r"November 2026"),
    ("citation years", r"\b(?:19|20)\d\d\b"),
    ("section headings", r"^\s*\d(?:\.\d)?\s+(?=[A-Z])"),
    ("research-question labels", r"RQ\d(?:\s?[–-]\s?RQ\d)?"),
    ("figure/table/equation/section references", r"(?:Figure|Table|Eq\.|Section)\s?\d+(?:\.\d+)?(?:\s?[a-d]\b)?"),
    ("figure/table caption labels", r"^(?:Figure|Table)\s\d+\."),
    ("chapter numbers", r"Ch(?:apters?|\.)\s?\d(?:\s?[–-]\s?\d)?"),
    ("equation numbers at line end", r"\(\d\)\s*$"),
    ("page numbers", r"^\d{1,2}\s*$"),
    ("percentile band", r"5th\s?[–-]\s?95th(?: percentile)?"),
    ("confidence level", r"95%\s?CI"),
    ("PageRank damping factors (design parameters)", r"d\s?=\s?0\.(?:85|99)"),
    ("k-sweep range (design)", r"k\s?=\s?2\s?[–-]\s?15|from 2 to 15|k = 15"),
    ("CV folds (design)", r"5-fold"),
    ("one-standard-error rule", r"one-standard-error|1-SE"),
    ("tau grid bounds (design)", r"from 0 to 6 min"),
    ("closures simulated (design)", r"m = 1 to 12"),
    ("Hazen plotting position", r"\(i\s?[−-]\s?0\.5\)"),
    ("KDE half bandwidth label", r"h/2"),
    ("N^(-1/2) rate", r"N\s?[−-]\s?1/2|−1/2"),
    ("Lasso norm subscripts and constants in display math", r"[∥‖]\s?[12]"),
    ("zero fare (definition of the excluded pairs)", r"HK\$0\b"),
    ("unit min^-1", r"min\s?[−-]\s?1\b"),
    ("gradient-descent step size symbol", r"1/\s?L\b"),
    ("edge weight definition 1/t", r"1/\s?t\b"),
    ("implied-effect formula", r"exp\(β̂\)\s?[−-]\s?1"),
    ("closures at which the SE is shown (design)", r"m = 5\b"),
]


def json_numbers(node, out: set[float]) -> set[float]:
    if isinstance(node, dict):
        for k, v in node.items():
            try:
                out.add(float(k))
            except ValueError:
                pass
            json_numbers(v, out)
    elif isinstance(node, list):
        out.add(float(len(node)))
        for v in node:
            json_numbers(v, out)
    elif isinstance(node, bool):
        pass
    elif isinstance(node, (int, float)):
        out.add(float(node))
    return out


def matches(token: str, values: set[float]) -> bool:
    t = token.replace(",", "").replace(MINUS, "-")
    x = abs(float(t))
    dec = len(t.split(".")[1]) if "." in t else 0
    tol = 0.5 * 10 ** (-dec) + 1e-9
    return any(abs(abs(v) - x) <= tol for v in values)


def pdf_numbers(body: list[str], values: set[float], allow) -> tuple[int, list, dict]:
    """Every number in the text lines must match a JSON value within its shown rounding, or be removed by `allow`."""
    sci = re.compile(r"(\d+\.\d+)\s?×\s?10\s?[−-]\s?(\d+)")       # scientific notation "a × 10−b"
    n_checked, unmatched = 0, []
    allow_hits = {reason: 0 for reason, _ in allow}
    for ln_no, ln in enumerate(body, 1):
        s = ln
        for m in sci.finditer(s):
            val = float(m.group(1)) * 10 ** -int(m.group(2))
            n_checked += 1
            if not any(v != 0 and abs(val - v) / abs(v) < 0.05 for v in values):
                unmatched.append((ln_no, m.group(0), ln.strip()))
        s = sci.sub(" ", s)
        for col in re.split(r"\s{3,}", s):            # -layout columns (equation numbers, table cells)
            c = col
            for reason, pat in allow:
                c, k = re.subn(pat, " ", c, flags=re.M)
                allow_hits[reason] += k
            for m in NUM.finditer(c):
                n_checked += 1
                if not matches(m.group(0), values):
                    unmatched.append((ln_no, m.group(0), ln.strip()))
    return n_checked, unmatched, allow_hits


# extra allow-list for the slides (design values, labels, maths symbols)
SLIDE_ALLOW = ALLOW + [
    ("slide numbers", r"\b\d{1,2}\s?/\s?16\b"),
    ("limit d -> 1 (definition)", r"d\s?→\s?1"),
    ("y = ±1 (definition)", r"y\s?=\s?±\s?1"),
    ("elasticity below 1 (definition)", r"below 1\b"),
    ("closures at which results are shown (design)", r"\b5 (?:random|targeted) closures"),
]


def check_slides(values: set[float]) -> list[str]:
    """Slides: freshness, hand-typed digits in the template, and every number in the slide PDF."""
    import build_slides
    problems = []
    html_p, pdf_p = build_slides.OUT_HTML, SLIDES_PDF
    srcs = [JSON_PATH, ROOT / "scripts" / "build_slides.py", ROOT / "scripts" / "paper_lib.py"]
    newest = max(srcs, key=lambda p: p.stat().st_mtime)
    if not html_p.exists() or html_p.stat().st_mtime < newest.stat().st_mtime:
        problems.append(f"{html_p.relative_to(ROOT)} is older than {newest.relative_to(ROOT)}: rerun scripts/build_slides.py")
    if not pdf_p.exists() or pdf_p.stat().st_mtime < html_p.stat().st_mtime:
        problems.append("slides/slides.pdf is older than slides/slides.html: rerun scripts/export_pdf.py --format slides")

    # template check: every placeholder masked; the maths is replaced by a blank (symbols, not results)
    class Marked(build_slides.Results):
        def fmt(self, key, spec=None):
            super().fmt(key, spec)
            return "§"
    real_katex = build_slides.render_katex
    build_slides.render_katex = lambda items: [""] * len(items)
    try:
        doc, deck = build_slides.build(Marked(JSON_PATH))
    finally:
        build_slides.render_katex = real_katex
    doc = re.sub(r"<(style|script)>.*?</\1>", " ", doc, flags=re.S)
    texts = [("slides", ln) for ln in re.sub(r"<[^>]+>", "\n", doc).replace("&amp;", "&").replace("&nbsp;", " ").splitlines()]
    typed = []
    for where, ln in texts:
        c = ln
        for _, pat in SLIDE_ALLOW:
            c = re.sub(pat, " ", c, flags=re.M)
        typed += [(where, m.group(0), ln.strip()) for m in NUM.finditer(c)]
    for where, tok, ctx in typed:
        problems.append(f"hand-typed number '{tok}' in the {where} template — {ctx[:100]}")
    print(f"slides template check: {len(typed)} hand-typed number(s) outside placeholders")

    if pdf_p.exists():
        text = subprocess.run([shutil.which("pdftotext"), "-layout", str(pdf_p), "-"], capture_output=True, text=True,
                              check=True).stdout
        n_checked, unmatched, hits = pdf_numbers(text.splitlines(), values, SLIDE_ALLOW)
        print(f"slides check: {n_checked} numbers checked in {pdf_p.relative_to(ROOT)}")
        print("  allow-list removals: " + ", ".join(f"{r} ×{n}" for r, n in hits.items() if n))
        for ln_no, tok, ctx in unmatched:
            problems.append(f"slides.pdf line {ln_no}: '{tok}' not in results_summary.json — {ctx[:100]}")
    return problems


def main() -> None:
    pdf = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else PDF_PATH
    problems = []
    # 1. freshness
    newest_src = max(SOURCES, key=lambda p: p.stat().st_mtime)
    if HTML_PATH.stat().st_mtime < newest_src.stat().st_mtime:
        problems.append(f"paper/paper.html is older than {newest_src.relative_to(ROOT)}: rerun scripts/build_paper.py")
    if pdf.stat().st_mtime < HTML_PATH.stat().st_mtime:
        problems.append(f"{pdf.relative_to(ROOT)} is older than paper.html: rerun scripts/export_pdf.py")

    # 2. template check: hand-typed digits in the paper text
    import build_paper
    import paper_lib
    import paper_sections

    class Marked(paper_lib.Results):
        def fmt(self, key, spec=None):
            super().fmt(key, spec)                      # still fails on a missing key
            return "§"
    res = Marked(JSON_PATH)
    doc = build_paper.Doc(res)
    abstract, _ = paper_sections.build(doc)
    doc._flush_held()
    refs_at = next(i for i, part in enumerate(doc.parts) if 'id="sec-references"' in part)
    raw = doc._text(abstract) + "\n" + "\n".join(doc.parts[:refs_at])
    raw = re.sub(r"@@MATH\d+@@", " ", raw)                      # display and inline math (symbols, not results)
    raw = doc.num.resolve(raw)
    raw = re.sub(r"<[^>]+>", " ", raw).replace("&nbsp;", " ").replace("&amp;", "&")
    typed = []
    for ln in raw.splitlines():
        c = ln
        for reason, pat in ALLOW:
            c = re.sub(pat, " ", c, flags=re.M)
        typed += [(m.group(0), ln.strip()) for m in NUM.finditer(c)]
    for tok, ctx in typed:
        problems.append(f"hand-typed number '{tok}' in the template — {ctx[:110]}")
    print(f"template check: {len(typed)} hand-typed number(s) outside placeholders")

    # 3. numbers in the PDF
    exe = shutil.which("pdftotext") or sys.exit("pdftotext not found (conda install -c conda-forge poppler)")
    text = subprocess.run([exe, "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    lines = text.splitlines()
    ref_idx = max((i for i, ln in enumerate(lines) if ln.strip() == "References"), default=len(lines))
    values = json_numbers(json.loads(JSON_PATH.read_text()), set())
    n_checked, unmatched, allow_hits = pdf_numbers(lines[:ref_idx], values, ALLOW)
    print(f"check_numbers: {n_checked} numbers checked in {pdf.relative_to(ROOT)} (lines 1–{ref_idx}, references skipped)")
    print("  allow-list removals: " + ", ".join(f"{r} ×{n}" for r, n in allow_hits.items() if n))
    for ln_no, tok, ctx in unmatched:
        problems.append(f"line {ln_no}: '{tok}' not in results_summary.json — {ctx[:110]}")

    # 4. slides
    problems += check_slides(values)
    if problems:
        print("FAILED:")
        for p in problems:
            print("  " + p)
        sys.exit(1)
    print("PASSED: every number matches results_summary.json or an allow-list rule; outputs are up to date.")


if __name__ == "__main__":
    main()
