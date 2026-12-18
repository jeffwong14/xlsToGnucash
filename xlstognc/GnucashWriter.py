
import logging

from gnucash import Session, Transaction, Split
from gnucash.gnucash_core import GncNumeric

if __package__:
    from .AccountMapping import AccountMapping
else:
    from AccountMapping import AccountMapping

# ============================================================
# Class: GnuCash Writer
# ============================================================
class GnuCashWriter:
    def __init__(self, gnucash_file, accountMapping: AccountMapping):
        self.session = Session(gnucash_file)
        self.book = self.session.get_book()
        self.root = self.book.get_root_account()
        self.accountMapping = accountMapping

    def find_account(self, name, parent=None):
        if parent is None:
            parent = self.root

            if isinstance(name, str) and ":" in name:
                account = parent
                for path_segment in name.split(":"):
                    if not path_segment:
                        return None
                    account = next(
                        (
                            child
                            for child in account.get_children()
                            if child.GetName() == path_segment
                        ),
                        None,
                    )
                    if account is None:
                        return None
                return account

        for acct in parent.get_children():
            if acct.GetName() == name:
                return acct
            child = self.find_account(name, acct)
            if child:
                return child
        return None

    def add_transaction(self, date, description, amount, acct_name, xfer_name, currency):
        acct = self.find_account(self.accountMapping.get(acct_name))
        xfer = self.find_account(self.accountMapping.get(xfer_name))
        logging.debug(f"Finding accounts: " +
                      f"acct={acct_name} ({acct}), "
                      f"xfer={xfer_name} ({xfer})")

        if not acct or not xfer:
            logging.warning(f"Skipping: account not found ({acct_name}, {xfer_name})")
            return False

        logging.info(f"Adding transaction: {date}, {description}, {amount}, {acct}, {xfer}")
        gnc_amount = GncNumeric(int(amount * 100), 100)

        txn = Transaction(self.book)
        txn.BeginEdit()
        txn.SetDescription(description)
        txn.SetDatePostedSecs(date)
        txn.SetCurrency(self.book.get_table().lookup('CURRENCY', currency))

        # Split 1
        s1 = Split(self.book)
        s1.SetParent(txn)
        s1.SetAccount(acct)
        s1.SetValue(gnc_amount)
        s1.SetAmount(gnc_amount)

        # Split 2
        s2 = Split(self.book)
        s2.SetParent(txn)
        s2.SetAccount(xfer)
        s2.SetValue(gnc_amount.neg())
        s2.SetAmount(gnc_amount.neg())
        txn.CommitEdit()

        return True

    def save(self):
        self.session.save()

    def close(self):
        self.session.end()

