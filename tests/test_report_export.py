import os
import tempfile
import unittest
from src.report_export import export_xlsx, export_pdf


class ReportExportTests(unittest.TestCase):
    def test_xlsx_export_creates_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'report.xlsx')
            export_xlsx(path, 'Test Report', ['A', 'B'], [['1', '2']])
            self.assertTrue(os.path.isfile(path))
            self.assertGreater(os.path.getsize(path), 0)

    def test_pdf_export_creates_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'report.pdf')
            export_pdf(path, 'Test Report', ['A', 'B'], [['1', '2']])
            self.assertTrue(os.path.isfile(path))
            self.assertGreater(os.path.getsize(path), 0)


if __name__ == '__main__':
    unittest.main()
