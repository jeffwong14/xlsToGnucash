import sys
import unittest
from datetime import datetime, timedelta
from types import ModuleType
from unittest.mock import MagicMock, patch


class FakeDatePredicate:
    def __init__(self, comparison: str, date_match: str, date: datetime) -> None:
        self.comparison = comparison
        self.date_match = date_match
        self.date = date


class FakeQuery:
    results = []
    run_error = None
    instances = []

    def __init__(self) -> None:
        self.terms = []
        self.guid_matches = []
        self.destroyed = False
        self.run_calls = 0
        self.__class__.instances.append(self)

    def search_for(self, object_type: str) -> None:
        self.object_type = object_type

    def set_book(self, book) -> None:
        self.book = book

    def add_term(self, path: list[str], predicate, operator: str) -> None:
        self.terms.append((path, predicate, operator))

    def add_guid_match(self, path: list[str], guid, operator: str) -> None:
        self.guid_matches.append((path, guid, operator))

    def run(self) -> list:
        self.run_calls += 1
        if self.__class__.run_error:
            raise self.__class__.run_error
        return self.__class__.results

    def destroy(self) -> None:
        self.destroyed = True


class FakeSplitBinding:
    def __new__(cls, *args, instance=None, **kwargs):
        if instance is not None:
            return instance
        return super().__new__(cls)


gnucash_module = ModuleType("gnucash")
gnucash_module.Session = object
gnucash_module.Transaction = object
gnucash_module.Split = FakeSplitBinding
gnucash_module.Query = FakeQuery
gnucash_module.QOF_COMPARE_GTE = "gte"
gnucash_module.QOF_COMPARE_LTE = "lte"
gnucash_module.QOF_DATE_MATCH_NORMAL = "normal"
gnucash_module.QOF_QUERY_AND = "and"
gnucash_core_module = ModuleType("gnucash.gnucash_core")
gnucash_core_module.GncNumeric = object
gnucash_core_module.QueryDatePredicate = FakeDatePredicate

with patch.dict(
    sys.modules,
    {
        "gnucash": gnucash_module,
        "gnucash.gnucash_core": gnucash_core_module,
    },
):
    from xlstognc.gnucashWriter.GnucashTransactionWriter import GnuCashTransactionWriter
    from xlstognc.gnucashWriter.GnucashAssetBuyWriter import GnuCashAssetBuyWriter
    from xlstognc.gnucashWriter.GnucashWriter import GnuCashWriter


class FakeAccount:
    def __init__(self, name: str, *children: "FakeAccount") -> None:
        self.name = name
        self.children = children

    def GetName(self) -> str:
        return self.name

    def get_children(self) -> list["FakeAccount"]:
        return list(self.children)


class FakeCommodityTable:
    def __init__(self) -> None:
        self.lookups = []

    def lookup(self, commodity_type: str, currency: str) -> str:
        self.lookups.append((commodity_type, currency))
        return currency


class FakeBook:
    def __init__(self) -> None:
        self.table = FakeCommodityTable()

    def get_table(self) -> FakeCommodityTable:
        return self.table


