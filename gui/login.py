"""Login screen (split layout: brand panel + form) and the visitor sign up form.   Owner: Person 2"""
import tkinter as tk
from tkinter import ttk

import config
from gui import theme
from gui.dialogs import FormDialog
from gui.widgets import label
from services import auth


class LoginFrame(tk.Frame):
    def __init__(self, parent, on_login_success):
        super().__init__(parent, bg=theme.IVORY)
        self.on_login_success = on_login_success

        # ---------- left: brand panel ----------
        left = tk.Frame(self, bg=theme.NAVY, width=460)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        brand = tk.Frame(left, bg=theme.NAVY)
        brand.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(brand, text="◆", font=theme.font(40, "bold"), fg=theme.GOLD, bg=theme.NAVY).pack()
        tk.Label(brand, text="LIBRARY", font=theme.font(30, "bold"), fg="white",
                 bg=theme.NAVY).pack(pady=(6, 0))
        tk.Label(brand, text="MANAGEMENT SYSTEM", font=theme.font(10, "bold"), fg=theme.GOLD,
                 bg=theme.NAVY).pack(pady=(2, 18))
        tk.Frame(brand, bg=theme.GOLD, height=2, width=60).pack()
        tk.Label(brand, text="Books, members and loans,\nbeautifully organized.",
                 font=theme.font(11), fg=theme.ON_NAVY_MUTED, bg=theme.NAVY,
                 justify="center").pack(pady=18)

        # ---------- right: form ----------
        right = tk.Frame(self, bg=theme.IVORY)
        right.pack(side="left", fill="both", expand=True)
        form = tk.Frame(right, bg=theme.IVORY)
        form.place(relx=0.5, rely=0.5, anchor="center")

        label(form, "Welcome back", 24, "bold", theme.NAVY).pack(anchor="w")
        label(form, "Sign in to your account to continue", 10, fg=theme.MUTED).pack(anchor="w", pady=(2, 24))

        label(form, "USERNAME", 8, "bold", theme.MUTED).pack(anchor="w")
        self.username_entry = ttk.Entry(form, width=34, font=theme.font(11))
        self.username_entry.pack(fill="x", pady=(4, 14))

        label(form, "PASSWORD", 8, "bold", theme.MUTED).pack(anchor="w")
        self.password_entry = ttk.Entry(form, width=34, font=theme.font(11), show="•")
        self.password_entry.pack(fill="x", pady=(4, 20))

        ttk.Button(form, text="Sign in", style="Primary.TButton",
                   command=self.attempt_login).pack(fill="x")
        self.error_label = label(form, "", 10, fg=theme.DANGER)
        self.error_label.pack(anchor="w", pady=(12, 0))

        if config.ALLOW_SIGN_UP:
            tk.Frame(form, bg=theme.BORDER, height=1).pack(fill="x", pady=(18, 14))
            label(form, "New to the library?", 9, fg=theme.MUTED).pack(anchor="w")
            ttk.Button(form, text="Create an account", style="Secondary.TButton",
                       command=self.open_sign_up).pack(fill="x", pady=(6, 0))

        self.username_entry.focus()
        self.username_entry.bind("<Return>", lambda event: self.password_entry.focus())
        self.password_entry.bind("<Return>", lambda event: self.attempt_login())

    def _show_message(self, text, good=False):
        self.error_label.config(text=text, fg=theme.SUCCESS if good else theme.DANGER)

    def attempt_login(self):
        username = self.username_entry.get()
        password = self.password_entry.get()
        if not username or not password:
            self._show_message("Please enter your username and password.")
            return
        user = auth.login(username, password)
        if user is None:
            self._show_message("Wrong username or password.")
            self.password_entry.delete(0, "end")
            return
        self.on_login_success(user)

    # ---------------------------------------------------------------- sign up (visitors)
    def open_sign_up(self):
        fields = [{"name": "full_name", "label": "Full name"},
                  {"name": "phone", "label": "Phone (optional)"},
                  {"name": "email", "label": "Email (optional)"},
                  {"name": "username", "label": "Choose a username"},
                  {"name": "password", "label": "Password", "kind": "password"},
                  {"name": "confirm", "label": "Repeat password", "kind": "password"}]
        FormDialog(self, "Create an account", fields, self.register, submit_text="Create account",
                   note="With an account you can search the books and follow your own loans. "
                        "Books are borrowed and returned at the library desk.")

    def register(self, values):
        """Called by the form. A ValueError keeps the form open and shows the message."""
        auth.register_member(values["full_name"], values["phone"], values["email"],
                             values["username"], values["password"], values["confirm"])
        self.username_entry.delete(0, "end")
        self.username_entry.insert(0, values["username"])
        self.password_entry.delete(0, "end")
        self._show_message("Account created. Sign in with your username.", good=True)
        self.password_entry.focus()
