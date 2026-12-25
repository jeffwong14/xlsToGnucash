import unittest
from datetime import datetime

import pandas as pd

from xlstognc.reporter.rowsReporter import rowsReporter
from xlstognc.xlsReader.AssetBuyExcelReader import AssetBuyExcelReader
from xlstognc.xlsReader.SimpleTransferExcelReader import SimpleTransferExcelReader


class ExcelReaderTest(unittest.TestCase):
    def test_normalizes_simple_transfer_rows(self):
        mapping = {
            "withHeader": True,
            "columns": {
                "date": "Date",
                "description": "Description",
                "amount": "Amount",
                "transfer": "TransferAccount",
                "import_flag": "Import",
            },
        }
        reader = SimpleTransferExcelReader(mapping, "transactions.xlsx")
        reporter = rowsReporter()

        normalized = reader.normalize_row(0, pd.Series({
            "Date": "2026-01-02",
            "Description": "Transfer",
            "Amount": 12.5,
            "TransferAccount": "Savings",
            "Import": "yes",
        }), reporter)

        self.assertEqual(normalized, {
            "date": datetime(2026, 1, 2),
            "description": "Transfer",
            "amount": 12.5,
            "asset": "Savings",
            "rowNum": 1,
        })
        self.assertEqual(reporter.rows, [])

    def test_import_flag_accepts_decimal_one(self):
        mapping = {
            "withHeader": True,
            "columns": {
                "date": "Date",
                "description": "Description",
                "amount": "Amount",
                "transfer": "TransferAccount",
                "import_flag": "Import",
            },
        }
        reader = SimpleTransferExcelReader(mapping, "transactions.xlsx")
        reporter = rowsReporter()
        row = pd.Series({
            "Date": "2026-01-02",
            "Description": "Transfer",
            "Amount": 12.5,
            "TransferAccount": "Savings",
            "Import": 1.0,
        })

        self.assertIsNotNone(reader.normalize_row(0, row, reporter))
        row["Import"] = "1.00"
        self.assertIsNotNone(reader.normalize_row(0, row, reporter))
        row["Import"] = 0.5
        self.assertIsNone(reader.normalize_row(0, row, reporter))
        self.assertEqual(len(reporter.rows), 1)
        self.assertEqual(reporter.rows[0].row, 1)
        self.assertEqual(reporter.rows[0].status, "skipped")
        self.assertEqual(reporter.rows[0].message, "import flag is false")

    def test_normalizes_asset_buy_rows_and_respects_import_flag(self):
        mapping = {
            "withHeader": True,
            "columns": {
                "date": "Date",
                "description": "Description",
                "quantity": "Quantity",
                "price": "Price",
                "amount": "Amount",
                "asset": "AssetAccount",
                "import_flag": "Import",
            },
        }
        reader = AssetBuyExcelReader(mapping, "transactions.xlsx")
        reporter = rowsReporter()
        row = pd.Series({
            "Date": "2026-01-02",
            "Description": "Buy shares",
            "Quantity": 2,
            "Price": 15.25,
            "Amount": 30.5,
            "AssetAccount": "Brokerage:Fund",
            "Import": "true",
        })

        normalized = reader.normalize_row(0, row, reporter)

        self.assertEqual(normalized, {
            "date": datetime(2026, 1, 2),
            "description": "Buy shares",
            "quantity": 2.0,
            "price": 15.25,
            "amount": 30.5,
            "asset": "Brokerage:Fund",
            "rowNum": 1,
        })
        row["Import"] = "no"
        self.assertIsNone(reader.normalize_row(1, row, reporter))
        self.assertEqual(len(reporter.rows), 1)
        self.assertEqual(reporter.rows[0].row, 2)
        self.assertEqual(reporter.rows[0].status, "skipped")
        self.assertEqual(reporter.rows[0].message, "import flag is false")


if __name__ == "__main__":
    unittest.main()
