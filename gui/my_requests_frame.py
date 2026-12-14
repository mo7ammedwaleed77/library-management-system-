"""A member's own submitted book requests."""
import tkinter as tk

from gui import theme
from gui.widgets import DataTable, Page
from services import requests as book_requests


class MyRequestsFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "My requests", "Pending requests stay until a decision; decided requests stay for 24 hours")
        self.member_id = user["member_id"]
        self._timer_id = None
        self.table = DataTable(self.body, [
            ("book", "Book", 280, "w"), ("quantity", "Quantity", 85, "center"),
            ("date", "Requested", 110, "center"), ("status", "Status", 100, "center"),
            ("timer", "Time remaining", 140, "center")
        ])
        self.table.pack(fill="both", expand=True)
        self.refresh()
        self._timer_id = self.after(1000, self._tick)

    def _load_rows(self, rows):
        self.rows = rows
        values = [
            (r["book_title"], r["quantity"], r["request_date"], r["status"].title(),
             book_requests.request_time_left(r["status"], r["reviewed_date"]))
            for r in rows
        ]
        tags = [
            "success" if r["status"] == "accepted" else
            "danger" if r["status"] == "rejected" else "muted"
            for r in rows
        ]
        self.table.load(values, tags)

    def refresh(self):
        self._load_rows(book_requests.list_requests(self.member_id))

    def _tick(self):
        self._timer_id = None
        if not self.winfo_exists():
            return
        fresh_rows = book_requests.list_requests(self.member_id)
        fresh_ids = [r["id"] for r in fresh_rows]
        shown_ids = [r["id"] for r in self.rows]
        if fresh_ids != shown_ids:
            self._load_rows(fresh_rows)
        else:
            timers = {r["id"]: book_requests.request_time_left(r["status"], r["reviewed_date"])
                      for r in fresh_rows}
            for item in self.table.tree.get_children():
                values = list(self.table.tree.item(item, "values"))
                # The table uses default row IDs, so match visible rows by position.
                index = self.table.tree.index(item)
                if index < len(fresh_rows):
                    values[4] = timers.get(fresh_rows[index]["id"], values[4])
                    self.table.tree.item(item, values=values)
        self._timer_id = self.after(1000, self._tick)

    def destroy(self):
        if self._timer_id is not None:
            try:
                self.after_cancel(self._timer_id)
            except tk.TclError:
                pass
            self._timer_id = None
        super().destroy()
