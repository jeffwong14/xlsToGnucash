from decimal import Decimal
import logging

from gnucash import Split, Transaction
from gnucash.gnucash_core import GncNumeric

if __package__:
    from .GnucashWriter import GnuCashWriter
else:
    from xlstognc.gnucashWriter.GnucashWriter import GnuCashWriter


class GnuCashAssetBuyWriter(GnuCashWriter):
    @staticmethod
    def _decimal_to_numeric(value):
        numerator, denominator = Decimal(str(value)).as_integer_ratio()
        return GncNumeric(numerator, denominator)

    def _add_transaction(self, record: dict[str, any], xfer_account):
        date = record.get("date")
        description = record.get("description", "")
        amount = record.get("amount")
        quantity = record.get("quantity")


        total_cents = self._amount_to_cents(amount)
        total = GncNumeric(total_cents, 100)
        shares = self._decimal_to_numeric(quantity)

        txn = Transaction(self.book)
        txn.BeginEdit()
        txn.SetDescription(description)
        txn.SetDatePostedSecs(date)
        txn.SetCurrency(self.currency)

        cash_split = Split(self.book)
        cash_split.SetParent(txn)
        cash_split.SetAccount(self.account)
        cash_split.SetValue(total.neg())
        cash_split.SetAmount(total.neg())

        asset_split = Split(self.book)
        asset_split.SetParent(txn)
        asset_split.SetAccount(xfer_account)
        asset_split.SetValue(total)
        asset_split.SetAmount(shares)
        asset_split.SetAction("Buy")
        asset_split.SetMemo(description)

        txn.CommitEdit()
        self._duplicate_index.add(self._duplicate_key(date, -total_cents))
        return True
