
import logging
from datetime import datetime, timedelta
import os
from typing import Any

from gnucash import (
    QOF_COMPARE_GTE,
    QOF_COMPARE_LTE,
    QOF_DATE_MATCH_NORMAL,
    QOF_QUERY_AND,
    Query,
    Session,
    Split,
)
from gnucash.gnucash_core import QueryDatePredicate

if __package__:
    from ..AccountMapping import AccountMapping
    from ..reporter.rowsReporter import rowsReporter
else:
    from AccountMapping import AccountMapping
    from reporter.rowsReporter import rowsReporter

# ============================================================
# Class: GnuCash Writer
# ============================================================
class GnuCashWriter:
    def load(self, gnucash_file):
        # Validate file existence
        if not os.path.exists(gnucash_file):
            raise FileNotFoundError(f"GnuCash file not found: {gnucash_file}")

        # Check if file is SQLite
        try:
            logging.debug(f"Checking if file is a valid SQLite database: {gnucash_file}")
            import sqlite3
            sqlite3.connect(gnucash_file).close()

            # Open GnuCash book
            uri = f"sqlite3://{os.path.abspath(gnucash_file)}"
            session = Session(uri)
            return session
        except sqlite3.DatabaseError as e:
            logging.debug(f"File is not a valid SQLite database")
        except Exception as e:
            logging.debug(f"Failed to open SQLite GnuCash file", exc_info=True)
        try:
            # Attempt to open as XML GnuCash file
            logging.debug(f"Attempting to open as XML GnuCash file: {gnucash_file}")
            session = Session(gnucash_file, readonly=True)
            return session
        except Exception as e:
            logging.debug(f"Failed to open as XML GnuCash file", exc_info=True)
        
        logging.error(f"Failed to open GnuCash book: {gnucash_file}")
        raise RuntimeError(f"Failed to open GnuCash book")

    def __init__(self, gnucash_file, colMapping: dict[str, Any],
            accountMapping: AccountMapping, import_dates, force=False):
        self.session = self.load(gnucash_file)
        initialized = False
        try:
            self.book = self.session.get_book()
            self.root = self.book.get_root_account()
            self.accountMapping = accountMapping
            self.account_name = colMapping.get("account", "")
            self.account = self.find_account(self.accountMapping.get(self.account_name))
            self.currency = self.book.get_table().lookup('CURRENCY', colMapping.get("currency", "CAD"))
            self._duplicate_index = set()
            self.set_import_date_range(import_dates)
            self.force = force
            initialized = True
            account_name = self.account.GetName() if self.account else None
            currency_code = self.currency.get_mnemonic() if self.currency else None
            logging.info(
                f"GnuCashWriter initialized for account: "
                f"{self.account_name} ({account_name}), currency: {currency_code}"
            )
        finally:
            if not initialized:
                self.session.end()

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

    @staticmethod
    def _duplicate_key(date, amount_cents):
        target_date = date.date() if isinstance(date, datetime) else date
        return target_date, amount_cents

    @staticmethod
    def _amount_to_cents(amount):
        return round(amount * 100)

    def set_import_date_range(self, import_dates):
        self._duplicate_index.clear()
        dates = [
            date.date() if isinstance(date, datetime) else date
            for date in import_dates
        ]
        if not self.account:
            return

        date_range = (
            min(dates),
            max(dates),
        ) if dates else None
        query = Query()
        try:
            query.search_for("Split")
            query.set_book(self.book)
            if date_range:
                for comparison, query_date in (
                    (QOF_COMPARE_GTE, date_range[0]),
                    (QOF_COMPARE_LTE, date_range[1]),
                ):
                    predicate = QueryDatePredicate(
                        comparison, QOF_DATE_MATCH_NORMAL, query_date
                    )
                    query.add_term(
                        ["trans", "date-posted"], predicate, QOF_QUERY_AND
                    )
            query.add_guid_match(
                ["account", "guid"], self.account.GetGUID(), QOF_QUERY_AND
            )
            for split_instance in query.run():
                split = Split(instance=split_instance)
                txn = split.GetParent()
                posted_secs = txn.GetDate()
                posted_date = (
                    posted_secs.date()
                    if isinstance(posted_secs, datetime)
                    else datetime.fromtimestamp(posted_secs).date()
                )
                amount_cents = self._amount_to_cents(split.GetAmount().to_double())
                self._duplicate_index.add(
                    self._duplicate_key(posted_date, amount_cents)
                )
        finally:
            query.destroy()

    def _has_duplicate(self, date, amount):
        target_key = self._duplicate_key(date, self._amount_to_cents(amount))
        return target_key in self._duplicate_index

    def do_transaction(self, record: dict[str, Any], reporter: rowsReporter):
        acct = self.account
        xfer_name = record.get("asset")
        xfer = self.find_account(self.accountMapping.get(xfer_name))
        transfer_account_name = xfer.GetName() if xfer else None
        logging.debug(
            f"Transfer to accounts: {xfer_name} ({transfer_account_name})"
        )
        if not acct or not xfer:
            reporter.addRow(
                record.get("rowNum"), "failed", f"account not found ({self.account_name}, {xfer_name})")
            logging.warning(f"Skipping: account not found ({self.account_name}, {xfer_name})")
            return False

        date = record.get("date")
        amount = record.get("amount")
        description = record.get("description", "")
        duplicate_amount = -amount if "quantity" in record else amount
        if self._has_duplicate(date, duplicate_amount):
            logging.warning(
                f"Duplicate transaction: {date}, {amount} - {self.force and 'forcing import' or 'skipping'}"
            )
            if not self.force:
                reporter.addRow(
                    record.get("rowNum"), "duplicated", f"Duplicate transaction: {date}, {amount}")
                return False

        logging.info(
            f"Adding transaction: {date}, {description}, {amount}, "
            f"{acct.GetName()}, {xfer.GetName()}"
        )
        result = self._add_transaction(record, xfer)
        reporter.addRow(record.get("rowNum"), "imported", f"Imported transaction: {date}, {amount}")
        return result

    def _add_transaction(self, record: dict[str, Any], xfer_account):
        raise NotImplementedError
    
    def save(self):
        self.session.save()

    def close(self):
        self.session.end()

