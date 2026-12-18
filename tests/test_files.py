import csv
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from portal.services.files import RV_COLUMNS, TRAMA_COLUMNS, is_safe_member, read_delimited


class FileServiceTests(SimpleTestCase):
    def test_archive_member_safety(self):
        self.assertTrue(is_safe_member("folder/file.csv"))
        self.assertFalse(is_safe_member("../file.csv"))
        self.assertFalse(is_safe_member("C:/temp/file.csv"))
        self.assertFalse(is_safe_member("/etc/passwd"))

    def test_reads_utf8_bom_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rv.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(RV_COLUMNS)
                writer.writerow(["x"] * 12)
            parsed = read_delimited(path)
            self.assertEqual(parsed.headers, RV_COLUMNS)
            self.assertEqual(parsed.encoding, "utf-8-sig")
            self.assertEqual(parsed.row_widths, (12, 12))

    def test_verified_schema_sizes(self):
        self.assertEqual(len(RV_COLUMNS), 12)
        self.assertEqual(len(TRAMA_COLUMNS), 32)
