"""Reports & Statistics screen (admin only).   Owner: Person 5

Pick a report in the list: the table below changes its columns and rows.
To add a report, add its function + one entry in services/reports.py (REPORTS); nothing changes here.
"""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from gui import theme
from gui.widgets import Card, DataTable, Field, Page, label
from services import export, reports


class ReportsFrame(Page):
    def __init__(self, parent, user):
        super().__init__(parent, "Reports & Statistics", "Insights calculated from the loan history")
        self.user = user
        self.table = None
        self.rows = []
        titles = [report["title"] for report in reports.REPORTS]

        bar = tk.Frame(self.body, bg=theme.IVORY)
        bar.pack(fill="x", pady=(0, 12))
        self.report_var = tk.StringVar(value=titles[0])
        field = Field(bar, "Report")
        field.pack(side="left")
        ttk.Combobox(field, textvariable=self.report_var, values=titles, state="readonly",
                     width=32, font=theme.font(10)).pack(pady=(4, 0))
        ttk.Button(bar, text="Export CSV", style="Secondary.TButton",
                   command=self.export_csv).pack(side="left", padx=(14, 0), anchor="s")
        self.count_label = label(bar, "", 10, fg=theme.MUTED)
        self.count_label.pack(side="right", anchor="s")

        card = Card(self.body, padding=18)
        card.pack(fill="both", expand=True)
        self.title_label = label(card.inner, "", 13, "bold", theme.NAVY, theme.CARD)
        self.title_label.pack(anchor="w")
        self.description_label = label(card.inner, "", 9, fg=theme.MUTED, bg=theme.CARD, wraplength=820)
        self.description_label.pack(anchor="w")
        self.holder = tk.Frame(card.inner, bg=theme.CARD)
        self.holder.pack(fill="both", expand=True, pady=(12, 0))

        self.report_var.trace_add("write", lambda *args: self.refresh())
        self.refresh()

    def _current(self):
        for report in reports.REPORTS:
            if report["title"] == self.report_var.get():
                return report
        return reports.REPORTS[0]

    def refresh(self):
        report = self._current()
        self.rows = reports.run_report(report["key"])
        self.title_label.config(text=report["title"])
        self.description_label.config(text=report["description"])
        if self.table is not None:               # every report has different columns -> new table
            self.table.destroy()
        self.table = DataTable(self.holder, bordered=False, height=12, columns=[
            (f"c{index}", heading, width, anchor)
            for index, (heading, width, anchor) in enumerate(report["columns"])])
        self.table.pack(fill="both", expand=True)
        self.table.load(self.rows)
        self.count_label.config(text=f"{len(self.rows)} rows")

    def export_csv(self):
        report = self._current()
        path = filedialog.asksaveasfilename(parent=self, title="Export report", defaultextension=".csv",
                                            filetypes=[("CSV file", "*.csv")],
                                            initialfile=f'{report["key"]}.csv')
        if not path:
            return
        export.write_csv(path, [heading for heading, _w, _a in report["columns"]], self.rows)
        messagebox.showinfo("Export finished", f"Report saved to:\n{path}", parent=self)
