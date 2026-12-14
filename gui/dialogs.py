"""Pop-up form used for adding / editing records.

    FormDialog(parent, "Add member", fields, on_submit)

fields = [{"name": "name", "label": "Name", "kind": "entry"}, ...]
kind:  "entry" (text) | "password" | "choice" (list, must pick one) | "combo" (list + free text)
on_submit(values) receives a dict {field name: text}. If it raises ValueError, the message is
shown inside the form and the form stays open, so the user can fix the input.
"""
import tkinter as tk
from tkinter import ttk

from gui import theme
from gui.widgets import label


class FormDialog(tk.Toplevel):
    def __init__(self, parent, title, fields, on_submit, initial=None, submit_text="Save", note=""):
        super().__init__(parent)
        self.configure(bg=theme.IVORY)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.on_submit = on_submit
        self.inputs = {}
        initial = initial or {}

        body = tk.Frame(self, bg=theme.IVORY)
        body.pack(padx=30, pady=26)
        label(body, title, 16, "bold", theme.NAVY).pack(anchor="w")
        tk.Frame(body, bg=theme.GOLD, height=3, width=40).pack(anchor="w", pady=(8, 16))
        if note:
            label(body, note, 9, fg=theme.MUTED, wraplength=340).pack(anchor="w", pady=(0, 12))

        for field in fields:
            kind = field.get("kind", "entry")
            label(body, field["label"].upper(), 8, "bold", theme.MUTED).pack(anchor="w")
            if kind == "password":
                widget = ttk.Entry(body, width=42, show="•", font=theme.font(10))
            elif kind == "choice":
                widget = ttk.Combobox(body, values=field.get("values", []), state="readonly",
                                      width=40, font=theme.font(10))
            elif kind == "combo":
                widget = ttk.Combobox(body, values=field.get("values", []), width=40, font=theme.font(10))
            else:
                widget = ttk.Entry(body, width=42, font=theme.font(10))
            widget.pack(fill="x", pady=(4, 12))

            value = initial.get(field["name"], "")
            value = "" if value is None else str(value)
            if kind in ("choice", "combo"):
                widget.set(value)
            elif value:
                widget.insert(0, value)
            self.inputs[field["name"]] = widget

        self.error_label = label(body, "", 10, fg=theme.DANGER, wraplength=340)
        self.error_label.pack(anchor="w")

        buttons = tk.Frame(body, bg=theme.IVORY)
        buttons.pack(fill="x", pady=(10, 0))
        ttk.Button(buttons, text=submit_text, style="Primary.TButton", command=self._submit).pack(side="right")
        ttk.Button(buttons, text="Cancel", style="Secondary.TButton", command=self.destroy).pack(side="right", padx=(0, 8))

        self.bind("<Return>", lambda event: self._submit())
        self.bind("<Escape>", lambda event: self.destroy())
        self._center_over(parent)
        first = next(iter(self.inputs.values()), None)
        if first is not None:
            first.focus_set()
        self.after(50, self._make_modal)

    def _center_over(self, parent):
        self.update_idletasks()
        top = parent.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - self.winfo_reqwidth()) // 2
        y = top.winfo_rooty() + (top.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _make_modal(self):
        """Block the main window while the form is open (ignored if the system refuses)."""
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _submit(self):
        values = {name: widget.get().strip() for name, widget in self.inputs.items()}
        try:
            self.on_submit(values)
        except ValueError as error:
            self.error_label.config(text=str(error))
            return
        self.destroy()
