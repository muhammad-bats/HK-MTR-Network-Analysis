"""Export an HTML file to PDF with Playwright's headless Chromium.

Usage (from the repository root, inside the project environment, see environment.yml):
    python scripts/export_pdf.py paper/paper.html paper/paper.pdf --format a4
    python scripts/export_pdf.py slides/slides.html slides/slides.pdf --format slides

a4     -> A4 portrait; margins come from the HTML's @page rule; page number centred in the footer (Times).
          Running header on every page except page 1 (left: title, italic; right: course · PolyU Applied
          Mathematics; 9 pt, muted). Chromium's header template cannot skip page 1, so the header is rendered once
          as a transparent A4 stamp and overlaid on pages 2+ with pikepdf.
          After export, `pdffonts` must show an embedded Times New Roman face, else the script exits 1.
          If Times New Roman is not installed on this machine, it warns loudly and accepts TeX Gyre Termes.
slides -> 13.333 x 7.5 in (16:9), matching the slide CSS, zero margins, no footer.
Backgrounds are printed.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import project_config as cfg  # noqa: E402

HEADER_RIGHT = "AMA2233 · PolyU Applied Mathematics"
HEADER_HTML = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@page {{ size: A4; margin: 0; }}
html, body {{ margin: 0; background: transparent; }}
.h {{ position: absolute; top: 11mm; left: 20mm; right: 20mm; display: flex; justify-content: space-between;
     font-family: "Times New Roman", "TeX Gyre Termes", "Liberation Serif", serif; font-size: 9pt; color: #555b63; }}
</style></head><body><div class="h"><i>{cfg.TITLE}</i><span>{HEADER_RIGHT}</span></div></body></html>"""

FOOTER = ('<div style="width:100%; text-align:center; font-family:\'Times New Roman\', \'TeX Gyre Termes\', serif; '
          'font-size:9pt; color:#333;"><span class="pageNumber"></span></div>')

FORMATS = {
    "a4": {"format": "A4", "display_header_footer": True, "header_template": "<span></span>",
           "footer_template": FOOTER},
    "slides": {"width": "13.333in", "height": "7.5in", "display_header_footer": False,
               "margin": {"top": "0", "right": "0", "bottom": "0", "left": "0"}},
}

TIMES_PATHS = [Path("/System/Library/Fonts/Supplemental/Times New Roman.ttf"),
               Path("/Library/Fonts/Times New Roman.ttf"),
               Path("C:/Windows/Fonts/times.ttf"),
               Path("/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf")]


def check_fonts(pdf: Path) -> None:
    """Fail unless a Times New Roman face is embedded (the paper is set in Times New Roman)."""
    exe = shutil.which("pdffonts")
    if exe is None:
        sys.exit("FONT CHECK FAILED: pdffonts not found (conda install -c conda-forge poppler)")
    out = subprocess.run([exe, str(pdf)], capture_output=True, text=True, check=True).stdout
    names = [ln.split()[0] for ln in out.splitlines()[2:] if ln.strip()]
    times = sorted({n.split("+")[-1] for n in names if "TimesNewRoman" in n})
    termes = sorted({n.split("+")[-1] for n in names if "TeXGyreTermes" in n})
    if times:
        print(f"Font check passed: Times New Roman embedded ({', '.join(times)})")
        return
    if termes and not any(p.exists() for p in TIMES_PATHS):
        bar = "!" * 78
        print(f"{bar}\nWARNING: Times New Roman is not installed on this machine. The PDF uses the TeX Gyre Termes "
              f"fallback ({', '.join(termes)}).\nExport on a machine with Times New Roman for the final PDF.\n{bar}")
        return
    sys.exit(f"FONT CHECK FAILED: no Times New Roman face embedded in {pdf}. Fonts found: {sorted(set(names))}")


def export(html: Path, pdf: Path, fmt: str) -> None:
    pdf.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(html.resolve().as_uri(), wait_until="networkidle")
        page.emulate_media(media="print")
        if fmt == "a4":
            # Chromium silently shrinks every page if anything is wider than the text block: fail instead.
            page.set_viewport_size({"width": 643, "height": 900})       # 17 cm text width at 96 dpi
            # fail if the document or any element is wider than the text block
            over = page.evaluate("""() => { const W = document.body.clientWidth; const out = [];
                if (document.documentElement.scrollWidth > W + 1) out.push('document width ' + document.documentElement.scrollWidth + ' px > ' + W + ' px');
                document.querySelectorAll('body *').forEach(e => { const r = e.getBoundingClientRect();
                  if (r.right > W + 1) out.push(e.tagName + ' ' + (e.textContent || '').slice(0, 50)); });
                return out.slice(0, 5); }""")
            if over:
                browser.close()
                sys.exit("LAYOUT CHECK FAILED: content wider than the 17 cm text block (pages would be shrunk): "
                         + " | ".join(over))
        page.pdf(
            path=str(pdf),
            print_background=True,
            prefer_css_page_size=True,
            **FORMATS[fmt],
        )
        if fmt == "a4":
            stamp_page = browser.new_page()
            stamp_page.set_content(HEADER_HTML)
            stamp_bytes = stamp_page.pdf(format="A4", print_background=False, prefer_css_page_size=True,
                                         margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        browser.close()
    if fmt == "a4":
        add_running_header(pdf, stamp_bytes)


def add_running_header(pdf: Path, stamp_bytes: bytes) -> None:
    """Overlay the header stamp on every page except the first (title page), with pikepdf."""
    import io
    import pikepdf
    with pikepdf.open(io.BytesIO(stamp_bytes)) as stamp, pikepdf.open(pdf, allow_overwriting_input=True) as doc:
        for pg in doc.pages[1:]:
            pg.add_overlay(stamp.pages[0])
        doc.save(pdf)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input_html", type=Path)
    ap.add_argument("output_pdf", type=Path)
    ap.add_argument("--format", choices=FORMATS, default="a4")
    args = ap.parse_args()
    export(args.input_html, args.output_pdf, args.format)
    try:
        from pypdf import PdfReader
        print(f"Wrote {args.output_pdf} ({len(PdfReader(args.output_pdf).pages)} pages)")
    except ImportError:
        print(f"Wrote {args.output_pdf}")
    normalise(args.output_pdf)
    if args.format == "a4":
        check_fonts(args.output_pdf)


def normalise(pdf: Path) -> None:
    """Rewrite the PDF with pikepdf (clean xref/trailer; removes the 'object count exceeds trailer size' warning),
    then require `qpdf --check` to report no errors or warnings."""
    import pikepdf
    with pikepdf.open(pdf, allow_overwriting_input=True) as p:
        p.save(pdf)
    exe = shutil.which("qpdf")
    if exe is None:
        print("WARNING: qpdf not found; structure check skipped (conda install -c conda-forge qpdf)")
        return
    r = subprocess.run([exe, "--check", str(pdf)], capture_output=True, text=True)
    if r.returncode != 0 or "WARNING" in (r.stdout + r.stderr):
        sys.exit(f"QPDF CHECK FAILED ({r.returncode}):\n{r.stdout}{r.stderr}")
    print("qpdf --check: no errors or warnings")


if __name__ == "__main__":
    main()
