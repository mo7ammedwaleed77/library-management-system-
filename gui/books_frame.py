"""Books screen: search, filters, add / edit / delete, CSV export.   Owner: Person 3

Roles: staff can add and edit books and only the administrator can delete.
A visitor (role "member") gets the same screen as a read-only catalogue: search and filters only.
"""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from gui import theme
from gui.dialogs import FormDialog
from gui.widgets import DataTable, Field, Page, label
from services import books, export, preorders, requests as book_requests

ALL_CATEGORIES = "All categories"
STATUS_OPTIONS = {"All": None, "Available": "available", "Unavailable (borrowed or reserved)": "borrowed"}


class BooksFrame(Page):
    def __init__(self, parent, user):
        self.read_only = user["role"] == "member"
        if self.read_only:
            super().__init__(parent, "Library catalogue", "Search the books and see which ones are available")
        else:
            super().__init__(parent, "Books", "Search the catalogue and manage books")
        self.user = user
        self.is_admin = user["role"] == "admin"
        self.rows = []
        self.category_ids = {}                       # category name -> id

        # ---- row 1: search and filters ----
        filters = tk.Frame(self.body, bg=theme.IVORY)
        filters.pack(fill="x", pady=(0, 12))

        self.search_var = tk.StringVar()
        field = Field(filters, "Search title or author")
        field.pack(side="left")
        ttk.Entry(field, textvariable=self.search_var, width=34, font=theme.font(10)).pack(pady=(4, 0))

        self.category_var = tk.StringVar(value=ALL_CATEGORIES)
        field = Field(filters, "Category")
        field.pack(side="left", padx=(14, 0))
        self.category_box = ttk.Combobox(field, textvariable=self.category_var, state="readonly",
                                         width=20, font=theme.font(10))
        self.category_box.pack(pady=(4, 0))

        self.status_var = tk.StringVar(value="All")
        field = Field(filters, "Availability")
        field.pack(side="left", padx=(14, 0))
        ttk.Combobox(field, textvariable=self.status_var, values=list(STATUS_OPTIONS), state="readonly",
                     width=20, font=theme.font(10)).pack(pady=(4, 0))

        ttk.Button(filters, text="Clear", style="Secondary.TButton",
                   command=self.clear_filters).pack(side="left", padx=(14, 0), anchor="s")

        # ---- row 2: actions ----
        actions = tk.Frame(self.body, bg=theme.IVORY)
        actions.pack(fill="x", pady=(0, 12))
        if self.read_only:
            ttk.Button(actions, text="Request / preorder", style="Primary.TButton", command=self.request_book).pack(side="left")
        else:
            ttk.Button(actions, text="Add book", style="Primary.TButton", command=self.add_book).pack(side="left")
            ttk.Button(actions, text="Edit", style="Secondary.TButton", command=self.edit_book).pack(side="left", padx=(8, 0))
            if self.is_admin:                        # role-based: only the admin can delete
                ttk.Button(actions, text="Delete", style="Danger.TButton", command=self.delete_book).pack(side="left", padx=(8, 0))
            ttk.Button(actions, text="Export CSV", style="Secondary.TButton", command=self.export_csv).pack(side="left", padx=(8, 0))
        self.count_label = label(actions, "", 10, fg=theme.MUTED)
        self.count_label.pack(side="right")

        # ---- table ----
        self.table = DataTable(self.body, columns=[
            ("id", "ID", 55, "center"), ("title", "Title", 300, "w"), ("author", "Author", 190, "w"),
            ("category", "Category", 130, "w"), ("year", "Year", 70, "center"),
            ("available", "Available", 90, "center")])
        self.table.pack(fill="both", expand=True)
        if not self.read_only:
            self.table.on_double_click(self.edit_book)

        self._load_categories()
        for variable in (self.search_var, self.category_var, self.status_var):
            variable.trace_add("write", lambda *args: self.refresh())     # results update as you type
        self.refresh()

    # ---------------------------------------------------------------- data
    def _load_categories(self):
        categories = books.get_categories()
        self.category_ids = {row["name"]: row["id"] for row in categories}
        self.category_box["values"] = [ALL_CATEGORIES] + list(self.category_ids)

    def refresh(self):
        """Reload the table using the current search text and filters."""
        category_id = self.category_ids.get(self.category_var.get())
        self.rows = books.search_books(self.search_var.get(), category_id,
                                       STATUS_OPTIONS.get(self.status_var.get()))
        table_rows, tags = [], []
        for b in self.rows:
            table_rows.append((b["id"], b["title"], b["author"], b["category"], b["publish_year"],
                               f'{b["copies_available"]} / {b["copies_total"]}'))
            tags.append("danger" if b["copies_available"] == 0 else None)    # no copy left = red
        self.table.load(table_rows, tags)
        self.count_label.config(text=f"{len(self.rows)} books")

    def clear_filters(self):
        self.search_var.set("")
        self.category_var.set(ALL_CATEGORIES)
        self.status_var.set("All")

    # ---------------------------------------------------------------- actions
    def request_book(self):
        book_id = self.table.selected_id()
        if book_id is None:
            messagebox.showinfo("Select a book", "Please select a book in the catalogue first.", parent=self)
            return
        selected = next((b for b in self.rows if b["id"] == book_id), None)
        if selected is None:
            return
        if selected["copies_available"] < 1:
            if not messagebox.askyesno(
                    "Preorder unavailable book",
                    f'There are no copies of "{selected["title"]}" available. Join the preorder queue?\n'
                    "Your place is based on the date and time you join.", parent=self):
                return
            try:
                preorders.create_preorder(self.user["member_id"], book_id)
            except ValueError as error:
                messagebox.showerror("Cannot preorder", str(error), parent=self)
                return
            messagebox.showinfo("Preorder placed", "You joined the queue. Staff will issue the next available copy in order.", parent=self)
            return
        FormDialog(self, "Request book", [
            {"name": "quantity", "label": f"Quantity (available: {selected['copies_available']})"}],
            lambda values: self._save_request(book_id, values), initial={"quantity": "1"},
            submit_text="Send request", note=f"Send a request for {selected['title']}. The librarian must approve it.")

    def _save_request(self, book_id, values):
        book_requests.create_request(self.user["member_id"], book_id, values["quantity"])
        messagebox.showinfo("Request sent", "Your request was sent to the librarian.", parent=self)

    def _fields(self):
        return [
            {"name": "title", "label": "Title"},
            {"name": "author", "label": "Author (type a new name or pick one)", "kind": "combo",
             "values": books.get_author_names()},
            {"name": "category", "label": "Category", "kind": "choice", "values": list(self.category_ids)},
            {"name": "year", "label": "Publish year (optional)"},
            {"name": "copies", "label": "Number of copies"},
        ]

    def _category_id(self, name):
        if name not in self.category_ids:
            raise ValueError("Please choose a category.")
        return self.category_ids[name]

    def add_book(self):
        FormDialog(self, "Add book", self._fields(), self.save_new_book,
                   initial={"copies": "1"}, submit_text="Add book")

    def save_new_book(self, values):
        books.add_book(values["title"], values["author"], self._category_id(values["category"]),
                       values["year"], values["copies"])
        self.refresh()

    def edit_book(self):
        book_id = self.table.selected_id()
        if book_id is None:
            messagebox.showinfo("Select a book", "Please select a book in the table first.", parent=self)
            return
        book = books.get_book(book_id)
        initial = {"title": book["title"], "author": book["author"], "category": book["category"],
                   "year": book["publish_year"], "copies": book["copies_total"]}
        FormDialog(self, "Edit book", self._fields(),
                   lambda values: self.save_book(book_id, values), initial=initial)

    def save_book(self, book_id, values):
        books.update_book(book_id, values["title"], values["author"], self._category_id(values["category"]),
                          values["year"], values["copies"])
        self.refresh()

    def delete_book(self):
        book_id = self.table.selected_id()
        if book_id is None:
            messagebox.showinfo("Select a book", "Please select a book in the table first.", parent=self)
            return
        title = books.get_book(book_id)["title"]
        if not messagebox.askyesno("Delete book", f'Delete "{title}"?\nThis cannot be undone.', parent=self):
            return
        try:
            books.delete_book(book_id)
        except ValueError as error:
            messagebox.showerror("Cannot delete", str(error), parent=self)
            return
        self.refresh()

    def export_csv(self):
        path = filedialog.asksaveasfilename(parent=self, title="Export books", defaultextension=".csv",
                                            filetypes=[("CSV file", "*.csv")], initialfile="books.csv")
        if not path:
            return
        export.write_csv(path, ["ID", "Title", "Author", "Category", "Year", "Copies", "Available"],
                         [(b["id"], b["title"], b["author"], b["category"], b["publish_year"] or "",
                           b["copies_total"], b["copies_available"]) for b in self.rows])
        messagebox.showinfo("Export finished", f"{len(self.rows)} books saved to:\n{path}", parent=self)
