"""Staff queue for issuing books to members in preorder priority order."""
import tkinter as tk
from tkinter import messagebox, ttk
from datetime import datetime, timedelta

from config import PREORDER_PICKUP_DAYS
from gui import theme
from gui.widgets import DataTable, Page, label
from services import preorders


class PreordersFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "Preorders", "FIFO queue. Ready copies are held for three days; record pickup here when the member collects the book.")
        self.user = user

        bar = tk.Frame(self.body, bg=theme.IVORY)
        bar.pack(fill="x", pady=(0, 12))
        self.issue_button = ttk.Button(bar, text="Complete pickup", style="Primary.TButton",
                                       command=self.pickup, state="disabled")
        self.issue_button.pack(side="left")
        ttk.Button(bar, text="Refresh", style="Secondary.TButton", command=self.refresh).pack(side="left", padx=8)
        self.count = label(bar, "", fg=theme.MUTED)
        self.count.pack(side="right")

        self.table = DataTable(self.body, [
            ("id", "ID", 55, "center"), ("member", "Member", 180, "w"),
            ("book", "Book", 230, "w"), ("date", "Preorder date & time", 160, "center"),
            ("pickup_by", "Pickup by", 150, "center"), ("available", "Free copies", 85, "center"),
            ("status", "Status", 100, "center"),
        ])
        self.table.pack(fill="both", expand=True)
        self.table.tree.bind("<<TreeviewSelect>>", self._update_issue_button)
        self.refresh()

    def refresh(self):
        self.rows = preorders.list_preorders()
        values, tags = [], []
        for row in self.rows:
            ready_date = row["ready_date"]
            pickup_by = self._pickup_deadline(ready_date) if ready_date else ""
            values.append((row["id"], row["member_name"], row["book_title"], row["preorder_date"],
                           pickup_by, row["available_for_queue"], row["status"].title()))
            tags.append("success" if row["status"] == "ready" else
                        "muted" if row["status"] in ("fulfilled", "cancelled") else
                        None)
        self.table.load(values, tags)
        waiting = sum(row["status"] == "waiting" for row in self.rows)
        self.count.config(text=f"{len(self.rows)} preorders · {waiting} waiting")
        self._update_issue_button()

    def _update_issue_button(self, _event=None):
        preorder_id = self.table.selected_id()
        row = next((r for r in self.rows if r["id"] == preorder_id), None)
        can_complete_pickup = bool(row and row["status"] == "ready")
        self.issue_button.config(state="normal" if can_complete_pickup else "disabled")

    @staticmethod
    def _pickup_deadline(ready_date):
        try:
            return (datetime.fromisoformat(ready_date) + timedelta(days=PREORDER_PICKUP_DAYS)).strftime("%Y-%m-%d %H:%M")
        except (TypeError, ValueError):
            return ""

    def pickup(self):
        preorder_id = self.table.selected_id()
        if preorder_id is None:
            return
        row = next((r for r in self.rows if r["id"] == preorder_id), None)
        if row is None:
            self.refresh()
            return
        if not messagebox.askyesno("Record pickup", f"Did {row['member_name']} collect {row['book_title']}?", parent=self):
            return
        try:
            result = preorders.pickup_preorder(preorder_id, self.user["id"])
        except ValueError as error:
            messagebox.showerror("Cannot complete pickup", str(error), parent=self)
            self.refresh()
            return
        self.refresh()
        messagebox.showinfo("Pickup recorded", f"Book issued. Due date: {result['due_date']}.", parent=self)
