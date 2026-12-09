"""Build paper/paper.html (A4) from the section text in paper/paper_sections.py and results/results_summary.json.

    python scripts/build_paper.py
    python scripts/export_pdf.py paper/paper.html paper/paper.pdf --format a4

Every result number is a {{json.key}} placeholder (scripts/paper_lib.py); a missing key stops the build.
Figures are the notebook's 300-dpi PNGs in figures/. Equations are rendered with the bundled KaTeX at build
time, so the PDF export needs no network.
"""

from __future__ import annotations

import html as html_mod
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "paper"))   # paper_sections.py (the template)
import project_config as cfg                                     # noqa: E402
from paper_lib import Numbering, Results, render_katex, lorem   # noqa: E402

ROOT = cfg.ROOT
OUT_HTML = cfg.PAPER_DIR / "paper.html"
FIG_DIR = cfg.FIG_DIR


class Doc:
    """Collects the paper body in document order; numbers figures, tables and equations as they are added."""

    def __init__(self, res: Results):
        self.res, self.num = res, Numbering()
        self.parts: list[str] = []
        self.math: list[tuple[str, bool]] = []
        self._held: str | None = None            # a heading waiting to be kept with the next block

    # -- low-level
    def _text(self, s: str) -> str:
        s = self.res.fill(s)
        return re.sub(r"\\\((.+?)\\\)", lambda m: self._math(m.group(1), False), s)   # inline math \( ... \)

    def _math(self, tex: str, display: bool) -> str:
        self.math.append((tex, display))
        return f"@@MATH{len(self.math) - 1}@@"

    def _emit(self, block: str) -> None:
        self._flush_held()                # headings stay with the next block via CSS break-after: avoid
        self.parts.append(block)

    # -- structure
    def raw(self, s: str) -> None:
        self._emit(self._text(s))

    def h2(self, number: str, title: str, label: str | None = None) -> None:
        if label:
            self.num.section(label, number)
        anchor = f' id="sec-{label}"' if label else ""
        num = f'<span class="num">{number}</span>' if number else ""
        self._flush_held()
        self._held = f"<h2{anchor}>{num}{self._text(title)}</h2>"

    def h3(self, number: str, title: str, label: str | None = None) -> None:
        if label:
            self.num.section(label, number)
        anchor = f' id="sec-{label}"' if label else ""
        if self._held is not None and self._held.startswith("<h2"):
            self._held += f'\n<h3{anchor}><span class="num">{number}</span>{self._text(title)}</h3>'
        else:
            self._flush_held()
            self._held = f'<h3{anchor}><span class="num">{number}</span>{self._text(title)}</h3>'

    def _flush_held(self) -> None:
        if self._held is not None:
            self.parts.append(self._held)
            self._held = None

    def p(self, s: str) -> None:
        self._emit(f"<p>{self._text(s)}</p>")

    def placeholder(self, n_words: int, seed: int, paragraphs: int = 1) -> None:
        for k, para in enumerate(lorem(n_words, seed, paragraphs).split("\n")):
            self._emit(para)              # one block per paragraph, so a held heading binds only the first

    def ul(self, items: list[str], cls: str = "") -> None:
        c = f' class="{cls}"' if cls else ""
        self._emit(f"<ul{c}>" + "".join(f"<li>{self._text(i)}</li>" for i in items) + "</ul>")

    def rq_list(self, items: list[tuple[str, str]]) -> None:
        self._emit('<ol class="rq">' + "".join(f"<li><b>{k}</b>{self._text(v)}</li>" for k, v in items) + "</ol>")

    def eq(self, label: str, tex: str) -> None:
        n = self.num.new("eq", label)
        self._emit(f'<div class="eq" id="eq-{label}"><div class="body">{self._math(tex, True)}</div>'
                   f'<div class="no">({n})</div></div>')

    def fig(self, label: str, file: str, caption: str, half: bool = False) -> None:
        path = FIG_DIR / file
        if not path.exists():
            raise FileNotFoundError(f"figure missing: {path}")
        n = self.num.new("fig", label)
        cls = ' class="half"' if half else ""
        self._emit(f'<figure id="fig-{label}"{cls}><img src="../figures/{file}" alt="Figure {n}">'
                   f'<figcaption><span class="lab">Figure {n}.</span> {self._text(caption)}</figcaption></figure>')

    def tab(self, label: str, caption: str, header: list[str], rows: list[list[str]], num_cols=(), note: str = "") -> None:
        n = self.num.new("tab", label)
        def cell(tag, i, v):
            c = ' class="num"' if i in num_cols else ""
            return f"<{tag}{c}>{self._text(v)}</{tag}>"
        thead = "<tr>" + "".join(cell("th", i, h) for i, h in enumerate(header)) + "</tr>"
        tbody = "".join("<tr>" + "".join(cell("td", i, v) for i, v in enumerate(r)) + "</tr>" for r in rows)
        note_html = f'<div class="table-note">{self._text(note)}</div>' if note else ""
        self._emit(f'<div class="table-wrap" id="tab-{label}"><table><caption><span class="lab">Table {n}.</span> '
                   f"{self._text(caption)}</caption><thead>{thead}</thead><tbody>{tbody}</tbody></table>{note_html}</div>")

    def finding(self, s: str) -> None:
        self._emit(f'<div class="finding"><span class="label">Finding.</span>{self._text(s)}</div>')

    def references(self, refs: list[str]) -> None:
        self._flush_held()
        self.parts.append('<h2 id="sec-references">References</h2>')
        self.parts.append('<div class="references">' + "".join(f"<p>{self._text(r)}</p>" for r in refs) + "</div>")

    # -- output
    def render(self, front: str) -> str:
        self._flush_held()
        body = front + "\n" + "\n".join(self.parts)
        rendered = render_katex(self.math)
        body = re.sub(r"@@MATH(\d+)@@", lambda m: rendered[int(m.group(1))], body)
        return self.num.resolve(body)


