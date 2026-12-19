"""Render content/documents/constitution.md to output/static/documents/constitution.pdf."""

import html
import re
from pathlib import Path

import markdown

DEFAULT_SOURCE = Path("content/documents/constitution.md")
DEFAULT_OUTPUT = Path("output/static/documents/constitution.pdf")

PDF_CSS = """
@page {
  size: A4;
  margin: 2.2cm 2.2cm 2.4cm 2.2cm;
  @bottom-center {
    content: counter(page);
    font-family: Georgia, "Liberation Serif", "Times New Roman", serif;
    font-size: 9.5pt;
    color: #444;
  }
}

body {
  font-family: Georgia, "Liberation Serif", "Times New Roman", serif;
  font-size: 10.5pt;
  line-height: 1.48;
  color: #111;
}

h1.doc-title {
  font-size: 20pt;
  font-weight: normal;
  margin: 0 0 14pt 0;
}

h2 {
  font-size: 11pt;
  font-weight: bold;
  margin: 12pt 0 4pt 0;
  page-break-after: avoid;
}

ol, ul {
  margin: 3pt 0 6pt 0;
  padding-left: 20pt;
}

li {
  margin: 2pt 0;
}

ul {
  list-style-type: disc;
  padding-left: 18pt;
}

ul.label-list {
  list-style-type: none;
  padding-left: 16pt;
}

p {
  margin: 4pt 0;
}
"""


def parse_frontmatter(md_text: str) -> tuple[str, str]:
    """Return (title, markdown_body) from a Markdown file with optional YAML frontmatter."""
    title = "Document A: Constitution"
    body = md_text

    if md_text.startswith("---"):
        parts = md_text.split("---", 2)
        if len(parts) == 3:
            frontmatter, body = parts[1], parts[2].lstrip("\r\n")
            for line in frontmatter.splitlines():
                if line.strip().startswith("title:"):
                    raw_title = line.split(":", 1)[1].strip()
                    title = raw_title.strip("\"'")
                    break

    return title, body


def _style_labeled_sublists(rendered_html: str) -> str:
    """Suppress bullets on sublists whose items already carry (a)/(i) labels."""
    return re.sub(
        r"<ul>(\s*<li>\([a-z0-9]+\)\s)",
        r'<ul class="label-list">\1',
        rendered_html,
    )


def markdown_to_html_document(md_text: str) -> str:
    """Convert constitution Markdown (with optional frontmatter) into a styled HTML document."""
    title, body = parse_frontmatter(md_text)
    rendered_body = _style_labeled_sublists(
        markdown.markdown(body, extensions=["sane_lists"])
    )
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        f"<title>{html.escape(title)}</title>\n"
        f"<style>{PDF_CSS}</style>\n"
        "</head>\n"
        "<body>\n"
        f'<h1 class="doc-title">{html.escape(title)}</h1>\n'
        f"{rendered_body}\n"
        "</body>\n"
        "</html>\n"
    )


def build_pdf(source: Path = DEFAULT_SOURCE, destination: Path = DEFAULT_OUTPUT) -> None:
    """Render the constitution Markdown file to a PDF at destination."""
    from weasyprint import HTML

    md_text = source.read_text(encoding="utf-8")
    html_doc = markdown_to_html_document(md_text)
    destination.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html_doc).write_pdf(str(destination))


if __name__ == "__main__":
    build_pdf()
