import logging

from gnucash import Split, Transaction
from gnucash.gnucash_core import GncNumeric

if __package__:
    from .GnucashWriter import GnuCashWriter
else:
    from xlstognc.gnucashWriter.GnucashWriter import GnuCashWriter


class GnuCashTransactionWriter(GnuCashWriter):
    def add_transaction(self, date, description, amount, xfer_name):
        acct = self.account
        xfer = self.find_account(self.accountMapping.get(xfer_name))
        transfer_account_name = xfer.GetName() if xfer else None
        logging.debug(
            f"Transfer to accounts: {xfer_name} ({transfer_account_name})"
        )

        if not acct or not xfer:
            logging.warning(f"Skipping: account not found ({self.account_name}, {xfer_name})")
            return False

        if self._has_duplicate(date, amount):
            logging.warning(
                f"Duplicate transaction: {date}, {amount} - {self.force and 'forcing import' or 'skipping'}"
            )
            if not self.force:
                return False

        logging.info(
            f"Adding transaction: {date}, {description}, {amount}, "
            f"{acct.GetName()}, {xfer.GetName()}"
        )
        amount_cents = self._amount_to_cents(amount)
        gnc_amount = GncNumeric(amount_cents, 100)

        txn = Transaction(self.book)
        txn.BeginEdit()
        txn.SetDescription(description)
        txn.SetDatePostedSecs(date)
        txn.SetCurrency(self.currency)

        s1 = Split(self.book)
        s1.SetParent(txn)
        s1.SetAccount(acct)
        s1.SetValue(gnc_amount)
        s1.SetAmount(gnc_amount)

        s2 = Split(self.book)
        s2.SetParent(txn)
        s2.SetAccount(xfer)
        s2.SetValue(gnc_amount.neg())
        s2.SetAmount(gnc_amount.neg())
        txn.CommitEdit()
        self._duplicate_index.add(self._duplicate_key(date, amount_cents))

        return True
