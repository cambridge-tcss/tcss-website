"""Render content/documents/constitution.md to output/static/documents/constitution.pdf via Typst."""

import re
from pathlib import Path

import typst

DEFAULT_SOURCE = Path("content/documents/constitution.md")
DEFAULT_OUTPUT = Path("output/static/documents/TCSS constitution.pdf")
DOCUMENT_TITLE = "TCSS constitution"

TYPST_PREAMBLE = f"""#set document(title: "{DOCUMENT_TITLE}")
#set page(
  paper: "a4",
  margin: (top: 2.2cm, bottom: 2.4cm, left: 2.2cm, right: 2.2cm),
  numbering: "1",
  number-align: center,
)
#set text(
  font: ("Georgia", "Liberation Serif", "Times New Roman"),
  size: 10.5pt,
  lang: "en",
)
#set par(leading: 0.52em, spacing: 0.65em)
#set enum(spacing: 0.55em)
#set list(spacing: 0.45em)
#show heading.where(level: 2): it => block(
  above: 1.6em,
  below: 0.65em,
  sticky: true,
  text(size: 11pt, weight: "bold", it.body),
)
#show heading.where(level: 3): it => block(
  above: 1.2em,
  below: 0.5em,
  sticky: true,
  text(size: 10.5pt, weight: "bold", it.body),
)
"""

_FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---(?:\r?\n(.*))?$", re.DOTALL)
_INLINE_TOKEN_RE = re.compile(
    r"(\*\*[^*]+\*\*|__[^_]+__|\*[^*]+\*|(?<!\w)_[^_]+_(?!\w))"
)
_LABELED_SUBITEM_RE = re.compile(
    r"^(?:[ ]{2,}|\t+)[-*]\s+(\((?:[A-Za-z]|[ivxlcdmIVXLCDM]+|\d+)\))\s+(.*)$"
)
_NESTED_BULLET_RE = re.compile(r"^(?:[ ]{2,}|\t+)[-*]\s+(.*)$")
_TOP_BULLET_RE = re.compile(r"^[-*]\s+(.*)$")
_ORDERED_ITEM_RE = re.compile(r"^(\d+)\.\s+(.*)$")
_HEADING_RE = re.compile(r"^(#{1,3})\s+(.*)$")


def parse_frontmatter(md_text: str) -> tuple[str, str]:
    """Return (title, markdown_body) from a Markdown file with optional YAML frontmatter."""
    title = "Document A: Constitution"
    body = md_text

    match = _FRONTMATTER_RE.match(md_text)
    if match:
        frontmatter, raw_body = match.group(1), match.group(2) or ""
        body = raw_body.lstrip("\r\n")
        for line in frontmatter.splitlines():
            if line.strip().startswith("title:"):
                raw_title = line.split(":", 1)[1].strip()
                title = raw_title.strip("\"'")
                break

    return title, body


def _escape_typst_text(text: str) -> str:
    """Escape characters that have special meaning in Typst markup."""
    for ch in ("\\", "#", "$", "@", "<", ">", "*", "_", "[", "]"):
        text = text.replace(ch, f"\\{ch}")
    return text


def _convert_inline(text: str) -> str:
    """Convert inline Markdown (**bold**, __bold__, *italic*, _italic_) to Typst."""
    out: list[str] = []
    pos = 0
    for match in _INLINE_TOKEN_RE.finditer(text):
        if match.start() > pos:
            out.append(_escape_typst_text(text[pos : match.start()]))
        token = match.group(0)
        if token.startswith(("**", "__")):
            out.append(f"*{_escape_typst_text(token[2:-2])}*")
        else:
            out.append(f"_{_escape_typst_text(token[1:-1])}_")
        pos = match.end()
    if pos < len(text):
        out.append(_escape_typst_text(text[pos:]))
    return "".join(out)


def markdown_to_typst_document(md_text: str) -> str:
    """Convert constitution Markdown (with optional frontmatter) into a Typst document."""
    title, body = parse_frontmatter(md_text)
    lines = body.splitlines()
    typst_lines: list[str] = [
        TYPST_PREAMBLE,
        f"#text(size: 20pt)[{_escape_typst_text(title)}]",
        "#v(6pt)",
        "",
    ]

    for line in lines:
        hard_break = line.endswith("  ") or line.endswith("\\")
        stripped = line[:-1].rstrip() if line.endswith("\\") else line.rstrip()

        if not stripped:
            typst_lines.append("")
            continue

        heading_match = _HEADING_RE.match(stripped)
        if heading_match:
            level = max(2, len(heading_match.group(1)))
            heading_text = heading_match.group(2).strip()
            typst_lines.append(f"{'=' * level} {_convert_inline(heading_text)}")
            continue

        labeled_match = _LABELED_SUBITEM_RE.match(stripped)
        if labeled_match:
            label = _escape_typst_text(labeled_match.group(1))
            content = _convert_inline(labeled_match.group(2))
            typst_lines.append(
                "    #block(inset: (left: 1.2em), above: 0.35em, below: 0.35em, "
                f"grid(columns: (1.9em, 1fr), [{label}], [{content}]))"
            )
            continue

        nested_bullet_match = _NESTED_BULLET_RE.match(stripped)
        if nested_bullet_match:
            content = _convert_inline(nested_bullet_match.group(1))
            typst_lines.append(f"    - {content}")
            continue

        top_bullet_match = _TOP_BULLET_RE.match(stripped)
        if top_bullet_match:
            content = _convert_inline(top_bullet_match.group(1))
            typst_lines.append(f"- {content}")
            continue

        ordered_match = _ORDERED_ITEM_RE.match(stripped)
        if ordered_match:
            num, content = ordered_match.group(1), ordered_match.group(2)
            suffix = " \\" if hard_break else ""
            typst_lines.append(f"{num}. {_convert_inline(content)}{suffix}")
            continue

        # Continuation line inside a list item or plain paragraph
        indent = "   " if line.startswith("   ") else ""
        suffix = " \\" if hard_break else ""
        typst_lines.append(f"{indent}{_convert_inline(stripped.lstrip())}{suffix}")

    return "\n".join(typst_lines) + "\n"


def build_pdf(source: Path = DEFAULT_SOURCE, destination: Path = DEFAULT_OUTPUT) -> None:
    """Render the constitution Markdown file to a PDF at destination using Typst."""
    md_text = source.read_text(encoding="utf-8")
    typst_source = markdown_to_typst_document(md_text)
    destination.parent.mkdir(parents=True, exist_ok=True)
    typst.compile(typst_source.encode("utf-8"), output=str(destination))


if __name__ == "__main__":
    build_pdf()
