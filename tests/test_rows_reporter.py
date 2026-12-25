import unittest
from io import StringIO
from unittest.mock import patch

from xlstognc.reporter.rowsReporter import rowsReporter


class RowsReporterTest(unittest.TestCase):
    def test_print_report_aligns_row_numbers(self) -> None:
        reporter = rowsReporter()
        reporter.addRow(12000, "Skipped", "later row")
        reporter.addRow(1, "Imported", "first row")
        output = StringIO()

        with patch("sys.stdout", output):
            reporter.printReport()

        self.assertEqual(
            output.getvalue(),
            "    1: Imported ✅ first row\n"
            "12000: Skipped  🔵 later row\n",
        )


if __name__ == "__main__":
    unittest.main()
