"""User accounts screen (admin only): add users, reset passwords, delete users.   Owner: Person 2"""
import tkinter as tk
from tkinter import messagebox, ttk

from gui import theme
from gui.dialogs import FormDialog
from gui.widgets import DataTable, Page, label
from services import auth


class UsersFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "Users", "Manage who can log in and what they can do")
        self.user = user

        actions = tk.Frame(self.body, bg=theme.IVORY)
        actions.pack(fill="x", pady=(0, 12))
        ttk.Button(actions, text="Add user", style="Primary.TButton", command=self.add_user).pack(side="left")
        ttk.Button(actions, text="Reset password", style="Secondary.TButton",
                   command=self.reset_password).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Delete", style="Danger.TButton", command=self.delete_user).pack(side="left", padx=(8, 0))
        self.count_label = label(actions, "", 10, fg=theme.MUTED)
        self.count_label.pack(side="right")

        self.table = DataTable(self.body, columns=[
            ("id", "ID", 55, "center"), ("username", "Username", 170, "w"), ("name", "Full name", 250, "w"),
            ("role", "Role", 110, "center"), ("issued", "Loans issued", 110, "center")])
        self.table.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        users = auth.list_users()
        self.table.load([(u["id"], u["username"], u["full_name"], u["role"], u["loans_issued"]) for u in users])
        self.count_label.config(text=f"{len(users)} users")

    def _selected(self):
        user_id = self.table.selected_id()
        if user_id is None:
            messagebox.showinfo("Select a user", "Please select a user in the table first.", parent=self)
        return user_id

    # ---------------------------------------------------------------- actions
    def add_user(self):
        fields = [{"name": "username", "label": "Username"},
                  {"name": "full_name", "label": "Full name"},
                  {"name": "role", "label": "Role", "kind": "choice", "values": list(auth.ROLES)},
                  {"name": "password", "label": "Password", "kind": "password"},
                  {"name": "confirm", "label": "Repeat password", "kind": "password"}]
        FormDialog(self, "Add user", fields, self.save_new_user, submit_text="Add user",
                   initial={"role": "librarian"},
                   note="Administrators can do everything. Librarians cannot delete records or see reports.")

    def save_new_user(self, values):
        if values["password"] != values["confirm"]:
            raise ValueError("The two passwords are not the same.")
        auth.create_user(values["username"], values["password"], values["full_name"], values["role"])
        self.refresh()

    def reset_password(self):
        user_id = self._selected()
        if user_id is None:
            return
        fields = [{"name": "password", "label": "New password", "kind": "password"},
                  {"name": "confirm", "label": "Repeat new password", "kind": "password"}]
        FormDialog(self, "Reset password", fields,
                   lambda values: self.save_password(user_id, values), submit_text="Change password")

    def save_password(self, user_id, values):
        if values["password"] != values["confirm"]:
            raise ValueError("The two passwords are not the same.")
        auth.change_password(user_id, values["password"])

    def delete_user(self):
        user_id = self._selected()
        if user_id is None:
            return
        if not messagebox.askyesno("Delete user", "Delete the selected user?\nThis cannot be undone.", parent=self):
            return
        try:
            auth.delete_user(user_id, self.user["id"])
        except ValueError as error:
            messagebox.showerror("Cannot delete", str(error), parent=self)
            return
        self.refresh()
