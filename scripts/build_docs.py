"""Render STORY.md and SQL.md as styled HTML pages for the site.

A browser will download or show raw Markdown, so the portfolio links must point at
HTML. This is a deliberately small converter for the subset those documents use.

Run:  python build_docs.py
Out:  case-study.html, sql.html
"""
from __future__ import annotations

import html
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent

LINK_MAP = {
    "SQL.md": "sql.html",
    "STORY.md": "case-study.html",
    "README.md": "index.html",
}

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <meta name="description" content="{description}">
  <link rel="stylesheet" href="assets/css/document.css">
</head>
<body>
  <header class="bar">
    <a href="index.html">← Unverified ground</a>
    <span>{kicker}</span>
  </header>
  <main>
{body}
  </main>
  <footer class="foot">
    <p><a href="index.html">Return to the map</a> · <a href="sql.html">Explore the SQL</a></p>
  </footer>
</body>
</html>
"""


def inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)

    def image(match: re.Match) -> str:
        alt, src = match.group(1), match.group(2)
        return f'<img src="{src}" alt="{alt}" loading="lazy">'

    def link(match: re.Match) -> str:
        label, href = match.group(1), match.group(2)
        href = LINK_MAP.get(href, href)
        target = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
        return f'<a href="{href}"{target}>{label}</a>'

    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", image, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)
    return text


def split_row(line: str) -> list[str]:
    line = line.strip().strip("|")
    return [cell.strip() for cell in line.split("|")]


def convert(markdown: str) -> str:
    lines = markdown.splitlines()
    out: list[str] = []
    i = 0
    paragraph: list[str] = []

    def flush() -> None:
        if paragraph:
            out.append("<p>" + inline(" ".join(paragraph)) + "</p>")
            paragraph.clear()

    while i < len(lines):
        line = lines[i]

        if line.startswith("```"):
            flush()
            i += 1
            code: list[str] = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            out.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>")
            i += 1
            continue

        if not line.strip():
            flush()
            i += 1
            continue

        heading = re.match(r"^(#{1,3})\s+(.*)$", line)
        if heading:
            flush()
            level = len(heading.group(1))
            out.append(f"<h{level}>{inline(heading.group(2))}</h{level}>")
            i += 1
            continue

        if line.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            flush()
            header = split_row(line)
            i += 2
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in header) + "</tr></thead><tbody>")
            for row in rows:
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>")
            out.append("</tbody></table>")
            continue

        bullet = re.match(r"^\s*[-*]\s+(.*)$", line)
        if bullet:
            flush()
            items = []
            while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append(re.match(r"^\s*[-*]\s+(.*)$", lines[i]).group(1))
                i += 1
            out.append("<ul>" + "".join(f"<li>{inline(item)}</li>" for item in items) + "</ul>")
            continue

        numbered = re.match(r"^\s*\d+\.\s+(.*)$", line)
        if numbered:
            flush()
            items = []
            while i < len(lines) and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(re.match(r"^\s*\d+\.\s+(.*)$", lines[i]).group(1))
                i += 1
            out.append("<ol>" + "".join(f"<li>{inline(item)}</li>" for item in items) + "</ol>")
            continue

        paragraph.append(line.strip())
        i += 1

    flush()
    return "\n".join(out)


def render(source: pathlib.Path, target: pathlib.Path, title: str, kicker: str, description: str) -> None:
    body = convert(source.read_text(encoding="utf-8-sig"))
    page = TEMPLATE.format(title=title, body=body, kicker=kicker,
                           description=description, source=source.name)
    target.write_text(page, encoding="utf-8")
    print(f"wrote {target.name} ({len(page):,} bytes)")


def main() -> None:
    render(ROOT / "content" / "case-study.md", ROOT / "docs" / "case-study.html",
           "Unverified ground — case study", "Case study",
           "A wheelchair-access study of curb transitions, sidewalk-grade evidence, and routes around Capitol Hill Station.")
    render(ROOT / "content" / "sql.md", ROOT / "docs" / "sql.html",
           "Unverified ground — the SQL layer", "SQL layer",
           "Schema, queries and checks behind the Capitol Hill wheelchair-access prototype.")


if __name__ == "__main__":
    main()