def title_block(res: Results, abstract_html: str, keywords: list[str]) -> str:
    authors = cfg.team_names()
    return f"""<header class="title-block">
  <h1>{html_mod.escape(cfg.TITLE)}</h1>
  <div class="subtitle">{html_mod.escape(cfg.SUBTITLE)}</div>
  <div class="authors">{html_mod.escape(authors)}</div>
  <p class="meta">{html_mod.escape(cfg.PROJECT_LINE)}</p>
</header>
<section class="abstract"><p><span class="label">Abstract.</span> {abstract_html}</p></section>
<p class="keywords"><span class="label">Keywords:</span> {html_mod.escape("; ".join(keywords))}</p>"""


# Page body of A4 with the @page margins in assets/paper.css (20 mm top, 22 mm bottom, 20 mm sides), in CSS px.
PAGE_W_PX = 170 / 25.4 * 96
PAGE_H_PX = (297 - 20 - 22) / 25.4 * 96

FLOAT_PASS_JS = """
([H, minGap, lineH, bigGap]) => {
  const body = document.body;
  const isFloat = e => e.matches('figure, .table-wrap');
  const isHead = e => e.matches('h2, h3');
  const unbreakable = e => e.matches('figure, .table-wrap, .eq, .finding, header, section.abstract, h2, h3');
  // blocks that may be pulled ahead of a float: running text, display equations and h3 subsection headings
  const movable = e => (e.matches('p, ul, ol, .eq, h3') && !e.closest('.references'));
  const stop = e => e.matches('h2, figure, .table-wrap, .finding, .references');
  const moves = [];
  const layout = () => {
    const kids = [...body.children];
    const tops = kids.map(k => k.getBoundingClientRect().top + window.scrollY);
    const stride = i => (i + 1 < kids.length ? tops[i + 1] - tops[i] : kids[i].getBoundingClientRect().height);
    return {kids, stride};
  };
  for (let iter = 0; iter < 120; iter++) {
    const {kids, stride} = layout();
    let y = 0, changed = false;
    for (let i = 0; i < kids.length && !changed; i++) {
      const k = kids[i];
      let h = stride(i);
      if (!unbreakable(k)) { y += h; while (y > H) y -= H; continue; }
      const need = isHead(k) ? h + 3 * lineH : h;           // a heading needs room for three lines after it
      if (y + need <= H + 1) { y += h; continue; }
      const gap = H - y;
      if (isFloat(k) && gap > minGap) {
        let j = i + 1, acc = 0; let mv = [];
        while (j < kids.length && movable(kids[j]) && !stop(kids[j]) && acc < gap) {
          mv.push(kids[j]); acc += stride(j); j++;
        }
        if (!mv.length && gap > bigGap) {
          // last resort: also move the subsection's Finding box and the next subsection's opening (never past an
          // h2 or another exhibit); the exhibit then floats to the top of the next page
          j = i + 1; acc = 0;
          const tier2 = e => movable(e) || e.matches('.finding');
          while (j < kids.length && tier2(kids[j]) && !kids[j].matches('h2, figure, .table-wrap, .references') && acc < gap) {
            mv.push(kids[j]); acc += stride(j); j++;
          }
          if (acc > H - y + 1) mv = [];          // only if the moved blocks fit in the gap themselves
        }
        // keep a lead-in paragraph with the display equation right after it: move both or neither
        if (mv.length && kids[i + 1 + mv.length] && kids[i + 1 + mv.length].matches('.eq')) mv.pop();
        while (mv.length && isHead(mv[mv.length - 1])) mv.pop();   // never leave a heading in front of the float
        if (mv.length) { mv.forEach(m => body.insertBefore(m, k)); moves.push(k.id); changed = true; break; }
        // otherwise, if the very next block is an exhibit of the other kind (figure <-> table) that fits the gap,
        // swap them; two figures or two tables are never swapped, so numbering stays in order
        const nx = kids[j];
        if (nx && isFloat(nx) && nx.tagName !== k.tagName && stride(j) <= gap) {
          body.insertBefore(nx, k); moves.push(nx.id + ' before ' + k.id); changed = true; break;
        }
      }
      y = h; while (y > H) y -= H;
    }
    if (!changed) break;
  }
  // report the simulated page-bottom gaps (px) for the build log
  const {kids, stride} = layout();
  let y = 0, page = 1; const gaps = [];
  for (let i = 0; i < kids.length; i++) {
    const k = kids[i], h = stride(i);
    if (!unbreakable(k)) { y += h; while (y > H) { y -= H; page++; } continue; }
    const need = isHead(k) ? h + 3 * lineH : h;
    if (y + need > H + 1) { gaps.push([page, Math.round(H - y), k.id || k.tagName]); page++; y = 0; }
    y += h;
  }
  return {moves, gaps};
}
"""


