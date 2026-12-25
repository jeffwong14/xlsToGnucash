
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
        row_width = max(4, max((len(str(row.row)) for row in self.rows), default=0))
        status_width = max((len(row.status) for row in self.rows), default=0)
        for row in self.rows:
            print(
                f"{row.row:>{row_width}}: {row.status:<{status_width}} "
                f"{row.getStatusSign()} {row.message}"
            )