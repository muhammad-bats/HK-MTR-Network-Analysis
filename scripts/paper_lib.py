"""Helpers for build_paper.py: JSON placeholders, numbered figures/tables/equations, KaTeX, placeholder text.

Placeholders
    {{fares.elasticity_km}}                      plain value
    {{commute.mean_cbd_min|.1f}}                 with a format spec (any Python format spec, e.g. .1f, .0f, ,)
    {{burden_by_region[NT East & North].mean_cbd_min}}   [..] names a key that contains spaces, dots or slashes
    {{fares.premium_ci95_pct.xh.low}}            .low / .high name the two ends of a [low, high] interval
Lookups are by name only: a numeric index into a list raises. A missing key raises KeyError (the build fails).

Cross-references
    @fig:label  -> "Figure N"     @tab:label -> "Table N"     @eq:label -> "(N)"     @sec:label -> "Section N"
Numbers are assigned in document order when fig()/tab()/eq() are called; references are resolved at the end.
"""

from __future__ import annotations

import html
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_TOKEN = re.compile(r"\[([^\]]+)\]|([^.\[\]]+)")
_PLACEHOLDER = re.compile(r"\{\{\s*([^}|]+?)\s*(?:\|\s*([^}]+?)\s*)?\}\}")


# ---------------------------------------------------------------- JSON placeholders
class Results:
    def __init__(self, path: Path):
        self.path = path
        self.data = json.loads(path.read_text())
        self.used: set[str] = set()

    def get(self, key: str):
        node = self.data
        for m in _TOKEN.finditer(key):
            seg = m.group(1) if m.group(1) is not None else m.group(2)
            if isinstance(node, dict):
                if seg not in node:
                    raise KeyError(f"results_summary.json has no key '{seg}' in placeholder '{key}'")
                node = node[seg]
            elif isinstance(node, list) and len(node) == 2 and seg in ("low", "high"):
                node = node[0 if seg == "low" else 1]
            elif isinstance(node, list):
                raise KeyError(f"placeholder '{key}': positional lookup into a list is not allowed (use a named dict)")
            else:
                raise KeyError(f"placeholder '{key}': '{seg}' applied to a scalar")
        self.used.add(key)
        return node

    def fmt(self, key: str, spec: str | None = None) -> str:
        """Format a value. Extra specs: 'len' (length of a list/dict), 'word' / 'lenword' (a count 0–10 spelled out), 'sci' (a × 10^b, 1 decimal), 'abs'
        (absolute value; may be followed by a format, e.g. 'abs.1f'). Negative numbers get a typographic minus."""
        val = self.get(key)
        words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
        if spec in ("word", "lenword"):            # small counts spelled out in prose, still from the JSON
            n_val = len(val) if spec == "lenword" else val
            if not (isinstance(n_val, int) and 0 <= n_val <= 10):
                raise ValueError(f"placeholder '{key}|{spec}' needs an integer 0–10, got {n_val!r}")
            return words[n_val]
        if spec == "len":
            if not isinstance(val, (list, dict)):
                raise TypeError(f"placeholder '{key}|len' needs a list or dict")
            return str(len(val))
        if isinstance(val, (dict, list)):
            raise TypeError(f"placeholder '{key}' resolves to a {type(val).__name__}, not a value")
        if spec == "sci":
            mant, exp = f"{val:.1e}".split("e")
            return f"{mant} × 10<sup>{int(exp)}</sup>".replace("-", "\u2212")
        if spec and spec.startswith("abs"):
            val, spec = abs(val), spec[3:] or None
        out = format(val, spec) if spec else str(val)
        return out.replace("-", "\u2212") if isinstance(val, (int, float)) else out

    def fill(self, text: str) -> str:
        def repl(m):
            out = self.fmt(m.group(1), m.group(2))
            return out if (m.group(2) or "") == "sci" else html.escape(out, quote=False)
        return _PLACEHOLDER.sub(repl, text)


# ---------------------------------------------------------------- numbering + cross-references
class Numbering:
    KINDS = {"fig": "Figure", "tab": "Table", "eq": "", "sec": "Section"}

    def __init__(self):
        self.labels: dict[str, tuple[str, str]] = {}      # "fig:map" -> ("fig", "1")
        self.count = {"fig": 0, "tab": 0, "eq": 0}

    def new(self, kind: str, label: str) -> str:
        key = f"{kind}:{label}"
        if key in self.labels:
            raise ValueError(f"duplicate label {key}")
        self.count[kind] += 1
        self.labels[key] = (kind, str(self.count[kind]))
        return str(self.count[kind])

    def section(self, label: str, number: str) -> None:
        self.labels[f"sec:{label}"] = ("sec", number)

    def resolve(self, text: str) -> str:
        def repl(m):
            key = f"{m.group(1)}:{m.group(2)}"
            if key not in self.labels:
                raise KeyError(f"unresolved cross-reference @{key}")
            kind, num = self.labels[key]
            shown = f"Eq.&nbsp;{num}" if kind == "eq" else f"{self.KINDS[kind]}&nbsp;{num}"
            return f'<a class="xref" href="#{kind}-{m.group(2)}">{shown}</a>'
        return re.sub(r"@(fig|tab|eq|sec):([A-Za-z0-9_-]+)", repl, text)


# ---------------------------------------------------------------- KaTeX (rendered at build time, offline)
def render_katex(items: list[tuple[str, bool]], output: str = "html") -> list[str]:
    """Render [(tex, display), ...] with the bundled KaTeX inside headless Chromium (no network).
    output: 'html' (the paper PDF) or 'htmlAndMathml' (the website, so screen readers get MathML)."""
    if not items:
        return []
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content("<html><body></body></html>")
        page.add_script_tag(path=str(ROOT / "assets" / "katex" / "katex.min.js"))
        out = page.evaluate(
            """([items, output]) => items.map(([tex, disp]) =>
                 katex.renderToString(tex, {displayMode: disp, throwOnError: true, output, strict: 'warn'}))""",
            [[list(t) for t in items], output])
        browser.close()
    return out


# ---------------------------------------------------------------- placeholder text (P7a design proof only)
_LOREM = ("lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore et dolore "
          "magna aliqua enim ad minim veniam quis nostrud exercitation ullamco laboris nisi aliquip ex ea commodo "
          "consequat duis aute irure in reprehenderit voluptate velit esse cillum fugiat nulla pariatur excepteur sint "
          "occaecat cupidatat non proident sunt culpa qui officia deserunt mollit anim id est laborum").split()


def lorem(n_words: int, seed: int = 0, paragraphs: int = 1) -> str:
    """Deterministic placeholder text of about n_words words, split into paragraphs."""
    rng = random.Random(seed)
    per = max(1, n_words // paragraphs)
    out = []
    for _ in range(paragraphs):
        words, sent = [], []
        for i in range(per):
            w = rng.choice(_LOREM)
            sent.append(w)
            if len(sent) >= rng.randint(9, 18) or i == per - 1:
                s = " ".join(sent)
                words.append(s[0].upper() + s[1:] + ".")
                sent = []
        out.append(f'<p class="placeholder">{" ".join(words)}</p>')
    return "\n".join(out)
