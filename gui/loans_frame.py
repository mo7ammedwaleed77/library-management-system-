"""Loans & Returns screen: borrow a book, return a book, follow overdue loans.   Owner: Person 4"""
import tkinter as tk
from tkinter import messagebox, ttk

import config
from gui import theme
from gui.widgets import DataTable, Field, Page, SearchCombobox, Section, label
from services import books, loans, members

STATUS_OPTIONS = {"Active": "active", "Overdue": "overdue", "Returned": "returned", "All": "all"}


class LoansFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "Loans & Returns", "Borrow books, return them and follow overdue items")
        self.user = user

        # ---- card: borrow a book ----
        card = Section(self.body, "Borrow a book",
                       f"The due date is set automatically {config.LOAN_DAYS} days from today. "
                       "Type in a box to search it.")
        card.pack(fill="x", pady=(0, 16))
        row = tk.Frame(card.content, bg=theme.CARD)
        row.pack(fill="x")
        member_field = Field(row, "Member", bg=theme.CARD)
        member_field.pack(side="left")
        self.member_box = SearchCombobox(member_field, width=34)
        self.member_box.pack(pady=(4, 0))
        book_field = Field(row, "Book (only books with a free copy)", bg=theme.CARD)
        book_field.pack(side="left", padx=(14, 0))
        self.book_box = SearchCombobox(book_field, width=46)
        self.book_box.pack(pady=(4, 0))
        ttk.Button(row, text="Borrow", style="Primary.TButton",
                   command=self.borrow).pack(side="left", padx=(14, 0), anchor="s")
        self.message_label = label(card.content, "", 10, fg=theme.SUCCESS, bg=theme.CARD)
        self.message_label.pack(anchor="w", pady=(10, 0))

        # ---- filters and actions ----
        bar = tk.Frame(self.body, bg=theme.IVORY)
        bar.pack(fill="x", pady=(0, 12))
        self.status_var = tk.StringVar(value="Active")
        field = Field(bar, "Show")
        field.pack(side="left")
        ttk.Combobox(field, textvariable=self.status_var, values=list(STATUS_OPTIONS), state="readonly",
                     width=14, font=theme.font(10)).pack(pady=(4, 0))
        self.search_var = tk.StringVar()
        field = Field(bar, "Search book or member")
        field.pack(side="left", padx=(14, 0))
        ttk.Entry(field, textvariable=self.search_var, width=30, font=theme.font(10)).pack(pady=(4, 0))
        ttk.Button(bar, text="Return selected book", style="Secondary.TButton",
                   command=self.return_selected).pack(side="left", padx=(14, 0), anchor="s")
        self.pay_fine_button = ttk.Button(bar, text="Mark fine paid", style="Secondary.TButton",
                                          command=self.mark_fine_paid, state="disabled")
        self.pay_fine_button.pack(side="left", padx=(8, 0), anchor="s")
        self.count_label = label(bar, "", 10, fg=theme.MUTED)
        self.count_label.pack(side="right", anchor="s")

        # ---- table ----
        self.table = DataTable(self.body, columns=[
            ("id", "ID", 45, "center"), ("book", "Book", 210, "w"), ("member", "Member", 140, "w"),
            ("loan", "Borrowed", 88, "center"), ("due", "Due", 88, "center"),
            ("returned", "Returned", 88, "center"), ("late", "Days late", 62, "center"),
            ("fine", f"Fine ({config.CURRENCY})", 80, "center"), ("status", "Status", 80, "center")])
        self.table.pack(fill="both", expand=True)
        self.table.tree.bind("<<TreeviewSelect>>", self._update_fine_button)

        self.status_var.trace_add("write", lambda *args: self.refresh_table())
        self.search_var.trace_add("write", lambda *args: self.refresh_table())
        self.refresh()

    # ---------------------------------------------------------------- data
    def refresh(self):
        """Reload everything (the lists in the borrow form and the table)."""
        self._load_choices()
        self.refresh_table()

    def _load_choices(self):
        self.member_box.set_items([(f'{m["name"]}  (ID {m["id"]})', m["id"]) for m in members.get_all_members()])
        available = books.search_books(status="available")
        self.book_box.set_items([(f'{b["title"]} - {b["author"]}  [{b["copies_available"]} left]  (ID {b["id"]})', b["id"])
                                 for b in available])

    def refresh_table(self):
        found = loans.get_loans(STATUS_OPTIONS.get(self.status_var.get(), "all"), self.search_var.get())
        self.loan_rows = found
        rows, tags = [], []
        for loan in found:
            rows.append((loan["id"], loan["book"], loan["member"], loan["loan_date"], loan["due_date"],
                         loan["return_date"] or "", loan["days_late"] or "",
                         f'{loan["fine"]:.2f}' if loan["fine"] else "", loan["status"]))
            tags.append({"Overdue": "danger", "Returned": "muted"}.get(loan["status"]))
        self.table.load(rows, tags)
        self.count_label.config(text=f"{len(rows)} loans")
        self._update_fine_button()

    def _update_fine_button(self, _event=None):
        loan_id = self.table.selected_id()
        loan = next((row for row in getattr(self, "loan_rows", []) if row["id"] == loan_id), None)
        can_mark_paid = bool(loan and loan["return_date"] and loan["fine"] > 0 and not loan["fine_paid"])
        self.pay_fine_button.config(state="normal" if can_mark_paid else "disabled")

    # ---------------------------------------------------------------- actions
    def borrow(self):
        self.message_label.config(text="")
        try:
            result = loans.borrow_book(self.book_box.selected_value(), self.member_box.selected_value(),
                                       self.user["id"])
        except ValueError as error:
            messagebox.showerror("Cannot borrow", str(error), parent=self)
            return
        self.member_box.clear()
        self.book_box.clear()
        self.message_label.config(fg=theme.SUCCESS, text=f'Book borrowed. Due date: {result["due_date"]}.')
        self.refresh()

    def return_selected(self):
        loan_id = self.table.selected_id()
        if loan_id is None:
            messagebox.showinfo("Select a loan", "Please select a loan in the table first.", parent=self)
            return
        try:
            result = loans.return_book(loan_id)
        except ValueError as error:
            messagebox.showerror("Cannot return", str(error), parent=self)
            return
        if result["fine"]:
            messagebox.showinfo("Book returned",
                                f'The book was {result["days_late"]} day(s) late.\n'
                                f'Fine to collect: {result["fine"]:.2f} {config.CURRENCY}\n'
                                "After collecting it, select the returned loan and choose Mark fine paid.", parent=self)
        else:
            self.message_label.config(fg=theme.SUCCESS, text="Book returned on time. No fine.")
        self.refresh()

    def mark_fine_paid(self):
        loan_id = self.table.selected_id()
        if loan_id is None:
            return
        try:
            amount = loans.mark_fine_paid(loan_id)
        except ValueError as error:
            messagebox.showerror("Cannot record payment", str(error), parent=self)
            self.refresh()
            return
        messagebox.showinfo("Fine recorded as paid", f"Collected {amount:.2f} {config.CURRENCY}.", parent=self)
        self.refresh()
