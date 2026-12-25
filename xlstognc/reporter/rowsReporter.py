
from .rowReport import rowReport

class rowsReporter():

    def __init__(self):
        self.rows = []

    def addRow(self, row: int, status: str, message: str):
        row_reporter = rowReport(row)
        row_reporter.setStatus(status)
        row_reporter.setMessage(message)
        self.rows.append(row_reporter)

    def printReport(self):
        #sort the rows by row number
        self.rows.sort(key=lambda x: x.row)
        for row in self.rows:
            print(f"Row {row.row}: {row.getStatusSign()} {row.status} - {row.message}")