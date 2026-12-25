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


class FindAccountTest(unittest.TestCase):
    def setUp(self) -> None:
        self.health = FakeAccount("Canada Health Expenses")
        self.insurance = FakeAccount("Health Expenses", self.health)
        self.expenses = FakeAccount("Expenses", FakeAccount("Insurance", self.insurance))
        self.root = FakeAccount("Root", self.expenses)
        self.writer = object.__new__(GnuCashWriter)
        self.writer.root = self.root

    def test_find_account_by_full_path(self) -> None:
        self.assertIs(
            self.writer.find_account(
                "Expenses:Insurance:Health Expenses:Canada Health Expenses"
            ),
            self.health,
        )

    def test_find_account_by_leaf_name(self) -> None:
        self.assertIs(self.writer.find_account("Canada Health Expenses"), self.health)

    def test_missing_path_returns_none(self) -> None:
        self.assertIsNone(self.writer.find_account("Expenses:Insurance:Unknown"))


class GnuCashWriterTest(unittest.TestCase):
    def setUp(self) -> None:
        FakeQuery.results = []
        FakeQuery.run_error = None
        FakeQuery.instances = []

    def test_duplicate_index_uses_exact_import_date_range(self) -> None:
        import_start = datetime(2026, 1, 10)
        import_end = datetime(2026, 2, 20)

        class FakeTransaction:
            def __init__(self, posted_date: datetime) -> None:
                self.posted_date = posted_date

            def GetDate(self) -> int:
                return int(self.posted_date.timestamp())

        class FakeAmount:
            def to_double(self) -> float:
                return 12.34

        class FakeSplit:
            def __init__(self, posted_date: datetime) -> None:
                self.transaction = FakeTransaction(posted_date)

            def GetParent(self) -> FakeTransaction:
                return self.transaction

            def GetAmount(self) -> FakeAmount:
                return FakeAmount()

        class FakeAccountWithSplits:
            def GetGUID(self) -> str:
                return "account-guid"

            def GetName(self) -> str:
                return "RBC"

        FakeQuery.results = [FakeSplit(import_start), FakeSplit(import_end)]
        account = FakeAccountWithSplits()
        session = MagicMock()
        mapping = MagicMock()
        mapping.get.return_value = "mapped account"
        with (
            patch.object(GnuCashWriter, "load", return_value=session) as load,
            patch.object(GnuCashWriter, "find_account", return_value=account) as find_account,
        ):
            writer = GnuCashWriter(
                "book",
                {"account": "account"},
                mapping,
                [import_start, import_end],
            )

        load.assert_called_once_with("book")
        mapping.get.assert_called_once_with("account")
        find_account.assert_called_once_with("mapped account")
        self.assertIs(writer.account, account)
        self.assertTrue(writer._has_duplicate(import_start, 12.34))
        self.assertTrue(writer._has_duplicate(import_end, 12.34))
        self.assertFalse(writer._has_duplicate(import_start - timedelta(days=1), 12.34))
        self.assertFalse(writer._has_duplicate(import_end + timedelta(days=1), 12.34))
        self.assertEqual(
            writer._duplicate_index,
            {
                (import_start.date(), 1234),
                (import_end.date(), 1234),
            },
        )
        query = FakeQuery.instances[0]
        self.assertEqual(query.object_type, "Split")
        self.assertIs(query.book, writer.book)
        self.assertEqual(
            [
                (path, predicate.comparison, predicate.date)
                for path, predicate, _operator in query.terms
            ],
            [
                (["trans", "date-posted"], "gte", import_start.date()),
                (["trans", "date-posted"], "lte", import_end.date()),
            ],
        )
        self.assertEqual(
            query.guid_matches,
            [(["account", "guid"], "account-guid", "and")],
        )
        self.assertTrue(query.destroyed)

    def test_initialization_closes_session_if_preloading_fails(self) -> None:
        session = MagicMock()
        account = MagicMock()
        FakeQuery.run_error = RuntimeError("index failed")
        with (
            patch.object(GnuCashWriter, "load", return_value=session) as load,
            patch.object(GnuCashWriter, "find_account", return_value=account),
        ):
            with self.assertRaisesRegex(RuntimeError, "index failed"):
                GnuCashWriter(
                    "book",
                    {"account": "account"},
                    MagicMock(),
                    [datetime(2026, 1, 1)],
                )

        load.assert_called_once_with("book")
        session.end.assert_called_once_with()
        self.assertTrue(FakeQuery.instances[0].destroyed)



if __name__ == "__main__":
    unittest.main()
