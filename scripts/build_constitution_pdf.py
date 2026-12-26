"""Render content/documents/constitution.md to output/static/documents/constitution.pdf via Typst."""

import re
from pathlib import Path

import typst
import yaml

DEFAULT_SOURCE = Path("content/documents/constitution.md")
DEFAULT_OUTPUT = Path("output/static/documents/constitution.pdf")
DOCUMENT_TITLE = "TCSS constitution"

TYPST_PREAMBLE = f"""#set document(title: "{DOCUMENT_TITLE}")
#set page(
  paper: "a4",
  margin: (top: 2.2cm, bottom: 2.4cm, left: 2.2cm, right: 2.2cm),
  numbering: "1",
  number-align: center,
)
#set text(
  // Libertinus Serif is embedded in the pinned typst wheel for deterministic pagination across macOS and ubuntu-latest.
  font: "Libertinus Serif",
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
#show heading.where(level: 4): it => block(
  above: 1em,
  below: 0.4em,
  sticky: true,
  text(size: 10.5pt, weight: "bold", style: "italic", it.body),
)
"""

_FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---(?:\r?\n(.*))?$", re.DOTALL)
_LABELED_SUBITEM_RE = re.compile(
    r"^(?:[ ]{2,}|\t+)[-*+]\s+(\((?:[A-Za-z]|[ivxlcdmIVXLCDM]+|\d+)\))\s+(.*)$"
)
_NESTED_BULLET_RE = re.compile(r"^(?:[ ]{2,}|\t+)[-*+]\s+(.*)$")
_TOP_BULLET_RE = re.compile(r"^[-*+]\s+(.*)$")
_ORDERED_ITEM_RE = re.compile(r"^(\s*)(\d+)\.\s+(.*)$")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_HR_RE = re.compile(r"^(?:[-*_]\s*){3,}$")
_BLOCKQUOTE_RE = re.compile(r"^>\s?(.*)$")
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
_BR_TAG_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_AUTOLINK_RE = re.compile(r"<((?:https?://|mailto:)[^<>\s]+)>", re.IGNORECASE)
_BACKTICK_RUN_RE = re.compile(r"`+")

