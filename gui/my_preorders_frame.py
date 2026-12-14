"""A member's own preorder queue entries."""
from datetime import datetime, timedelta

from config import PREORDER_PICKUP_DAYS
from gui.widgets import DataTable, Page
from services import preorders


class MyPreordersFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "My preorders", "Ready books are held for three days; collect them before the pickup deadline")
        self.member_id = user["member_id"]
        self.table = DataTable(self.body, [
            ("book", "Book", 300, "w"), ("date", "Preorder date & time", 180, "center"),
            ("status", "Status", 110, "center"), ("pickup_by", "Pickup by", 155, "center"),
        ])
        self.table.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        rows = preorders.list_preorders(self.member_id)
        values = []
        for row in rows:
            pickup_by = ""
            if row["ready_date"]:
                try:
                    pickup_by = (datetime.fromisoformat(row["ready_date"])
                                 + timedelta(days=PREORDER_PICKUP_DAYS)).strftime("%Y-%m-%d %H:%M")
                except ValueError:
                    pass
            values.append((row["book_title"], row["preorder_date"], row["status"].title(), pickup_by))
        tags = ["success" if row["status"] == "fulfilled" else
                "muted" if row["status"] == "cancelled" else None for row in rows]
        self.table.load(values, tags)
