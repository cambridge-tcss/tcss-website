import tempfile
import unittest
from pathlib import Path

import typst

from scripts.build_constitution_pdf import (
    DEFAULT_OUTPUT,
    build_pdf,
    markdown_to_typst_document,
    parse_frontmatter,
)


class TestConstitutionPdfBuilder(unittest.TestCase):
    def test_parse_frontmatter_extracts_title_and_body(self) -> None:
        raw = '---\ntitle: "Document A: Constitution"\n---\n## 1 Name\n\n1. Test\n'
        title, body = parse_frontmatter(raw)
        self.assertEqual(title, "Document A: Constitution")
        self.assertTrue(body.startswith("## 1 Name"))

    def test_parse_frontmatter_ignores_horizontal_rules_without_frontmatter(self) -> None:
        raw = "## 1 Name\n\n---\n\n1. Test\n"
        title, body = parse_frontmatter(raw)
        self.assertEqual(title, "Document A: Constitution")
        self.assertEqual(body, raw)

    def test_constitution_markdown_renders_expected_typst(self) -> None:
        sample_md = (
            '---\ntitle: "Document A: Constitution"\n---\n'
            "## 17 Dissolution\n\n"
            "1. The Committee (including _ex officio_ members):\n"
            "    - (a) may attend any meeting\n"
            "    - A President,\n\n"
            "1st Revision on 25 January 2014.\\\n"
            "Adopted at the AGM.\n"
        )
        typst_doc = markdown_to_typst_document(sample_md)
        self.assertEqual(DEFAULT_OUTPUT.name, "constitution.pdf")
        self.assertIn('#set document(title: "TCSS constitution")', typst_doc)
        self.assertIn("#text(size: 20pt)[Document A: Constitution]", typst_doc)
        self.assertIn("== 17 Dissolution", typst_doc)
        self.assertIn("_ex officio_", typst_doc)
        self.assertIn(
            "#block(inset: (left: 1.2em), above: 0.35em, below: 0.35em, grid(columns: (1.9em, 1fr), [(a)], [may attend any meeting",
            typst_doc,
        )
        self.assertIn("    - A President,", typst_doc)
        self.assertIn("1st Revision on 25 January 2014. \\", typst_doc)

    def test_labeled_subitems_support_varied_indents_markers_and_roman_uppercase(self) -> None:
        md = (
            "1. Parent:\n"
            "  - (A) two spaces\n"
            "   * (IV) three spaces and asterisk\n"
            "\t- (12) tab indent\n"
            "    - (Optional) full word stays a bullet\n"
        )
        typst_doc = markdown_to_typst_document(md)
        self.assertIn("grid(columns: (1.9em, 1fr), [(A)], [two spaces])", typst_doc)
        self.assertIn(
            "grid(columns: (1.9em, 1fr), [(IV)], [three spaces and asterisk])", typst_doc
        )
        self.assertIn("grid(columns: (1.9em, 1fr), [(12)], [tab indent])", typst_doc)
        self.assertIn("    - (Optional) full word stays a bullet", typst_doc)

    def test_escapes_typst_brackets_and_special_chars_and_compiles(self) -> None:
        md = (
            "## 1 Special [Brackets] & #Symbols\n\n"
            "1. See [Section 2] for $100 @home and _italic_ or **bold**.\n"
            "2. Line one\\\n"
            "   Line two\n"
        )
        typst_doc = markdown_to_typst_document(md)
        self.assertIn("== 1 Special \\[Brackets\\] & \\#Symbols", typst_doc)
        self.assertIn("\\[Section 2\\] for \\$100 \\@home and _italic_ or *bold*.", typst_doc)
        self.assertIn("2. Line one \\", typst_doc)

        with tempfile.TemporaryDirectory() as tmpdir:
            md_path = Path(tmpdir) / "special.md"
            out_pdf = Path(tmpdir) / "special.pdf"
            md_path.write_text(md, encoding="utf-8")
            build_pdf(md_path, out_pdf)
            self.assertTrue(out_pdf.exists())
            self.assertTrue(out_pdf.read_bytes().startswith(b"%PDF-"))

    def test_adversarial_markdown_and_typst_edge_cases_compile(self) -> None:
        md = (
            '---\ntitle: "Constitution: [Draft] & #2"\n---\n'
            "#### 4th Level Heading\n\n"
            "> Quoted clause with // slash and `unbalanced backtick\n\n"
            "---\n\n"
            "1. Visit [TCSS](https://tcss.soc.srcf.net/path_(1)) or <https://example.com>.\n"
            "    - (a) Check https://example.com//foo and /* comment */ and `code`.\n"
            "    - (b) Math 2 * 3 * 4, foo_bar_baz, ***bold italic***, **a _b_**, *x ***y*** z*.\n"
            "    - (c) Stray delimiters [unclosed ]unopened `tick ~tilde =eq +plus \\*esc\\* <tag>.\n"
            "    1. Nested ordered item\n\n"
            "= Leading equals\n"
            "/ Term: not a Typst term list\n"
            "Line one<br>Line two\n\n"
            "```\n#raw(block)\n```\n"
        )
        typst_doc = markdown_to_typst_document(md)
        self.assertIn('#link("https://tcss.soc.srcf.net/path_(1)")[TCSS]', typst_doc)
        self.assertIn('#link("https://example.com")[https:\\/\\/example.com]', typst_doc)
        self.assertIn("2 \\* 3 \\* 4", typst_doc)
        self.assertIn("foo\\_bar\\_baz", typst_doc)
        self.assertIn("*_bold italic_*", typst_doc)
        self.assertIn("*a _b_*", typst_doc)
        self.assertIn("Line one#linebreak()Line two", typst_doc)

        with tempfile.TemporaryDirectory() as tmpdir:
            md_path = Path(tmpdir) / "adversarial.md"
            out_pdf = Path(tmpdir) / "adversarial.pdf"
            md_path.write_text(md, encoding="utf-8")
            build_pdf(md_path, out_pdf)
            self.assertTrue(out_pdf.exists())
            self.assertTrue(out_pdf.read_bytes().startswith(b"%PDF-"))

    def test_build_pdf_produces_valid_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_pdf = Path(tmpdir) / "constitution.pdf"
            build_pdf(Path("content/documents/constitution.md"), out_pdf)
            self.assertTrue(out_pdf.exists())
            data = out_pdf.read_bytes()
            self.assertTrue(data.startswith(b"%PDF-"))
            self.assertGreater(len(data), 10_000)

    def test_constitution_compiles_with_embedded_fonts_without_warnings(self) -> None:
        md_text = Path("content/documents/constitution.md").read_text(encoding="utf-8")
        typst_doc = markdown_to_typst_document(md_text)
        self.assertIn('font: "Libertinus Serif"', typst_doc)
        pdf_bytes, warnings = typst.compile_with_warnings(
            typst_doc.encode("utf-8"),
            ignore_system_fonts=True,
        )
        self.assertEqual(warnings, [])
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))


if __name__ == "__main__":
    unittest.main()
