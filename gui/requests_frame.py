"""Staff inbox for reviewing member book requests."""
import tkinter as tk
from tkinter import messagebox, ttk

from gui import theme
from gui.widgets import DataTable, Page, label
from services import requests as book_requests


class RequestsFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "Book requests", "Review requests submitted by library members")
        self.user = user
        self._timer_id = None

        bar = tk.Frame(self.body, bg=theme.IVORY)
        bar.pack(fill="x", pady=(0, 12))
        self.accept_button = ttk.Button(
            bar, text="Accept", style="Primary.TButton", command=self.accept, state="disabled"
        )
        self.accept_button.pack(side="left")
        self.reject_button = ttk.Button(
            bar, text="Reject", style="Danger.TButton", command=self.reject, state="disabled"
        )
        self.reject_button.pack(side="left", padx=8)
        ttk.Button(bar, text="Refresh", style="Secondary.TButton", command=self.refresh).pack(side="left")
        self.count = label(bar, "", fg=theme.MUTED)
        self.count.pack(side="right")

        self.table = DataTable(self.body, [
            ("id", "Request ID", 75, "center"), ("member", "Borrower", 170, "w"),
            ("book", "Book", 220, "w"), ("quantity", "Quantity", 75, "center"),
            ("date", "Requested", 105, "center"), ("status", "Status", 95, "center"),
            ("timer", "Time remaining", 125, "center")
        ])
        self.table.pack(fill="both", expand=True)
        self.table.tree.bind("<<TreeviewSelect>>", self._update_decision_buttons)
        self.refresh()
        self._timer_id = self.after(1000, self._tick)

    def _load_rows(self, rows):
        self.rows = rows
        values = [
            (r["id"], r["member_name"], r["book_title"], r["quantity"],
             r["request_date"], r["status"].title(),
             book_requests.request_time_left(r["status"], r["reviewed_date"]))
            for r in rows
        ]
        tags = [
            "success" if r["status"] == "accepted" else
            "danger" if r["status"] == "rejected" else "muted"
            for r in rows
        ]
        self.table.load(values, tags)
        pending_count = sum(r["status"] == "pending" for r in rows)
        self.count.config(text=f"{len(rows)} requests · {pending_count} pending")
        self._update_decision_buttons()

    def refresh(self):
        self._load_rows(book_requests.list_requests())

    def _tick(self):
        self._timer_id = None
        if not self.winfo_exists():
            return
        fresh_rows = book_requests.list_requests()
        fresh_ids = [r["id"] for r in fresh_rows]
        shown_ids = [int(self.table.tree.item(item, "values")[0])
                     for item in self.table.tree.get_children()]
        if fresh_ids != shown_ids:
            selected = self.table.selected_id()
            self._load_rows(fresh_rows)
            if selected is not None:
                for item in self.table.tree.get_children():
                    if int(self.table.tree.item(item, "values")[0]) == selected:
                        self.table.tree.selection_set(item)
                        break
        else:
            timers = {r["id"]: book_requests.request_time_left(r["status"], r["reviewed_date"])
                      for r in fresh_rows}
            for item in self.table.tree.get_children():
                values = list(self.table.tree.item(item, "values"))
                values[6] = timers.get(int(values[0]), values[6])
                self.table.tree.item(item, values=values)
        self._update_decision_buttons()
        self._timer_id = self.after(1000, self._tick)

    def _update_decision_buttons(self, _event=None):
        selected = self.table.selected()
        is_pending = bool(selected and len(selected) > 5 and selected[5].lower() == "pending")
        state = "normal" if is_pending else "disabled"
        self.accept_button.config(state=state)
        self.reject_button.config(state=state)

    def _decide(self, decision):
        request_id = self.table.selected_id()
        if request_id is None:
            messagebox.showinfo("Select a request", "Select a request first.", parent=self)
            return
        selected = self.table.selected()
        if selected and selected[5].lower() != "pending":
            messagebox.showinfo("Already decided", "This request already has a decision.", parent=self)
            return
        if not messagebox.askyesno(decision.title() + " request", f"{decision.title()} this request?", parent=self):
            return
        try:
            book_requests.decide_request(request_id, self.user["id"], decision)
        except ValueError as error:
            messagebox.showerror("Cannot process request", str(error), parent=self)
            return
        self.refresh()
        messagebox.showinfo(
            "Decision saved",
            f"Request {decision}. It will remain visible for 24 hours, then be deleted automatically.",
            parent=self,
        )

    def accept(self):
        self._decide("accepted")

    def reject(self):
        self._decide("rejected")

    def destroy(self):
        if self._timer_id is not None:
            try:
                self.after_cancel(self._timer_id)
            except tk.TclError:
                pass
            self._timer_id = None
        super().destroy()
