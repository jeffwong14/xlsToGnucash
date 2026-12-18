import sys
import unittest
from datetime import datetime
from types import ModuleType
from unittest.mock import patch


gnucash_module = ModuleType("gnucash")
gnucash_module.Session = object
gnucash_module.Transaction = object
gnucash_module.Split = object
gnucash_core_module = ModuleType("gnucash.gnucash_core")
gnucash_core_module.GncNumeric = object

with patch.dict(
    sys.modules,
    {
        "gnucash": gnucash_module,
        "gnucash.gnucash_core": gnucash_core_module,
    },
):
    from xlstognc.GnucashWriter import GnuCashWriter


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
            def __init__(self, _numerator: int, _denominator: int) -> None:
                pass

            def neg(self):
                return self

        class FakeMapping:
            def get(self, name: str) -> str:
                return name

        writer = object.__new__(GnuCashWriter)
        writer.book = FakeBook()
        writer.accountMapping = FakeMapping()
        account = object()
        transfer = object()
        writer_globals = GnuCashWriter.add_transaction.__globals__
        with (
            patch.dict(
                writer_globals,
                {
                    "Transaction": FakeTransaction,
                    "Split": FakeSplit,
                    "GncNumeric": FakeNumeric,
                },
            ),
            patch.object(writer, "find_account", side_effect=[account, transfer]),
        ):
            result = writer.add_transaction(
                posted_date, "description", 12.34, "account", "transfer", "USD"
            )

        self.assertTrue(result)
        self.assertEqual(transactions[0].posted_date, posted_date)
        self.assertEqual([split.parent for split in splits], [transactions[0]] * 2)
        self.assertEqual(writer.book.table.lookups, [("CURRENCY", "USD")])
        self.assertEqual(transactions[0].currency, "USD")


if __name__ == "__main__":
    unittest.main()
