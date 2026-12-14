"""Staff review queue for member-submitted loan renewal requests."""
import tkinter as tk
from tkinter import messagebox, ttk

import config
from gui import theme
from gui.widgets import DataTable, Page, label
from services import renewals


class RenewalRequestsFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "Renewal requests", "Check preorder and fine warnings before deciding. A book with a preorder cannot be renewed.")
        self.user = user
        bar = tk.Frame(self.body, bg=theme.IVORY)
        bar.pack(fill="x", pady=(0, 12))
        self.approve_button = ttk.Button(bar, text="Approve", style="Primary.TButton",
                                         command=lambda: self.decide("accepted"), state="disabled")
        self.approve_button.pack(side="left")
        self.reject_button = ttk.Button(bar, text="Reject", style="Danger.TButton",
                                        command=lambda: self.decide("rejected"), state="disabled")
        self.reject_button.pack(side="left", padx=8)
        ttk.Button(bar, text="Refresh", style="Secondary.TButton", command=self.refresh).pack(side="left")
        self.count_label = label(bar, "", fg=theme.MUTED)
        self.count_label.pack(side="right")

        self.table = DataTable(self.body, [
            ("id", "ID", 45, "center"), ("member", "Member", 145, "w"),
            ("book", "Book", 190, "w"), ("requested", "Requested at", 145, "center"),
            ("due", "Due date", 90, "center"), ("renewals", "Renewals", 75, "center"),
            ("warning", "Eligibility warning", 240, "w"), ("status", "Status", 90, "center"),
            ("decision", "Decision", 250, "w"),
        ])
        self.table.pack(fill="both", expand=True)
        self.table.tree.bind("<<TreeviewSelect>>", self._update_buttons)
        self.refresh()

    def refresh(self):
        self.rows = renewals.list_requests()
        values, tags = [], []
        for row in self.rows:
            warning = "PREORDER — DO NOT APPROVE" if row["has_preorder"] else \
                      "UNPAID FINE — DO NOT APPROVE" if row["has_fine"] else \
                      "LOAN RETURNED — DO NOT APPROVE" if row["return_date"] else \
                      "MAX RENEWALS REACHED" if row["renewal_count"] >= config.MAX_RENEWALS_PER_LOAN else ""
            values.append((row["id"], row["member_name"], row["book_title"], row["request_date"],
                           row["due_date"], f'{row["renewal_count"]}/{config.MAX_RENEWALS_PER_LOAN}',
                           warning, row["status"].title(), row["decision_note"] or ""))
            tags.append("danger" if row["has_preorder"] or row["has_fine"] or row["return_date"] or
                        row["renewal_count"] >= config.MAX_RENEWALS_PER_LOAN or row["status"] == "rejected" else
                        "success" if row["status"] == "accepted" else None)
        self.table.load(values, tags)
        pending = sum(row["status"] == "pending" for row in self.rows)
        self.count_label.config(text=f"{len(self.rows)} requests · {pending} pending")
        self._update_buttons()

    def _selected_request(self):
        request_id = self.table.selected_id()
        return next((row for row in self.rows if row["id"] == request_id), None)

    def _update_buttons(self, _event=None):
        row = self._selected_request()
        pending = bool(row and row["status"] == "pending")
        can_approve = bool(pending and not row["has_preorder"] and not row["has_fine"] and
                           not row["return_date"] and row["renewal_count"] < config.MAX_RENEWALS_PER_LOAN)
        self.approve_button.config(state="normal" if can_approve else "disabled")
        self.reject_button.config(state="normal" if pending else "disabled")

    def decide(self, decision):
        row = self._selected_request()
        if row is None or row["status"] != "pending":
            return
        if decision == "accepted" and (row["has_preorder"] or row["has_fine"]):
            messagebox.showwarning("Renewal blocked", "This request has a preorder or unpaid fine. It cannot be approved.", parent=self)
            self.refresh()
            return
        label_text = "approve" if decision == "accepted" else "reject"
        if not messagebox.askyesno("Renewal decision", f"Are you sure you want to {label_text} this request?", parent=self):
            return
        try:
            result = renewals.decide_request(row["id"], self.user["id"], decision)
        except ValueError as error:
            messagebox.showerror("Cannot review request", str(error), parent=self)
            self.refresh()
            return
        self.refresh()
        messagebox.showinfo("Decision saved", result["note"], parent=self)
