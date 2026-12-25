import unittest
import sys
from datetime import datetime
from types import ModuleType
from unittest.mock import ANY, MagicMock, patch

from xlstognc.Main import main, parse_args


class ParseArgsTest(unittest.TestCase):
    def test_debug_flag_defaults_to_false(self) -> None:
        args = parse_args([
            "--filename", "transactions.xlsm",
            "--mapping-file", "config/xlsColumns.yml",
            "--account-mapping-file", "config/accountMapping.properties",
            "--gnucash-file", "transactions.gnucash",
        ])

        self.assertFalse(args.debug)
        self.assertFalse(args.force)

    def test_debug_flag_can_be_enabled(self) -> None:
        args = parse_args([
            "--filename", "transactions.xlsm",
            "--mapping-file", "config/xlsColumns.yml",
            "--account-mapping-file", "config/accountMapping.properties",
            "--gnucash-file", "transactions.gnucash",
            "--debug",
        ])

        self.assertTrue(args.debug)


class MainImportTest(unittest.TestCase):
    def test_initializes_writer_with_sheet_account_and_all_import_dates(self) -> None:
        dates = [datetime(2026, 1, 1), datetime(2026, 1, 2)]
        records = [
            {
                "date": date,
                "description": "description",
                "amount": 1.0,
                "account": "source",
                "transfer": "transfer",
                "currency": "USD",
            }
            for date in dates
        ]
        mapping = {"account": "source"}
        account_mapping = object()
        reader = MagicMock()
        reader.load.return_value.iterrows.return_value = enumerate(records)
        reader.normalize_row.side_effect = lambda row_number, row, reporter: row
        writer = MagicMock()
        writer_factory = MagicMock(return_value=writer)
        modules = {}
        for module_name, class_name, value in (
            (
                "xlstognc.xlsReader.SimpleTransferExcelReader",
                "SimpleTransferExcelReader",
                MagicMock(return_value=reader),
            ),
            ("xlstognc.gnucashWriter.GnucashTransactionWriter", "GnuCashTransactionWriter", writer_factory),
            ("xlstognc.ParseColumnMapping", "ParseColumnMapping", MagicMock(
                return_value=MagicMock(get_mapping=MagicMock(return_value=mapping))
            )),
            ("xlstognc.AccountMapping", "AccountMapping", MagicMock(return_value=account_mapping)),
        ):
            module = ModuleType(module_name)
            setattr(module, class_name, value)
            modules[module_name] = module

        with patch.dict(sys.modules, modules):
            main([
                "-f", "transactions.xlsx",
                "-m", "mapping.yml",
                "-a", "accounts.properties",
                "-g", "book.gnucash",
                "--force",
            ])

        book, passed_mapping, passed_account_mapping, import_dates = (
            writer_factory.call_args.args
        )
        self.assertEqual(
            (book, passed_mapping, passed_account_mapping),
            ("book.gnucash", mapping, account_mapping),
        )
        self.assertTrue(writer_factory.call_args.kwargs["force"])
        self.assertEqual(list(import_dates), dates)
        self.assertEqual(writer.do_transaction.call_count, 2)
        writer.do_transaction.assert_any_call(
            records[0],
            ANY,
        )
        writer.save.assert_called_once_with()
        writer.close.assert_called_once_with()

    def test_routes_asset_buy_mapping_to_asset_reader_and_writer(self) -> None:
        record = {
            "date": datetime(2026, 11, 25),
            "description": "Dividend - reinvestment",
            "quantity": 0.3848,
            "price": 23.96,
            "amount": 9.22,
            "asset": "Infrastructure ETF",
        }
        mapping = {"account": "cash", "columns": {"asset": "AssetAccount"}}
        reader = MagicMock()
        reader.load.return_value.iterrows.return_value = [(0, record)]
        reader.normalize_row.return_value = record
        reader_factory = MagicMock(return_value=reader)
        writer = MagicMock()
        writer_factory = MagicMock(return_value=writer)
        modules = {}
        for module_name, class_name, value in (
            (
                "xlstognc.xlsReader.AssetBuyExcelReader",
                "AssetBuyExcelReader",
                reader_factory,
            ),
            (
                "xlstognc.gnucashWriter.GnucashAssetBuyWriter",
                "GnuCashAssetBuyWriter",
                writer_factory,
            ),
            (
                "xlstognc.ParseColumnMapping",
                "ParseColumnMapping",
                MagicMock(
                    return_value=MagicMock(get_mapping=MagicMock(return_value=mapping))
                ),
            ),
            (
                "xlstognc.AccountMapping",
                "AccountMapping",
                MagicMock(return_value=object()),
            ),
        ):
            module = ModuleType(module_name)
            setattr(module, class_name, value)
            modules[module_name] = module

        with patch.dict(sys.modules, modules):
            main([
                "-f", "assets.xlsx",
                "-m", "mapping.yml",
                "-a", "accounts.properties",
                "-g", "book.gnucash",
            ])

        reader_factory.assert_called_once_with(
            mapping, "assets.xlsx", sheet="Sheet1"
        )
        writer.do_transaction.assert_called_once()
        call_record, call_reporter = writer.do_transaction.call_args.args
        self.assertIs(call_record, record)
        self.assertIsNotNone(call_reporter)
        writer.save.assert_called_once_with()
        writer.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
