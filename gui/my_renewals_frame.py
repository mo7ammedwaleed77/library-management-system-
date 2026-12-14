"""A member's renewal request history and decisions."""
from gui import theme
from gui.widgets import DataTable, Page
from services import renewals


class MyRenewalsFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "My renewal requests", "Check when each request was submitted and the librarian or admin decision")
        self.member_id = user["member_id"]
        self.table = DataTable(self.body, [
            ("book", "Book", 240, "w"), ("requested", "Requested at", 155, "center"),
            ("status", "Status", 100, "center"), ("reviewed", "Reviewed at", 155, "center"),
            ("note", "Decision", 330, "w"),
        ])
        self.table.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        rows = renewals.list_requests(self.member_id)
        values = [(row["book_title"], row["request_date"], row["status"].title(),
                   row["reviewed_date"] or "", row["decision_note"] or "") for row in rows]
        tags = ["success" if row["status"] == "accepted" else
                "danger" if row["status"] == "rejected" else None for row in rows]
        self.table.load(values, tags)
