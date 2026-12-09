"""Project metadata and repository paths, shared by every script.

The team is stored here once; the builders and the README team block read it from here.
"""

from pathlib import Path

TITLE = "Where Hong Kong’s Rail Network Breaks"
SUBTITLE = "Spectral Resilience, Fare Equity and the Northern Link"

# (family name, given name), in the agreed order
TEAM = [
    ("HASSAN", "Muhammad"),
    ("AHMED", "Jawad"),
    ("SHEIKH", "Ghulam Nabi"),
]

LEAD = 0                                         # index into TEAM: project lead and maintainer of this edition

COURSE = "AMA2233 Data Analytics and Visualization"
PROJECT_LINE = "Team course project, AMA2233 Data Analytics and Visualization, PolyU, November 2026"

# ---------------------------------------------------------------- public locations (README, CITATION.cff)
PAGES_URL = "https://muhammad-bats.github.io/HK-MTR-Network-Analysis/"
REPO_URL = "https://github.com/muhammad-bats/HK-MTR-Network-Analysis"
SITE_PAGES = {                                   # paths inside docs/ (written by scripts/build_site.py)
    "methods": "methods.html",
    "map": "map.html",
    "slides": "slides/",
    "paper": "paper.pdf",
}

# ---------------------------------------------------------------- repository layout
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"                 # official inputs (read-only)
PROCESSED_DIR = ROOT / "data" / "processed"     # written by scripts/prepare_data.py
RESULTS_JSON = ROOT / "results" / "results_summary.json"   # written by the notebook
FIG_DIR = ROOT / "figures"
PAPER_DIR = ROOT / "paper"
SLIDES_DIR = ROOT / "slides"
ASSETS_DIR = ROOT / "assets"
BUILD_DIR = ROOT / "build"                      # scratch (git-ignored): slide renders, animation frames
DOCS_ASSETS = ROOT / "docs" / "assets"          # README hero image (and later the website's assets)


def team_names(sep: str = " · ") -> str:
    """'HASSAN Muhammad · AHMED Jawad · SHEIKH Ghulam Nabi' in the agreed order."""
    return sep.join(f"{fam} {giv}" for fam, giv in TEAM)


def display_name(i: int) -> str:
    """Given name then family name in title case, e.g. 'Ghulam Nabi Sheikh'."""
    fam, giv = TEAM[i]
    return f"{giv} {fam.title()}"