class GnuCashTransactionWriterTest(unittest.TestCase):
    def setUp(self) -> None:
        FakeQuery.results = []
        FakeQuery.run_error = None
        FakeQuery.instances = []

    def test_missing_source_account_skips_transaction(self) -> None:
        session = MagicMock()
        with (
            patch.object(GnuCashWriter, "load", return_value=session) as load,
            patch.object(GnuCashWriter, "find_account", return_value=None),
        ):
            writer = GnuCashTransactionWriter(
                "book",
                {"account": "account"},
                MagicMock(),
                [datetime(2026, 1, 1)],
            )
            self.assertFalse(
                writer.do_transaction(
                    {
                        "date": datetime(2026, 1, 1),
                        "description": "description",
                        "amount": 1.0,
                        "asset": "transfer",
                    },
                    MagicMock(),
                )
            )
        load.assert_called_once_with("book")

    def test_sets_posted_date_with_gnucash_binding_method(self) -> None:
        posted_date = datetime(2026, 12, 16)
        transactions = []
        splits = []

        class FakeTransaction:
            def __init__(self, _book) -> None:
                self.posted_date = None
                transactions.append(self)

            def BeginEdit(self) -> None:
                pass

            def SetDescription(self, _description: str) -> None:
                pass

            def SetDatePostedSecs(self, date: datetime) -> None:
                self.posted_date = date

            def GetDate(self) -> datetime:
                return self.posted_date

            def SetCurrency(self, _currency) -> None:
                self.currency = _currency

            def CommitEdit(self) -> None:
                pass

        class FakeSplit:
            def __init__(self, _book) -> None:
                self.parent = None
                splits.append(self)

            def SetParent(self, parent) -> None:
                self.parent = parent

            def SetAccount(self, _account) -> None:
                pass

            def SetValue(self, _value) -> None:
                pass

            def SetAmount(self, _amount) -> None:
                pass

        class FakeNumeric:
            def __init__(self, numerator: int, denominator: int) -> None:
                self.numerator = numerator
                self.denominator = denominator

            def neg(self):
                return self

            def to_double(self) -> float:
                return self.numerator / self.denominator

        class FakeAccountWithSplits:
            def GetSplitList(self) -> list:
                return []

            def GetName(self) -> str:
                return "RBC"

        class FakeMapping:
            def get(self, name: str) -> str:
                return name

        writer = object.__new__(GnuCashTransactionWriter)
        writer.book = FakeBook()
        writer.accountMapping = FakeMapping()
        writer.account_name = "account"
        writer.currency = "USD"
        writer._duplicate_index = set()
        writer.force = False
        account = FakeAccountWithSplits()
        writer.account = account
        transfer = FakeAccount("Dining")
        writer_globals = GnuCashTransactionWriter._add_transaction.__globals__
        with (
            patch.dict(
                writer_globals,
                {
                    "Transaction": FakeTransaction,
                    "Split": FakeSplit,
                    "GncNumeric": FakeNumeric,
                },
            ),
            patch.object(writer, "find_account", return_value=transfer),
            self.assertLogs(level="DEBUG") as logs,
        ):
            result = writer.do_transaction(
                {
                    "date": posted_date,
                    "description": "description",
                    "amount": 12.34,
                    "asset": "transfer",
                },
                MagicMock(),
            )

        self.assertTrue(result)
        self.assertTrue(
            any(
                "Transfer to accounts: transfer (Dining)" in message
                for message in logs.output
            )
        )
        self.assertTrue(
            any(
                "Adding transaction:" in message
                and "RBC, Dining" in message
                for message in logs.output
            )
        )
        self.assertEqual(transactions[0].posted_date, posted_date)
        self.assertEqual([split.parent for split in splits], [transactions[0]] * 2)
        self.assertEqual(transactions[0].currency, "USD")

    def test_skips_existing_transaction_with_same_account_date_and_amount(self) -> None:
        posted_date = datetime(2026, 12, 16)
        transactions = []

        class FakeExistingTransaction:
            def GetDate(self) -> int:
                return int(posted_date.timestamp())

        class FakeTransaction:
            def __init__(self, _book) -> None:
                transactions.append(self)

        class FakeSplit:
            def GetParent(self) -> FakeExistingTransaction:
                return FakeExistingTransaction()

            def GetAmount(self):
                return FakeNumeric(115, 100)

        class FakeNumeric:
            def __init__(self, numerator: int, denominator: int) -> None:
                self.numerator = numerator
                self.denominator = denominator

            def to_double(self) -> float:
                return self.numerator / self.denominator

        class FakeAccountWithSplits:
            def GetGUID(self) -> str:
                return "account-guid"

            def GetName(self) -> str:
                return "RBC"

        class FakeMapping:
            def get(self, name: str) -> str:
                return name

        writer = object.__new__(GnuCashTransactionWriter)
        writer.book = FakeBook()
        writer.accountMapping = FakeMapping()
        writer.account_name = "account"
        writer.currency = object()
        writer.account = FakeAccountWithSplits()
        writer._duplicate_index = set()
        writer.force = False
        FakeQuery.results = [FakeSplit()]
        writer.set_import_date_range([posted_date])
        writer_globals = GnuCashTransactionWriter._add_transaction.__globals__
        with (
            patch.dict(
                writer_globals,
                {
                    "Transaction": FakeTransaction,
                    "GncNumeric": FakeNumeric,
                },
            ),
            patch.object(
                writer,
                "find_account",
                return_value=FakeAccount("Dining"),
            ),
        ):
            result = writer.do_transaction(
                {
                    "date": posted_date,
                    "description": "description",
                    "amount": 1.15,
                    "asset": "transfer",
                },
                MagicMock(),
            )

        self.assertFalse(result)
        self.assertEqual(transactions, [])

    def test_force_imports_existing_transaction_with_same_account_date_and_amount(
        self,
    ) -> None:
        posted_date = datetime(2026, 12, 16)
        transaction = MagicMock()
        split_factory = MagicMock(side_effect=[MagicMock(), MagicMock()])
        numeric_factory = MagicMock()

        class FakeMapping:
            def get(self, name: str) -> str:
                return name

        writer = object.__new__(GnuCashTransactionWriter)
        writer.book = FakeBook()
        writer.accountMapping = FakeMapping()
        writer.account_name = "account"
        writer.currency = object()
        writer.account = FakeAccount("RBC")
        writer._duplicate_index = {(posted_date.date(), 115)}
        writer.force = True
        writer_globals = GnuCashTransactionWriter._add_transaction.__globals__
        transaction_factory = MagicMock(return_value=transaction)
        with (
            patch.dict(
                writer_globals,
                {
                    "Transaction": transaction_factory,
                    "Split": split_factory,
                    "GncNumeric": numeric_factory,
                },
            ),
            patch.object(
                writer,
                "find_account",
                return_value=FakeAccount("Dining"),
            ),
        ):
            result = writer.do_transaction(
                {
                    "date": posted_date,
                    "description": "description",
                    "amount": 1.15,
                    "asset": "transfer",
                },
                MagicMock(),
            )

        self.assertTrue(result)
        transaction_factory.assert_called_once_with(writer.book)
        transaction.CommitEdit.assert_called_once_with()
        self.assertEqual(split_factory.call_count, 2)

    def test_reuses_duplicate_index_and_adds_successful_transaction(self) -> None:
        posted_date = datetime(2026, 12, 16)
        transactions = []

        class FakeTransaction:
            def __init__(self, _book) -> None:
                transactions.append(self)

            def BeginEdit(self) -> None:
                pass

            def SetDescription(self, _description: str) -> None:
                pass

            def SetDatePostedSecs(self, _date: datetime) -> None:
                pass

            def SetCurrency(self, _currency) -> None:
                pass

            def CommitEdit(self) -> None:
                pass

        class FakeSplit:
            def __init__(self, _book) -> None:
                pass

            def SetParent(self, _parent) -> None:
                pass

            def SetAccount(self, _account) -> None:
                pass

            def SetValue(self, _value) -> None:
                pass

            def SetAmount(self, _amount) -> None:
                pass

        class FakeNumeric:
            def __init__(self, numerator: int, denominator: int) -> None:
                self.numerator = numerator
                self.denominator = denominator

            def neg(self):
                return self

        class FakeAccountWithSplits:
            def GetGUID(self) -> str:
                return "account-guid"

            def GetName(self) -> str:
                return "RBC"

        class FakeMapping:
            def get(self, name: str) -> str:
                return name

        writer = object.__new__(GnuCashTransactionWriter)
        writer.book = FakeBook()
        writer.accountMapping = FakeMapping()
        writer.account_name = "account"
        writer.currency = object()
        writer._duplicate_index = set()
        writer.force = False
        account = FakeAccountWithSplits()
        writer.account = account
        writer.set_import_date_range([posted_date])
        transfer = FakeAccount("Dining")
        writer_globals = GnuCashTransactionWriter._add_transaction.__globals__
        with (
            patch.dict(
                writer_globals,
                {
                    "Transaction": FakeTransaction,
                    "Split": FakeSplit,
                    "GncNumeric": FakeNumeric,
                },
            ),
            patch.object(
                writer,
                "find_account",
                return_value=transfer,
            ),
        ):
            record = {
                "date": posted_date,
                "description": "description",
                "amount": 12.34,
                "asset": "transfer",
            }
            reporter = MagicMock()
            first_result = writer.do_transaction(record, reporter)
            duplicate_result = writer.do_transaction(record, reporter)

        self.assertTrue(first_result)
        self.assertFalse(duplicate_result)
        self.assertEqual(FakeQuery.instances[0].run_calls, 1)
        self.assertEqual(len(transactions), 1)




if __name__ == "__main__":
    unittest.main()
