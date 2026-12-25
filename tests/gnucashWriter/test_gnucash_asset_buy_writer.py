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


class GnuCashAssetBuyWriterTest(unittest.TestCase):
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
        writer_globals = GnuCashAssetBuyWriter._add_transaction.__globals__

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
            record = {
                "date": posted_date,
                "description": "Dividend - reinvestment",
                "quantity": 0.3848,
                "price": 23.96,
                "amount": 9.22,
                "asset": "Infrastructure ETF",
            }
            reporter = MagicMock()
            result = writer.do_transaction(record, reporter)
            duplicate_result = writer.do_transaction(record, reporter)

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
