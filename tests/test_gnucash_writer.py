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


class AddTransactionTest(unittest.TestCase):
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
                writer.add_transaction(
                    datetime(2026, 1, 1), "description", 1.0, "transfer"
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
        account = FakeAccountWithSplits()
        writer.account = account
        transfer = FakeAccount("Dining")
        writer_globals = GnuCashTransactionWriter.add_transaction.__globals__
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
            result = writer.add_transaction(
                posted_date, "description", 12.34, "transfer"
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
        writer_globals = GnuCashTransactionWriter.add_transaction.__globals__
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
            result = writer.add_transaction(
                posted_date, "description", 1.15, "transfer"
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
        writer_globals = GnuCashTransactionWriter.add_transaction.__globals__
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
            result = writer.add_transaction(
                posted_date, "description", 1.15, "transfer"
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
        writer_globals = GnuCashTransactionWriter.add_transaction.__globals__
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
            first_result = writer.add_transaction(
                posted_date, "description", 12.34, "transfer"
            )
            duplicate_result = writer.add_transaction(
                posted_date, "description", 12.34, "transfer"
            )

        self.assertTrue(first_result)
        self.assertFalse(duplicate_result)
        self.assertEqual(FakeQuery.instances[0].run_calls, 1)
        self.assertEqual(len(transactions), 1)


class AddAssetBuyTest(unittest.TestCase):
    def test_creates_balanced_cash_and_security_splits(self) -> None:
        posted_date = datetime(2026, 11, 25)
        transaction_instances = []
        split_instances = []

        class FakeTransaction:
            def __init__(self, _book) -> None:
                transaction_instances.append(self)

            def BeginEdit(self) -> None:
                pass

            def SetDescription(self, description: str) -> None:
                self.description = description

            def SetDatePostedSecs(self, date: datetime) -> None:
                self.date = date

            def SetCurrency(self, currency) -> None:
                self.currency = currency

            def CommitEdit(self) -> None:
                self.committed = True

        class FakeSplit:
            def __init__(self, _book) -> None:
                split_instances.append(self)

            def SetParent(self, parent) -> None:
                self.parent = parent

            def SetAccount(self, account) -> None:
                self.account = account

            def SetValue(self, value) -> None:
                self.value = value

            def SetAmount(self, amount) -> None:
                self.amount = amount

            def SetAction(self, action: str) -> None:
                self.action = action

            def SetMemo(self, memo: str) -> None:
                self.memo = memo

        class FakeNumeric:
            def __init__(self, numerator: int, denominator: int) -> None:
                self.numerator = numerator
                self.denominator = denominator

            def neg(self):
                return FakeNumeric(-self.numerator, self.denominator)

        class FakeMapping:
            def get(self, name: str) -> str:
                self.name = name
                return "Brokerage:Infrastructure ETF"

        writer = object.__new__(GnuCashAssetBuyWriter)
        writer.book = FakeBook()
        writer.accountMapping = FakeMapping()
        writer.account_name = "cash"
        writer.account = FakeAccount("Cash")
        writer.currency = "CAD"
        writer._duplicate_index = set()
        writer.force = False
        security_account = FakeAccount("Russell Investments Global Infrastructure Pool ETF")
        writer_globals = GnuCashAssetBuyWriter.add_asset_buy.__globals__

        with (
            patch.dict(
                writer_globals,
                {
                    "Transaction": FakeTransaction,
                    "Split": FakeSplit,
                    "GncNumeric": FakeNumeric,
                },
            ),
            patch.object(writer, "find_account", return_value=security_account),
        ):
            result = writer.add_asset_buy(
                posted_date,
                "Dividend - reinvestment",
                0.3848,
                23.96,
                9.22,
                "Infrastructure ETF",
            )
            duplicate_result = writer.add_asset_buy(
                posted_date,
                "Dividend - reinvestment",
                0.3848,
                23.96,
                9.22,
                "Infrastructure ETF",
            )

        self.assertTrue(result)
        self.assertFalse(duplicate_result)
        self.assertEqual(len(transaction_instances), 1)
        transaction = transaction_instances[0]
        cash_split, security_split = split_instances
        self.assertEqual(transaction.description, "Dividend - reinvestment")
        self.assertEqual(transaction.date, posted_date)
        self.assertEqual(transaction.currency, "CAD")
        self.assertTrue(transaction.committed)
        self.assertIs(cash_split.parent, transaction)
        self.assertIs(security_split.parent, transaction)
        self.assertEqual(cash_split.account.GetName(), "Cash")
        self.assertIs(security_split.account, security_account)
        self.assertEqual((cash_split.amount.numerator, cash_split.amount.denominator), (-922, 100))
        self.assertEqual((security_split.value.numerator, security_split.value.denominator), (922, 100))
        self.assertEqual(
            (security_split.amount.numerator, security_split.amount.denominator),
            (481, 1250),
        )
        self.assertEqual(security_split.action, "Buy")
        self.assertEqual(security_split.memo, "Dividend - reinvestment")
        self.assertIn((posted_date.date(), -922), writer._duplicate_index)


if __name__ == "__main__":
    unittest.main()
