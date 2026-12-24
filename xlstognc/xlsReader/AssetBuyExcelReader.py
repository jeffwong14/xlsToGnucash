import pandas as pd

if __package__:
    from .ExcelReader import ExcelReader
else:
    from xlstognc.xlsReader.ExcelReader import ExcelReader


class AssetBuyExcelReader(ExcelReader):

    def _get_row_data(self, row, colMap):
        """Convert an asset-buy row into a clean dict."""
        return {
            "date": pd.to_datetime(self._get_column_value(row, colMap["date"])).to_pydatetime(),
            "description": str(self._get_column_value(row, colMap["description"])),
            "quantity": float(self._get_column_value(row, colMap["quantity"])),
            "price": float(self._get_column_value(row, colMap["price"])),
            "amount": float(self._get_column_value(row, colMap["amount"])),
            "asset": str(self._get_column_value(row, colMap["asset"])),
        }
