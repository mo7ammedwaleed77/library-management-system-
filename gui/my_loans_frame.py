"""'My loans': a visitor sees his own borrowed books, due dates and fines.   Owner: Person 4

The visitor is identified by user["member_id"] (set at login), never by anything he can type,
so he can only ever see his own loans.
"""
import tkinter as tk
from tkinter import ttk

import config
from gui import theme
from gui.widgets import DataTable, Field, Page, StatCard, label
from services import loans, renewals

STATUS_OPTIONS = {"Active": "active", "Returned": "returned", "All": "all"}


class MyLoansFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "My loans", "Your borrowed books, their due dates and any fine")
        self.user = user
        self.member_id = user["member_id"]

        cards = tk.Frame(self.body, bg=theme.IVORY)
        cards.pack(fill="x", pady=(0, 16))
        for column in range(3):
            cards.columnconfigure(column, weight=1, uniform="stat")
        self.stat_now = StatCard(cards, "Books now", accent=theme.NAVY_LIGHT)
        self.stat_overdue = StatCard(cards, "Overdue", accent=theme.DANGER)
        self.stat_fine = StatCard(cards, "Fine so far", accent=theme.GOLD)
        for column, card in enumerate((self.stat_now, self.stat_overdue, self.stat_fine)):
            card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))

        bar = tk.Frame(self.body, bg=theme.IVORY)
        bar.pack(fill="x", pady=(0, 12))
        self.status_var = tk.StringVar(value="Active")
        field = Field(bar, "Show")
        field.pack(side="left")
        ttk.Combobox(field, textvariable=self.status_var, values=list(STATUS_OPTIONS), state="readonly",
                     width=14, font=theme.font(10)).pack(pady=(4, 0))
        self.count_label = label(bar, "", 10, fg=theme.MUTED)
        self.count_label.pack(side="right", anchor="s")
        self.renew_button = ttk.Button(bar, text="Request renewal", style="Primary.TButton",
                                       command=self.request_renewal, state="disabled")
        self.renew_button.pack(side="left", padx=(14, 0), anchor="s")

        self.table = DataTable(self.body, columns=[
            ("id", "ID", 45, "center"), ("book", "Book", 225, "w"),
            ("loan", "Borrowed", 90, "center"), ("due", "Due", 90, "center"),
            ("renewals", "Renewals", 75, "center"),
            ("returned", "Returned", 95, "center"), ("late", "Days late", 70, "center"),
            ("fine", f"Fine ({config.CURRENCY})", 90, "center"), ("status", "Status", 90, "center")])
        self.table.pack(fill="both", expand=True)
        self.table.tree.bind("<<TreeviewSelect>>", self._update_renew_button)

        self.status_var.trace_add("write", lambda *args: self.refresh())
        self.refresh()

    def refresh(self):
        summary = loans.get_member_summary(self.member_id)
        self.stat_now.set(summary["borrowed"], f'of {config.MAX_ACTIVE_LOANS_PER_MEMBER} allowed')
        if summary["overdue"]:
            self.stat_overdue.set(summary["overdue"], "please return them to the desk", theme.DANGER)
        else:
            self.stat_overdue.set(0, "nothing is late", theme.SUCCESS)
        self.stat_fine.set(f'{summary["fine_due"]:.2f}', f"{config.CURRENCY}, outstanding fines")

        self.all_member_loans = loans.get_loans("all", member_id=self.member_id)
        self.pending_renewal_loan_ids = {
            row["loan_id"] for row in renewals.list_requests(self.member_id) if row["status"] == "pending"
        }
        found = [loan for loan in self.all_member_loans
                 if STATUS_OPTIONS.get(self.status_var.get(), "all") == "all" or
                 (STATUS_OPTIONS.get(self.status_var.get()) == "active" and loan["return_date"] is None) or
                 (STATUS_OPTIONS.get(self.status_var.get()) == "returned" and loan["return_date"] is not None)]
        rows, tags = [], []
        for loan in found:
            rows.append((loan["id"], loan["book"], loan["loan_date"], loan["due_date"],
                         f'{loan["renewal_count"]}/{config.MAX_RENEWALS_PER_LOAN}', loan["return_date"] or "",
                         loan["days_late"] or "", f'{loan["fine"]:.2f}' if loan["fine"] else "", loan["status"]))
            tags.append({"Overdue": "danger", "Returned": "muted"}.get(loan["status"]))
        self.table.load(rows, tags)
        self.count_label.config(text=f"{len(rows)} loans")
        self._update_renew_button()

    def _update_renew_button(self, _event=None):
        loan_id = self.table.selected_id()
        selected = next((loan for loan in getattr(self, "all_member_loans", [])
                         if loan["id"] == loan_id), None)
        enabled = bool(selected and selected["status"] != "Returned" and
                       selected["renewal_count"] < config.MAX_RENEWALS_PER_LOAN and
                       loan_id not in getattr(self, "pending_renewal_loan_ids", set()))
        self.renew_button.config(state="normal" if enabled else "disabled")

    def request_renewal(self):
        loan_id = self.table.selected_id()
        if loan_id is None:
            return
        try:
            renewals.create_request(self.member_id, loan_id)
        except ValueError as error:
            from tkinter import messagebox
            messagebox.showinfo("Cannot request renewal", str(error), parent=self)
            return
        from tkinter import messagebox
        messagebox.showinfo("Request submitted", "Your renewal request is waiting for librarian or admin review.", parent=self)
        self.refresh()
