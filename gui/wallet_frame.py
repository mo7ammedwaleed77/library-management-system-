"""Member wallet: top up the in-app balance and pay fines partially."""
import tkinter as tk
from tkinter import messagebox, ttk

import config
from gui import theme
from gui.widgets import DataTable, Field, Page, Section, StatCard, label
from services import loans, wallet


class WalletFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "My wallet", "Add money to your wallet and use any amount to pay your fines")
        self.user = user
        self.member_id = user["member_id"]

        stats = tk.Frame(self.body, bg=theme.IVORY)
        stats.pack(fill="x", pady=(0, 12))
        stats.columnconfigure(0, weight=1, uniform="wallet-stats")
        stats.columnconfigure(1, weight=1, uniform="wallet-stats")
        self.balance_card = StatCard(stats, "Wallet balance", accent=theme.GOLD)
        self.fines_card = StatCard(stats, "Outstanding fines", accent=theme.DANGER)
        self.balance_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.fines_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        deposit_section = Section(self.body, "Add money to wallet",
                                  "Enter any amount you want to add to your in-app wallet.")
        deposit_section.pack(fill="x", pady=(0, 12))
        deposit_row = tk.Frame(deposit_section.content, bg=theme.CARD)
        deposit_row.pack(fill="x")
        amount_field = Field(deposit_row, f"Amount ({config.CURRENCY})", bg=theme.CARD)
        amount_field.pack(side="left")
        self.deposit_entry = ttk.Entry(amount_field, width=18, font=theme.font(10))
        self.deposit_entry.pack(pady=(4, 0))
        ttk.Button(deposit_row, text="Add to wallet", style="Primary.TButton",
                   command=self.deposit).pack(side="left", padx=(12, 0), anchor="s")
        self.deposit_message = label(deposit_row, "", 9, fg=theme.SUCCESS, bg=theme.CARD)
        self.deposit_message.pack(side="left", padx=(14, 0), anchor="s")

        fines_section = Section(self.body, "Pay a fine",
                                "Select a fine and enter any amount to pay. Fines on overdue books still out "
                                "can continue to increase each day.")
        fines_section.pack(fill="both", expand=True, pady=(0, 12))
        self.fines_table = DataTable(fines_section.content, columns=[
            ("id", "Loan ID", 65, "center"), ("book", "Book", 260, "w"),
            ("due", "Due date", 105, "center"), ("returned", "Returned", 105, "center"),
            ("fine", f"Outstanding ({config.CURRENCY})", 155, "center")], height=4)
        self.fines_table.pack(fill="both", expand=True)
        self.fines_table.tree.bind("<<TreeviewSelect>>", self._on_fine_selected)

        payment_row = tk.Frame(fines_section.content, bg=theme.CARD)
        payment_row.pack(fill="x", pady=(10, 0))
        payment_field = Field(payment_row, f"Payment amount ({config.CURRENCY})", bg=theme.CARD)
        payment_field.pack(side="left")
        self.payment_entry = ttk.Entry(payment_field, width=18, font=theme.font(10))
        self.payment_entry.pack(pady=(4, 0))
        self.pay_button = ttk.Button(payment_row, text="Pay selected fine", style="Primary.TButton",
                                     command=self.pay_selected_fine, state="disabled")
        self.pay_button.pack(side="left", padx=(12, 0), anchor="s")
        self.payment_message = label(payment_row, "", 9, fg=theme.MUTED, bg=theme.CARD)
        self.payment_message.pack(side="left", padx=(14, 0), anchor="s")

        history_section = Section(self.body, "Wallet activity", "Your latest wallet deposits and fine payments.")
        history_section.pack(fill="x")
        self.history_table = DataTable(history_section.content, columns=[
            ("date", "Date", 150, "center"), ("type", "Transaction", 145, "w"),
            ("amount", f"Amount ({config.CURRENCY})", 120, "center"),
            ("loan", "Loan ID", 75, "center"), ("book", "Book", 230, "w")], height=3)
        self.history_table.pack(fill="x")

        self.refresh()

    def refresh(self):
        wallet_data = wallet.get_wallet(self.member_id)
        member_loans = loans.get_loans("all", member_id=self.member_id)
        fines = [item for item in member_loans if item["fine"] > 0]
        self.balance_card.set(f'{wallet_data["balance"]:.2f}', config.CURRENCY)
        total_fines = round(sum(item["fine"] for item in fines), 2)
        self.fines_card.set(f"{total_fines:.2f}", config.CURRENCY)
        self.fine_rows = {item["id"]: item for item in fines}
        self.fines_table.load([
            (item["id"], item["book"], item["due_date"], item["return_date"] or "Not returned",
             f'{item["fine"]:.2f}') for item in fines
        ], ["danger" if item["status"] == "Overdue" else None for item in fines])
        self.pay_button.config(state="disabled")

        transactions = wallet.list_transactions(self.member_id)
        history_rows = []
        for transaction in transactions:
            is_deposit = transaction["transaction_type"] == "top_up"
            history_rows.append((
                transaction["created_at"],
                "Wallet deposit" if is_deposit else "Fine payment",
                ("+" if is_deposit else "-") + f'{float(transaction["amount"]):.2f}',
                transaction["loan_id"] or "",
                transaction["book_title"] or "",
            ))
        self.history_table.load(history_rows)

    def deposit(self):
        try:
            result = wallet.deposit(self.member_id, self.deposit_entry.get())
        except ValueError as error:
            messagebox.showerror("Cannot add money", str(error), parent=self)
            return
        self.deposit_entry.delete(0, "end")
        self.deposit_message.config(text=f'Added {result["deposited"]:.2f} {config.CURRENCY}.')
        self.payment_message.config(text="")
        self.refresh()

    def _on_fine_selected(self, _event=None):
        loan_id = self.fines_table.selected_id()
        selected = self.fine_rows.get(loan_id)
        if selected:
            self.payment_entry.delete(0, "end")
            self.payment_entry.insert(0, f'{selected["fine"]:.2f}')
            self.pay_button.config(state="normal")
            self.payment_message.config(text=f'Fine remaining: {selected["fine"]:.2f} {config.CURRENCY}.')
        else:
            self.pay_button.config(state="disabled")

    def pay_selected_fine(self):
        loan_id = self.fines_table.selected_id()
        if loan_id is None:
            messagebox.showinfo("Select a fine", "Please select a fine from the table.", parent=self)
            return
        try:
            result = wallet.pay_fine(self.member_id, loan_id, self.payment_entry.get())
        except ValueError as error:
            messagebox.showerror("Payment not completed", str(error), parent=self)
            self.refresh()
            return
        messagebox.showinfo(
            "Payment successful",
            f'Paid: {result["paid"]:.2f} {config.CURRENCY}\n'
            f'Remaining fine: {result["remaining_fine"]:.2f} {config.CURRENCY}\n'
            f'Wallet balance: {result["balance"]:.2f} {config.CURRENCY}',
            parent=self,
        )
        self.payment_entry.delete(0, "end")
        self.payment_message.config(text="")
        self.refresh()
