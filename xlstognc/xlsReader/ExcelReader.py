#!/usr/bin/env python3

import logging
from decimal import Decimal, InvalidOperation
from typing import Any

import pandas as pd
from pandas import Series

from ..reporter.rowsReporter import rowsReporter

# ============================================================
# Class: Excel Reader
# ============================================================
class ExcelReader:
    def __init__(self, colMapping: dict[str, Any], filename, sheet="Sheet1"):
        self.colMapping = colMapping
        self.filename = filename
        self.sheet = sheet

    def load(self):
        with_header = bool(self.colMapping.get("withHeader", True))
        header = self.colMapping.get("headerRow", 0 if with_header else None)
        df = pd.read_excel(
            self.filename,
            sheet_name=self.sheet,
            header=header,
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

    def _should_import_row(self, row, columns):
        if "import_flag" not in columns:
            return True

        try:
            import_flag_value = self._get_column_value(row, columns["import_flag"])
        except IndexError as e:
            logging.debug(f"No import flag column")
            return False

        value = str(import_flag_value).strip().lower()
        if value in ("true", "yes"):
            return True

        try:
            return Decimal(value) == 1
        except InvalidOperation:
            logging.debug(f"unable to read import_flag_value: {import_flag_value}")
            return False

    def _any_missing_columns(self, rowData):
        """Check if any of the required columns are missing in the row."""
        for col in rowData.values():
            if col == None or col == "":
                return True
        return False

    def normalize_row(self, rowNum: int, row: Series, reporter: rowsReporter):
        """Convert a row into a clean dict."""
        colMap = self.colMapping["columns"]
        if not self._should_import_row(row, colMap):
            reporter.addRow(rowNum + 1, "Skipped", "Import = false")
            logging.debug(f"import flag is false")
            return None

        data = self._get_row_data(row, colMap)
        if self._any_missing_columns(data):
            reporter.addRow(rowNum + 1, "Missed", f"Columns data: {data}")
            logging.warning(f"missing columns: {data}")
            return None

        data["rowNum"] = rowNum + 1  # Add 1 to rowNum for human-readable indexing
        return data
    
    def _get_row_data(self, row: Series, columns: dict[str, str]) -> dict[str, Any]:
        raise NotImplementedError