_ASCII_PUNCTUATION = set("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
_TYPST_ESCAPE_CHARS = (
    "\\",
    "#",
    "$",
    "@",
    "<",
    ">",
    "*",
    "_",
    "[",
    "]",
    "/",
    "`",
    "~",
    "=",
    "+",
)
_ALLOWED_LINK_PREFIXES = ("http://", "https://", "mailto:", "/")
_MAX_INLINE_DEPTH = 6


def parse_frontmatter(md_text: str) -> tuple[str, str]:
    """Return (title, markdown_body) from a Markdown file with optional YAML frontmatter."""
    title = "Document A: Constitution"
    body = md_text

    match = _FRONTMATTER_RE.match(md_text)
    if match:
        frontmatter, raw_body = match.group(1), match.group(2) or ""
        body = raw_body.lstrip("\r\n")
        try:
            meta = yaml.safe_load(frontmatter)
        except yaml.YAMLError:
            meta = None
        if isinstance(meta, dict):
            raw_title = str(meta.get("title") or "").strip()
            if raw_title:
                title = raw_title

    return title, body


def _escape_typst_text(text: str) -> str:
    """Escape characters that have special meaning in Typst markup mode."""
    for ch in _TYPST_ESCAPE_CHARS:
        text = text.replace(ch, f"\\{ch}")
    return text


def _escape_typst_string(text: str) -> str:
    """Escape characters for a Typst double-quoted string literal."""
    return (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", " ")
        .replace("\n", " ")
    )


def _is_word_char(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def _is_escaped(text: str, index: int) -> bool:
    """Return True if text[index] is preceded by an odd number of backslashes."""
    backslashes = 0
    i = index - 1
    while i >= 0 and text[i] == "\\":
        backslashes += 1
        i -= 1
    return backslashes % 2 == 1


def _find_matching_delimiter(text: str, start: int, delim: str) -> int:
    """Find the closing index of an inline emphasis/strong delimiter, or -1."""
    dlen = len(delim)
    after_open = start + dlen
    if after_open >= len(text) or text[after_open].isspace():
        return -1
    if delim[0] == "_" and start > 0 and _is_word_char(text[start - 1]):
        return -1

    pos = after_open
    while pos <= len(text) - dlen:
        if text[pos : pos + dlen] == delim and not _is_escaped(text, pos):
            if pos > after_open and not text[pos - 1].isspace():
                if delim[0] == "_" and pos + dlen < len(text) and _is_word_char(text[pos + dlen]):
                    pos += 1
                    continue
                if delim in ("*", "_") and pos + dlen < len(text) and text[pos + dlen] == delim:
                    while pos < len(text) and text[pos] == delim:
                        pos += 1
                    continue
                return pos
        pos += 1
    return -1


def _parse_markdown_link(text: str, pos: int) -> tuple[str, str, int] | None:
    """Parse [label](url) at text[pos] if valid, returning (label, url, next_pos)."""
    if text[pos] != "[":
        return None

    i = pos + 1
    bracket_depth = 1
    while i < len(text) and bracket_depth > 0:
        if text[i] == "\\" and i + 1 < len(text):
            i += 2
            continue
        if text[i] == "[":
            bracket_depth += 1
        elif text[i] == "]":
            bracket_depth -= 1
            if bracket_depth == 0:
                break
        i += 1

    if bracket_depth != 0 or i + 1 >= len(text) or text[i + 1] != "(":
        return None

    label = text[pos + 1 : i]
    j = i + 2
    paren_depth = 1
    while j < len(text) and paren_depth > 0:
        if text[j] == "\\" and j + 1 < len(text):
            j += 2
            continue
        if text[j] == "(":
            paren_depth += 1
        elif text[j] == ")":
            paren_depth -= 1
            if paren_depth == 0:
                break
        j += 1

    if paren_depth != 0:
        return None

    raw_target = text[i + 2 : j].strip()
    if not raw_target:
        return None

    # Strip optional title (`url "title"`) and angle-bracket wrapping (`<url>`).
    url = raw_target
    if not raw_target.startswith("<"):
        url = raw_target.split(None, 1)[0]
    if url.startswith("<") and url.endswith(">"):
        url = url[1:-1].strip()

    if not url.lower().startswith(_ALLOWED_LINK_PREFIXES):
        return None

    return label, url, j + 1


def _convert_inline(text: str, depth: int = 0) -> str:
    """Convert inline Markdown to safe Typst markup."""
    if depth >= _MAX_INLINE_DEPTH:
        return _escape_typst_text(text)

    out: list[str] = []
    plain: list[str] = []
    pos = 0
    length = len(text)

    def flush_plain() -> None:
        if plain:
            out.append(_escape_typst_text("".join(plain)))
            plain.clear()

    while pos < length:
        ch = text[pos]

        # Backslash escape for Markdown punctuation
        if ch == "\\" and pos + 1 < length and text[pos + 1] in _ASCII_PUNCTUATION:
            flush_plain()
            out.append(_escape_typst_text(text[pos + 1]))
            pos += 2
            continue

        # Inline <br> tags emitted by rich-text editors
        if ch == "<":
            br_match = _BR_TAG_RE.match(text, pos)
            if br_match:
                flush_plain()
                out.append("#linebreak()")
                pos = br_match.end()
                continue

            autolink_match = _AUTOLINK_RE.match(text, pos)
            if autolink_match:
                flush_plain()
                url = autolink_match.group(1)
                out.append(f'#link("{_escape_typst_string(url)}")[{_escape_typst_text(url)}]')
                pos = autolink_match.end()
                continue

        # Inline code span (`...` or ``...``); unmatched backticks fall through safely
        if ch == "`":
            ticks = _BACKTICK_RUN_RE.match(text, pos).group(0)
            end_idx = text.find(ticks, pos + len(ticks))
            while end_idx != -1:
                after = end_idx + len(ticks)
                if after >= length or text[after] != "`":
                    break
                end_idx = text.find(ticks, after)
            if end_idx != -1:
                flush_plain()
                code_inner = text[pos + len(ticks) : end_idx]
                if len(code_inner) >= 2 and code_inner.startswith(" ") and code_inner.endswith(" ") and code_inner.strip():
                    code_inner = code_inner[1:-1]
                out.append(f'#raw("{_escape_typst_string(code_inner)}")')
                pos = end_idx + len(ticks)
                continue
            plain.append(ticks)
            pos += len(ticks)
            continue

        # Markdown link [label](url)
        if ch == "[":
            parsed_link = _parse_markdown_link(text, pos)
            if parsed_link is not None:
                label, url, next_pos = parsed_link
                flush_plain()
                rendered_label = _convert_inline(label, depth + 1)
                out.append(f'#link("{_escape_typst_string(url)}")[{rendered_label}]')
                pos = next_pos
                continue

        # Bold/italic delimiters (check longest match first)
        if ch in ("*", "_"):
            matched = False
            for delim, prefix, suffix in (
                (ch * 3, "*_", "_*"),
                (ch * 2, "*", "*"),
                (ch, "_", "_"),
            ):
                if text.startswith(delim, pos):
                    end_idx = _find_matching_delimiter(text, pos, delim)
                    if end_idx != -1:
                        flush_plain()
                        inner = _convert_inline(text[pos + len(delim) : end_idx], depth + 1)
                        out.append(f"{prefix}{inner}{suffix}")
                        pos = end_idx + len(delim)
                        matched = True
                        break
            if matched:
                continue

        plain.append(ch)
        pos += 1

    flush_plain()
    return "".join(out)


def _format_blockquote(quote_lines: list[str]) -> str:
    rendered = "#linebreak()".join(_convert_inline(line) for line in quote_lines)
    return (
        "#block(inset: (left: 1em), stroke: (left: 2pt + luma(180)), "
        f"above: 0.5em, below: 0.5em)[{rendered}]"
    )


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

    fence_marker: str | None = None
    code_lines: list[str] = []
    quote_lines: list[str] = []

    def flush_quote() -> None:
        if quote_lines:
            typst_lines.append(_format_blockquote(quote_lines))
            quote_lines.clear()

    for line in lines:
        if fence_marker is not None:
            stripped_fence = line.strip()
            if stripped_fence.startswith(fence_marker[0] * len(fence_marker)) and stripped_fence == fence_marker[0] * len(stripped_fence):
                raw_code = "\n".join(code_lines).replace("\\", "\\\\").replace('"', '\\"')
                typst_lines.append(f'#raw(block: true, "{raw_code}")')
                fence_marker = None
                code_lines.clear()
            else:
                code_lines.append(line)
            continue

        fence_match = _FENCE_RE.match(line)
        if fence_match:
            flush_quote()
            fence_marker = fence_match.group(1)
            continue

        hard_break = line.endswith("  ") or line.endswith("\\")
        stripped = line[:-1].rstrip() if line.endswith("\\") else line.rstrip()

        if not stripped:
            flush_quote()
            typst_lines.append("")
            continue

        quote_match = _BLOCKQUOTE_RE.match(stripped)
        if quote_match:
            quote_lines.append(quote_match.group(1))
            continue

        flush_quote()

        heading_match = _HEADING_RE.match(stripped)
        if heading_match:
            level = max(2, len(heading_match.group(1)))
            heading_text = heading_match.group(2).strip()
            typst_lines.append(f"{'=' * level} {_convert_inline(heading_text)}")
            continue

        if _HR_RE.match(stripped.strip()):
            typst_lines.append("#line(length: 100%, stroke: 0.5pt + luma(160))")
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
            raw_indent, num, content = ordered_match.group(1), ordered_match.group(2), ordered_match.group(3)
            indent = "    " if ("\t" in raw_indent or len(raw_indent) >= 2) else ""
            suffix = " \\" if hard_break else ""
            typst_lines.append(f"{indent}{num}. {_convert_inline(content)}{suffix}")
            continue

        # Continuation line inside a list item or plain paragraph
        indent = "   " if line.startswith("   ") else ""
        suffix = " \\" if hard_break else ""
        typst_lines.append(f"{indent}{_convert_inline(stripped.lstrip())}{suffix}")

    flush_quote()
    if fence_marker is not None and code_lines:
        raw_code = "\n".join(code_lines).replace("\\", "\\\\").replace('"', '\\"')
        typst_lines.append(f'#raw(block: true, "{raw_code}")')

    return "\n".join(typst_lines) + "\n"


def build_pdf(source: Path = DEFAULT_SOURCE, destination: Path = DEFAULT_OUTPUT) -> None:
    """Render the constitution Markdown file to a PDF at destination using Typst."""
    md_text = source.read_text(encoding="utf-8")
    typst_source = markdown_to_typst_document(md_text)
    destination.parent.mkdir(parents=True, exist_ok=True)
    typst.compile(
        typst_source.encode("utf-8"),
        output=str(destination),
        ignore_system_fonts=True,
    )


if __name__ == "__main__":
    build_pdf()
