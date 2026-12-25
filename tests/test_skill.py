import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pymupdf
from openpyxl import Workbook

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from extract_paper import extract_pdf
from quick_numeric_check import screen_repeated_numeric_rows
from verify_anchors import validate, valid_url, verify_code_anchor


class SkillTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.item = dict(id="P1", track="paper", title="Test", severity="Medium",
                         location="p1", claim_in_paper="4", measured_finding="3")

    def invoke(self, name, *args):
        return subprocess.run([sys.executable, "-B", str(SCRIPTS / name), *args],
                              capture_output=True).returncode

    def test_pdf_reuse(self):
        pdf = self.root / "paper.pdf"
        out = self.root / "audit"
        with pymupdf.open() as doc:
            pix = pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 96, 96), False)
            pix.clear_with(120)
            rect = pymupdf.Rect(0, 0, 96, 96)
            x = doc.new_page().insert_image(rect, pixmap=pix)
            doc.new_page().insert_image(rect, xref=x)
            doc.save(pdf)
        summary = extract_pdf(pdf, out, 1)
        self.assertEqual(summary["unrendered_pages"], 1)
        self.assertFalse(summary["references_detected"])
        self.assertEqual(self.invoke("quick_numeric_check.py", out), 0)
        data = json.loads((out / "quick_screen.json").read_text())
        self.assertEqual([p["page"] for p in data["reused_images"][0]["placements"]], [1, 2])
        with self.assertRaises(ValueError):
            extract_pdf(pdf, out)

    def test_pdf_separate_table_cells(self):
        pdf = self.root / "table.pdf"
        out = self.root / "audit"
        with pymupdf.open() as doc:
            page = doc.new_page()
            for i, value in enumerate(["1.1", "2.2", "3.3", "4.4"]):
                for y in (70, 100):
                    page.insert_text((50 + i * 80, y), value)
            doc.save(pdf)
        extract_pdf(pdf, out, 0)
        self.assertEqual(self.invoke("quick_numeric_check.py", out), 0)
        rows = json.loads((out / "quick_screen.json").read_text())["repeated_numeric_rows"]
        self.assertEqual([r["numeric_tuple"] for r in rows], [["1.1", "2.2", "3.3", "4.4"]])
        self.assertEqual(rows[0]["occurrences"], 2)

    def test_minus(self):
        pages = self.root / "pages.md"
        pages.write_text("1.1 2.2 3 4 −5\n1.1 2.2 3 4 5", encoding="utf8")
        self.assertEqual(screen_repeated_numeric_rows(pages), [])
        pages.write_text("1.1 2.2 3 4 −5\n1.1 2.2 3 4 -5", encoding="utf8")
        self.assertEqual(screen_repeated_numeric_rows(pages)[0]["numeric_tuple"][-1], "-5")

    def test_scientific_notation(self):
        pages = self.root / "pages.md"
        pages.write_text("")
        table = self.root / "table.csv"
        table.write_text("1.1,2.2,3,4,1e-3\n1.1,2.2,3,4,9e-4")
        self.assertEqual(screen_repeated_numeric_rows(pages, self.root), [])
        table.write_text("1e−3,2E+4,3,4\n1e-3,2E+4,3,4", encoding="utf8")
        rows = screen_repeated_numeric_rows(pages, self.root)
        self.assertEqual(rows[0]["numeric_tuple"], ["1e-3", "2E+4", "3", "4"])

    def test_csv_full_tuple(self):
        prefix = "1.1,2.2,3,4,5,6,7,8,9,10,"
        (self.root / "a.csv").write_text(prefix + "11\n" + prefix + "99\n")
        self.assertEqual(screen_repeated_numeric_rows(self.root / "pages.md", self.root), [])

    def test_xlsx(self):
        book = Workbook()
        for i in range(2):
            book.active.append([1.1, 2.2, 3, 4])
        book.save(self.root / "a.xlsx")
        self.assertEqual(screen_repeated_numeric_rows(self.root / "pages.md", self.root)[0]["occurrences"], 2)

    def test_ranges(self):
        p = self.root / "a.py"
        p.write_text("a\nb\n")
        for anchor in ["a.py:1-999", "a.py:0", "../a.py:1"]:
            self.assertEqual(verify_code_anchor(self.root, anchor)["status"], "INVALID_ANCHOR")
        p.write_text("a\n" * 30)
        self.assertTrue(verify_code_anchor(self.root, "a.py:1-30")["preview_truncated"])

    def test_schema(self):
        for data in [{}, {"issues":"bad"}, {"issues":[self.item, self.item]}]:
            with self.assertRaises(ValueError):
                validate(data)

    def test_rebuttal(self):
        reply = {"spot_check":"p1 average 3", "responses":[]}
        validate({"issues":[]}, reply)
        with self.assertRaises(ValueError):
            validate({"issues":[self.item]}, reply)

    def test_urls(self):
        self.assertTrue(valid_url("https://doi.org/10.1234/test"))
        for url in ["https:///", "https://[]", None, "https://example.org:bad"]:
            self.assertFalse(valid_url(url))

    def test_exit_codes(self):
        path = self.root / "input.json"
        for payload, expected in [("bad", 2), ([], 0), ([dict(self.item, track="code")], 1),
                                  ([dict(self.item, track="citations", evidence_urls=[])], 1)]:
            path.write_text(json.dumps({"issues":payload}))
            self.assertEqual(self.invoke("verify_anchors.py", path), expected)


if __name__ == "__main__":
    unittest.main()
