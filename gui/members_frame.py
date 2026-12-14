"""Members screen: search, add / edit / delete, CSV export.   Owner: Person 4

Roles: every user can add and edit members; only the administrator can delete.
"""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from gui import theme
from gui.dialogs import FormDialog
from gui.widgets import DataTable, Field, Page, label
from services import export, members


class MembersFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "Members", "Library members and their contact details")
        self.user = user
        self.is_admin = user["role"] == "admin"
        self.rows = []

        filters = tk.Frame(self.body, bg=theme.IVORY)
        filters.pack(fill="x", pady=(0, 12))
        self.search_var = tk.StringVar()
        field = Field(filters, "Search name, phone or email")
        field.pack(side="left")
        ttk.Entry(field, textvariable=self.search_var, width=40, font=theme.font(10)).pack(pady=(4, 0))
        ttk.Button(filters, text="Clear", style="Secondary.TButton",
                   command=lambda: self.search_var.set("")).pack(side="left", padx=(14, 0), anchor="s")

        actions = tk.Frame(self.body, bg=theme.IVORY)
        actions.pack(fill="x", pady=(0, 12))
        ttk.Button(actions, text="Add member", style="Primary.TButton", command=self.add_member).pack(side="left")
        ttk.Button(actions, text="Edit", style="Secondary.TButton", command=self.edit_member).pack(side="left", padx=(8, 0))
        if self.is_admin:
            ttk.Button(actions, text="Delete", style="Danger.TButton", command=self.delete_member).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Export CSV", style="Secondary.TButton", command=self.export_csv).pack(side="left", padx=(8, 0))
        self.count_label = label(actions, "", 10, fg=theme.MUTED)
        self.count_label.pack(side="right")

        self.table = DataTable(self.body, columns=[
            ("id", "ID", 55, "center"), ("name", "Name", 210, "w"), ("phone", "Phone", 130, "w"),
            ("email", "Email", 230, "w"), ("joined", "Joined", 95, "center"),
            ("active", "Books now", 80, "center"), ("account", "Account", 70, "center")])
        self.table.pack(fill="both", expand=True)
        self.table.on_double_click(self.edit_member)

        self.search_var.trace_add("write", lambda *args: self.refresh())
        self.refresh()

    def refresh(self):
        self.rows = members.search_members(self.search_var.get())
        self.table.load([(m["id"], m["name"], m["phone"], m["email"], m["join_date"], m["active_loans"],
                          "Yes" if m["has_account"] else "") for m in self.rows])
        self.count_label.config(text=f"{len(self.rows)} members")

    # ---------------------------------------------------------------- actions
    FIELDS = [{"name": "name", "label": "Full name"},
              {"name": "phone", "label": "Phone (optional)"},
              {"name": "email", "label": "Email (optional)"}]

    def add_member(self):
        FormDialog(self, "Add member", self.FIELDS, self.save_new_member, submit_text="Add member")

    def save_new_member(self, values):
        members.add_member(values["name"], values["phone"], values["email"])
        self.refresh()

    def edit_member(self):
        member_id = self.table.selected_id()
        if member_id is None:
            messagebox.showinfo("Select a member", "Please select a member in the table first.", parent=self)
            return
        member = members.get_member(member_id)
        initial = {"name": member["name"], "phone": member["phone"], "email": member["email"]}
        FormDialog(self, "Edit member", self.FIELDS,
                   lambda values: self.save_member(member_id, values), initial=initial)

    def save_member(self, member_id, values):
        members.update_member(member_id, values["name"], values["phone"], values["email"])
        self.refresh()

    def delete_member(self):
        member_id = self.table.selected_id()
        if member_id is None:
            messagebox.showinfo("Select a member", "Please select a member in the table first.", parent=self)
            return
        name = members.get_member(member_id)["name"]
        if not messagebox.askyesno("Delete member", f"Delete {name}?\nThis cannot be undone.", parent=self):
            return
        try:
            members.delete_member(member_id)
        except ValueError as error:
            messagebox.showerror("Cannot delete", str(error), parent=self)
            return
        self.refresh()

    def export_csv(self):
        path = filedialog.asksaveasfilename(parent=self, title="Export members", defaultextension=".csv",
                                            filetypes=[("CSV file", "*.csv")], initialfile="members.csv")
        if not path:
            return
        export.write_csv(path, ["ID", "Name", "Phone", "Email", "Joined", "Books now"],
                         [(m["id"], m["name"], m["phone"] or "", m["email"] or "", m["join_date"],
                           m["active_loans"]) for m in self.rows])
        messagebox.showinfo("Export finished", f"{len(self.rows)} members saved to:\n{path}", parent=self)
