import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from gtin_check.cli import CSVInputError, audit_csv
from gtin_check.core import check_digit, inspect_code

ROOT = Path(__file__).resolve().parent.parent


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "gtin_check", *arguments],
                          cwd=ROOT, capture_output=True, encoding="utf-8")


class TestCheckDigit(unittest.TestCase):
    def test_known_synthetic_gtin8(self):
        self.assertEqual(check_digit("1234567"), "0")
        self.assertEqual(inspect_code("12345670").gtin14, "00000012345670")

    def test_synthetic_gtin12(self):
        self.assertEqual(check_digit("00000000001"), "7")
        self.assertEqual(inspect_code("000000000017").gtin14, "00000000000017")

    def test_synthetic_gtin13(self):
        self.assertEqual(check_digit("000000000002"), "4")
        self.assertEqual(inspect_code("0000000000024").gtin14, "00000000000024")

    def test_synthetic_gtin14(self):
        self.assertEqual(check_digit("0000000000003"), "1")
        self.assertEqual(inspect_code("00000000000031").status, "valid")

    def test_zero_body_checksum(self):
        # Structural validity is deliberately not a number-allocation guarantee.
        self.assertEqual(check_digit("0000000"), "0")
        self.assertEqual(inspect_code("00000000").status, "valid")

    def test_invalid_check_digit(self):
        result = inspect_code("12345671")
        self.assertEqual(result.status, "invalid")
        self.assertEqual(result.expected_digit, "0")
        self.assertEqual(result.gtin14, "")

    def test_reject_nondigits_and_length(self):
        for raw in ("１２３４５６７０", "12 345670", "1e10", " 12345670", ""):
            self.assertEqual(inspect_code(raw).issue, "non_ascii_digits")
        self.assertEqual(inspect_code("1234567").issue, "unsupported_length")
        with self.assertRaises(ValueError):
            check_digit("1234")
        with self.assertRaises(ValueError):
            check_digit("1234x67")


class TestAudit(unittest.TestCase):
    def test_canonical_duplicate_all_representations(self):
        rows = audit_csv(io.StringIO(
            "gtin\n12345670\n000012345670\n0000012345670\n00000012345670\n"))
        self.assertEqual([r["status"] for r in rows],
                         ["valid", "duplicate", "duplicate", "duplicate"])
        self.assertEqual([r["first_line"] for r in rows[1:]], [2, 2, 2])

    def test_invalid_never_echoes_input(self):
        rows = audit_csv(io.StringIO("gtin,comment\n=example,unrelated_text\n"))
        self.assertEqual(rows[0]["status"], "invalid")
        self.assertNotIn("example", str(rows))
        self.assertNotIn("unrelated_text", str(rows))

    def test_custom_column_multiline(self):
        rows = audit_csv(io.StringIO('note,barcode\n"two\nlines",12345670\nother,12345670\n'),
                         "barcode")
        self.assertEqual([r["line"] for r in rows], [2, 4])
        self.assertEqual(rows[1]["first_line"], 2)

    def test_malformed_csv(self):
        for raw in ("gtin,gtin\n", "gtin,\n", "other\n", "",
                    "gtin,other\n12345670\n", 'gtin\n"unclosed',
                    "gtin\n\n"):
            with self.subTest(raw=raw), self.assertRaises(CSVInputError):
                audit_csv(io.StringIO(raw))

    def test_header_only(self):
        self.assertEqual(audit_csv(io.StringIO("gtin\n")), [])

    def test_invalid_not_booked_as_duplicate(self):
        rows = audit_csv(io.StringIO("gtin\n12345671\n12345671\n"))
        self.assertEqual([r["status"] for r in rows], ["invalid", "invalid"])


class TestCLI(unittest.TestCase):
    def test_check_status_and_json(self):
        result = run_cli("check", "12345670", "12345671")
        self.assertEqual(result.returncode, 1)
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([row["status"] for row in rows], ["valid", "invalid"])
        self.assertEqual(run_cli("check", "12345670").returncode, 0)

    def test_digit_cli(self):
        result = run_cli("digit", "00000000001")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "000000000017")
        self.assertEqual(run_cli("digit", "1234").returncode, 2)

    def test_bom_and_output_exclusivity(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "catalog.csv"
            report = Path(temp) / "audit.csv"
            contents = "gtin\n000000000017\n00000000000017\n"
            source.write_text(contents, encoding="utf-8-sig")
            result = run_cli("audit", str(source), "-o", str(report))
            self.assertEqual(result.returncode, 1)
            with report.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[1]["status"], "duplicate")
            self.assertEqual(rows[1]["gtin14"], "00000000000017")
            original = report.read_bytes()
            self.assertEqual(run_cli("audit", str(source), "-o", str(report)).returncode, 2)
            self.assertEqual(report.read_bytes(), original)
            self.assertEqual(run_cli("audit", str(source), "-o", str(source)).returncode, 2)
            self.assertEqual(source.read_text(encoding="utf-8-sig"), contents)

    def test_malformed_csv_no_output_created(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "catalog.csv"
            report = Path(temp) / "audit.csv"
            source.write_text("gtin,x\n12345670\n", encoding="utf-8")
            self.assertEqual(run_cli("audit", str(source), "-o", str(report)).returncode, 2)
            self.assertFalse(report.exists())

    def test_non_utf8_no_output_created(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "catalog.csv"
            report = Path(temp) / "audit.csv"
            source.write_bytes(b"gtin\n\xff")
            self.assertEqual(run_cli("audit", str(source), "-o", str(report)).returncode, 2)
            self.assertFalse(report.exists())

if __name__ == "__main__":
    unittest.main()
