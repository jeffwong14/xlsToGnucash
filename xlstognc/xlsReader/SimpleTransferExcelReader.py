import pandas as pd

if __package__:
    from .ExcelReader import ExcelReader
else:
    from xlstognc.xlsReader.ExcelReader import ExcelReader


class SimpleTransferExcelReader(ExcelReader):
    def _get_row_data(self, row, colMap):
        """Convert a simple-transfer row into a clean dict."""        
        return {
            "date": pd.to_datetime(self._get_column_value(row, colMap["date"])).to_pydatetime(),
            "description": str(self._get_column_value(row, colMap["description"])),
            "amount": float(self._get_column_value(row, colMap["amount"])),
            "transfer": str(self._get_column_value(row, colMap["transfer"])),
        }