def float_pass(html_path: Path) -> list[str]:
    """Simulate print pagination at the exact text width and move text ahead of figures/tables that would leave a
    large gap at the bottom of a page (like LaTeX floats). Text never crosses a heading or a Finding box, so each
    exhibit stays in its own subsection, after its first mention."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": round(PAGE_W_PX), "height": 1000})
        page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
        page.emulate_media(media="print")
        out = page.evaluate(FLOAT_PASS_JS, [PAGE_H_PX, 70, 11 * 1.3 * 96 / 72, 0.15 * PAGE_H_PX])
        moves = out["moves"]
        big = [g for g in out["gaps"] if g[1] > 0.12 * PAGE_H_PX]
        for pg_no, gap_px, nxt in big:
            print(f"  gap at the bottom of page {pg_no}: {gap_px / PAGE_H_PX:.0%} of the page (next block: {nxt})")
        html = "<!DOCTYPE html>\n" + page.evaluate("document.documentElement.outerHTML")
        browser.close()
    html_path.write_text(html)
    return moves


def main() -> None:
    import paper_sections
    res = Results(cfg.RESULTS_JSON)
    doc = Doc(res)
    abstract, keywords = paper_sections.build(doc)
    front = title_block(res, doc._text(abstract), keywords)
    body = doc.render(front)
    page = f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<title>{html_mod.escape(cfg.TITLE)}: {html_mod.escape(cfg.SUBTITLE)}</title>
<link rel="stylesheet" href="../assets/katex/katex.min.css">
<link rel="stylesheet" href="../assets/paper.css">
</head>
<body>
{body}
</body>
</html>
"""
    if "{{" in page or "@@MATH" in page or re.search(r"\{[A-Za-z]\w*(:[^}]*)?\}|@[A-Z]@", page.split("<body>")[1]):
        raise RuntimeError("unfilled placeholder left in paper.html")
    OUT_HTML.write_text(page)
    moved = float_pass(OUT_HTML)
    print(f"Float pass: text moved ahead of {len(moved)} exhibit(s) to avoid page-bottom gaps: {', '.join(moved) or 'none'}")
    c = doc.num.count
    print(f"Wrote {OUT_HTML.relative_to(ROOT)}: {c['fig']} figures, {c['tab']} tables, {c['eq']} equations, "
          f"{len(res.used)} distinct JSON keys used")


if __name__ == "__main__":
    main()
