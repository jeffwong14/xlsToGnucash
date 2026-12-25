
if __package__:
    from .rowReport import rowReport
else:
    from xlstognc.reporter.rowReport import rowReport

class rowsReporter():

    def __init__(self):
        self.rows = []

    def addRow(self, row: int, status: str, message: str):
        row_reporter = rowReport(row)
        row_reporter.setStatus(status)
        row_reporter.setMessage(message)
        self.rows.append(row_reporter)