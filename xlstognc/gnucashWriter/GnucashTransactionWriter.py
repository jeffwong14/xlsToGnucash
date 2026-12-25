import logging

from gnucash import Split, Transaction
from gnucash.gnucash_core import GncNumeric

if __package__:
    from .GnucashWriter import GnuCashWriter
else:
    from xlstognc.gnucashWriter.GnucashWriter import GnuCashWriter


class GnuCashTransactionWriter(GnuCashWriter):
    def _add_transaction(self, record: dict[str, any], xfer_account):
        date = record.get("date")
        description = record.get("description", "")
        amount = record.get("amount")

        amount_cents = self._amount_to_cents(amount)
        gnc_amount = GncNumeric(amount_cents, 100)

        txn = Transaction(self.book)
        txn.BeginEdit()
        txn.SetDescription(description)
        txn.SetDatePostedSecs(date)
        txn.SetCurrency(self.currency)

        s1 = Split(self.book)
        s1.SetParent(txn)
        s1.SetAccount(self.account)
        s1.SetValue(gnc_amount)
        s1.SetAmount(gnc_amount)

        s2 = Split(self.book)
        s2.SetParent(txn)
        s2.SetAccount(xfer_account)
        s2.SetValue(gnc_amount.neg())
        s2.SetAmount(gnc_amount.neg())
        txn.CommitEdit()
        self._duplicate_index.add(self._duplicate_key(date, amount_cents))

        return True
