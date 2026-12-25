
class rowReport():
    def __init__(self, row: int):
        self.row = row
        self.status = None
        self.message = None

    def setStatus(self, status):
        self.status = status

    def setMessage(self, message):
        self.message = message
    
    def getStatusSign(self):
        if self.status == "Imported":
            return "✅"
        elif self.status == "Skipped":
            return "🔵"
        elif self.status == "Failed":
            return "❌"
        elif self.status == "Missed":
            return "🔴"
        elif self.status == "Duplicated":
            return "🈵"
        else:
            return "❓"

    def toString(self):
        return f"Row: {self.row}, Status: {self.status}, Message: {self.message}"