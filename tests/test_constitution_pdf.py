import unittest
from pathlib import Path

from scripts.build_constitution_pdf import markdown_to_html_document, parse_frontmatter


class TestConstitutionPdfBuilder(unittest.TestCase):
    def test_parse_frontmatter_extracts_title_and_body(self) -> None:
        raw = '---\ntitle: "Document A: Constitution"\n---\n## 1 Name\n\n1. Test\n'
        title, body = parse_frontmatter(raw)
        self.assertEqual(title, "Document A: Constitution")
        self.assertTrue(body.startswith("## 1 Name"))

    def test_constitution_markdown_renders_expected_sections(self) -> None:
        md_path = Path("content/documents/constitution.md")
        html_doc = markdown_to_html_document(md_path.read_text(encoding="utf-8"))
        self.assertIn('<h1 class="doc-title">Document A: Constitution</h1>', html_doc)
        self.assertIn("<h2>17 Dissolution</h2>", html_doc)
        self.assertIn("7th Revision on 3 December 2026", html_doc)
        self.assertIn('<ul class="label-list">\n<li>(a) may attend any meeting', html_doc)
        self.assertIn("<ul>\n<li>A President,</li>", html_doc)
        self.assertIn("1st Revision on 25 January 2014.<br />", html_doc)


if __name__ == "__main__":
    unittest.main()
