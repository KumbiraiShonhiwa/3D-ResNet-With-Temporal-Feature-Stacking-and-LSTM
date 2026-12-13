"""Render the project documentation set to styled HTML.

Markdown in ``docs/project/`` is the source of truth; ``docs/project/html/`` is
generated and must never be hand-edited. The visual language matches the
existing reports in ``docs/`` -- same palette, typography and sidebar -- so the
whole documentation estate reads as one set.

Usage::

    pip install -r docs/project/requirements-docs.txt
    python docs/project/build_html.py
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

try:
    import markdown
except ImportError:  # pragma: no cover - guidance, not logic
    sys.exit("markdown is not installed. Run:\n"
             "  pip install -r docs/project/requirements-docs.txt")

DOCS_DIR = Path(__file__).resolve().parent
OUT_DIR = DOCS_DIR / "html"

EXTENSIONS = ["tables", "fenced_code", "toc", "attr_list", "sane_lists", "md_in_html"]

# Documents in reading order. README is the index and is handled separately.
ORDER = [
    ("01-project-brief", "Project Brief", "Why and what"),
    ("02-business-requirements", "Business Requirements", "Why and what"),
    ("03-product-requirements", "Product Requirements", "Why and what"),
    ("04-scope-document", "Scope", "Why and what"),
    ("05-functional-specification", "Functional Specification", "Behaviour"),
    ("13-acceptance-criteria", "Acceptance Criteria", "Behaviour"),
    ("06-technical-specification", "Technical Specification", "How"),
    ("07-software-architecture", "Software Architecture", "How"),
    ("08-uiux-requirements", "UI/UX Requirements", "How"),
    ("09-api-integration-requirements", "API / Integration", "How"),
    ("10-database-requirements", "Database", "How"),
    ("11-security-requirements", "Security", "How"),
    ("12-testing-qa-requirements", "Testing and QA", "How"),
    ("14-project-plan", "Project Plan", "Delivery"),
    ("15-statement-of-work", "Statement of Work", "Delivery"),
    ("16-change-request-process", "Change Requests", "Delivery"),
    ("17-deployment-plan", "Deployment Plan", "Delivery"),
    ("18-handover-requirements", "Handover", "Delivery"),
]

STYLE = """
  :root {
    --ink: #0d0d0f; --paper: #f5f3ee; --rule: #c8c2b6;
    --accent: #1a3a5c; --accent2: #b5391a; --accent3: #2d6a4f;
    --muted: #6b6560; --highlight: #e8e2d5; --card: #fffefb;
    --mono: 'IBM Plex Mono', ui-monospace, monospace;
    --serif: 'Playfair Display', Georgia, serif;
    --sans: 'IBM Plex Sans', system-ui, sans-serif;
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --ink: #ece8e1; --paper: #15161a; --rule: #3a3d44;
      --accent: #7fa8cc; --accent2: #e0825f; --accent3: #74c69d;
      --muted: #9a958d; --highlight: #22242a; --card: #1b1d22;
    }
  }
  :root[data-theme="dark"] {
    --ink: #ece8e1; --paper: #15161a; --rule: #3a3d44;
    --accent: #7fa8cc; --accent2: #e0825f; --accent3: #74c69d;
    --muted: #9a958d; --highlight: #22242a; --card: #1b1d22;
  }
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  html { scroll-behavior: smooth; }
  body {
    background: var(--paper); color: var(--ink); font-family: var(--sans);
    font-size: 16px; line-height: 1.75; font-weight: 300;
  }
  .sidebar {
    position: fixed; top: 0; left: 0; width: 250px; height: 100vh;
    background: #16293f; color: #dde5ef; padding: 2rem 0;
    z-index: 100; overflow-y: auto;
  }
  .sidebar-brand {
    font-family: var(--mono); font-size: 0.68rem; letter-spacing: 0.14em;
    text-transform: uppercase; color: #7fa8cc; padding: 0 1.4rem 1.2rem;
    border-bottom: 1px solid rgba(255,255,255,0.12); margin-bottom: 1.2rem; line-height: 1.5;
  }
  .sidebar nav a {
    display: block; padding: 0.38rem 1.4rem; color: #c3d2e2;
    text-decoration: none; font-size: 0.82rem; border-left: 2px solid transparent;
  }
  .sidebar nav a:hover { background: rgba(255,255,255,0.07); color: #fff; }
  .sidebar nav a.active {
    border-left-color: #7fa8cc; background: rgba(127,168,204,0.14);
    color: #fff; font-weight: 500;
  }
  .nav-section {
    display: block; padding: 1rem 1.4rem 0.35rem; font-family: var(--mono);
    font-size: 0.62rem; letter-spacing: 0.16em; text-transform: uppercase; color: #6f8aa6;
  }
  .main { margin-left: 250px; padding: 3.5rem 4rem 6rem; max-width: 62rem; }
  .doc-meta {
    font-family: var(--mono); font-size: 0.68rem; letter-spacing: 0.1em;
    text-transform: uppercase; color: var(--muted); margin-bottom: 0.75rem;
  }
  h1 {
    font-family: var(--serif); font-size: 2.3rem; font-weight: 900;
    line-height: 1.15; margin: 0 0 1.5rem; color: var(--ink); letter-spacing: -0.01em;
  }
  h2 {
    font-family: var(--serif); font-size: 1.55rem; font-weight: 700;
    margin: 2.5rem 0 0.9rem; color: var(--accent);
    border-bottom: 1px solid var(--rule); padding-bottom: 0.4rem;
  }
  h3 { font-family: var(--serif); font-size: 1.18rem; font-weight: 700; margin: 1.8rem 0 0.6rem; color: var(--accent); }
  h4 { font-family: var(--sans); font-size: 1rem; font-weight: 600; margin: 1.3rem 0 0.4rem; }
  p { margin: 0 0 1rem; }
  ul, ol { margin: 0 0 1rem 1.4rem; }
  li { margin-bottom: 0.3rem; }
  a { color: var(--accent); text-decoration: underline; text-underline-offset: 2px; }
  strong { font-weight: 600; }
  code {
    font-family: var(--mono); font-size: 0.86em; background: var(--highlight);
    padding: 0.12em 0.36em; border-radius: 3px;
  }
  pre {
    background: #10233a; color: #dde8f2; padding: 1.1rem 1.3rem; border-radius: 4px;
    overflow-x: auto; margin: 0 0 1.2rem; font-size: 0.82rem; line-height: 1.6;
  }
  pre code { background: none; padding: 0; color: inherit; font-size: inherit; }
  table {
    border-collapse: collapse; width: 100%; margin: 0 0 1.4rem;
    font-size: 0.88rem; background: var(--card);
  }
  th, td { border: 1px solid var(--rule); padding: 0.5rem 0.7rem; text-align: left; vertical-align: top; }
  th { background: var(--highlight); font-weight: 600; font-family: var(--sans); }
  blockquote {
    border-left: 3px solid var(--accent2); background: var(--highlight);
    padding: 0.9rem 1.2rem; margin: 0 0 1.2rem; font-style: italic;
  }
  blockquote p:last-child { margin-bottom: 0; }
  hr { border: none; border-top: 1px solid var(--rule); margin: 2.5rem 0; }
  .generated-note {
    font-family: var(--mono); font-size: 0.68rem; color: var(--muted);
    border-top: 1px solid var(--rule); margin-top: 3.5rem; padding-top: 1rem;
  }
  @media (max-width: 900px) {
    .sidebar { display: none; }
    .main { margin-left: 0; padding: 2rem 16px 4rem; }
    h1 { font-size: 1.7rem; }
    table { display: block; overflow-x: auto; }
  }
  @media print { .sidebar { display: none; } .main { margin-left: 0; } }
"""

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;700;900&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">
<style>{style}</style>
</head>
<body>
<aside class="sidebar">
  <div class="sidebar-brand">Roadscene Analyser<br>Project Documentation</div>
  <nav>{nav}</nav>
</aside>
<main class="main">
{body}
<p class="generated-note">Generated from {source} by docs/project/build_html.py — do not edit this file. Markdown is the source of truth.</p>
</main>
</body>
</html>
"""


def build_nav(current: str) -> str:
    """Sidebar grouped by the section labels in ORDER."""
    parts = ['<a href="README.html"{}>Index</a>'.format(
        ' class="active"' if current == "README" else "")]
    seen_group = None
    for slug, label, group in ORDER:
        if group != seen_group:
            parts.append(f'<span class="nav-section">{group}</span>')
            seen_group = group
        number = slug.split("-", 1)[0]
        active = ' class="active"' if slug == current else ""
        parts.append(f'<a href="{slug}.html"{active}>{number}. {html.escape(label)}</a>')
    return "\n    ".join(parts)


def rewrite_links(body: str) -> str:
    """Fix relative links for the generated tree.

    Two adjustments:

    * Sibling document links ``x.md`` become ``x.html``, since the generated
      pages live beside each other in ``html/``.
    * Links escaping ``docs/project/`` gain one more ``../``. The HTML output
      sits a directory deeper than its source, so ``../../CLAUDE.md`` written
      in the Markdown would otherwise resolve to ``docs/CLAUDE.md``. These keep
      their ``.md`` extension: they point at repository files, which this HTML
      tree does not reproduce.
    """
    body = re.sub(r'href="(?!\.\.?/|[a-z]+:)([^"]+?)\.md(#[^"]*)?"',
                  lambda m: f'href="{m.group(1)}.html{m.group(2) or ""}"', body)
    return re.sub(r'href="\.\./', 'href="../../', body)


def title_of(md_text: str, fallback: str) -> str:
    match = re.search(r"^#\s+(.+)$", md_text, re.MULTILINE)
    return match.group(1).strip() if match else fallback


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    slugs = ["README"] + [slug for slug, _, _ in ORDER]

    missing = [s for s in slugs if not (DOCS_DIR / f"{s}.md").exists()]
    if missing:
        sys.exit("missing source documents: " + ", ".join(missing))

    converter = markdown.Markdown(extensions=EXTENSIONS)
    written = 0

    for slug in slugs:
        source = DOCS_DIR / f"{slug}.md"
        text = source.read_text(encoding="utf-8")

        converter.reset()
        body = rewrite_links(converter.convert(text))

        page = TEMPLATE.format(
            title=html.escape(title_of(text, slug)),
            style=STYLE,
            nav=build_nav(slug),
            body=body,
            source=source.name,
        )
        (OUT_DIR / f"{slug}.html").write_text(page, encoding="utf-8")
        written += 1

    print(f"wrote {written} files to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
