#!/usr/bin/env python3

import logging

import pandas as pd

# ============================================================
# Class: Excel Reader
# ============================================================
class ExcelReader:
    def __init__(self, colMapping, filename, sheet="Sheet1"):
        self.colMapping = colMapping
        self.filename = filename
        self.sheet = sheet

    def load(self):
        with_header = bool(self.colMapping.get("withHeader", True))
        df = pd.read_excel(
            self.filename,
            sheet_name=self.sheet,
            header=0 if with_header else None,
        )
        #log the rows read
        logging.info(f"Rows read from {self.filename}:{self.sheet}: {len(df)}")
        return df

    @staticmethod
    def _column_letter_to_index(column_id):
        """Convert an Excel-style column ID (A, B, ..., AA) to a zero-based index."""
        column_id = str(column_id).strip().upper()
        if column_id.isdigit():
            index = int(column_id)
            if index < 1:
                raise ValueError(f"Invalid Excel column ID: {column_id!r}")
            return index - 1
        if not column_id or not column_id.isalpha():
            raise ValueError(f"Invalid Excel column ID: {column_id!r}")

        index = 0
        for letter in column_id:
            index = index * 26 + ord(letter) - ord("A") + 1
        return index - 1

    def _get_column_value(self, row, column):
        with_header = bool(self.colMapping.get("withHeader", True))

        if with_header:
            try:
                return row[column]
            except (KeyError, TypeError):
                pass

            # Header names take precedence, but an Excel column ID is also usable.
            column_index = self._column_letter_to_index(column)
            return row.iloc[column_index]

        if isinstance(column, int):
            column_index = column
        else:
            column_index = self._column_letter_to_index(column)
        return row.iloc[column_index]

    def normalize_row(self, row):
        """Convert row values into a clean dict."""
        colMap = self.colMapping["columns"]
        if "import_flag" in colMap:
            import_flag_value = self._get_column_value(row, colMap["import_flag"])
            if str(import_flag_value).strip().lower() not in ("1", "true", "yes"):
                return None  # Skip this row if the import flag is not set
        return {
            "date": pd.to_datetime(self._get_column_value(row, colMap["date"])).to_pydatetime(),
            "description": str(self._get_column_value(row, colMap["description"])),
            "amount": float(self._get_column_value(row, colMap["amount"])),
            "account": self.colMapping["account"],
            "currency": self.colMapping.get("currency", "CAD"),
            "transfer": str(self._get_column_value(row, colMap["transfer"])),
        }
