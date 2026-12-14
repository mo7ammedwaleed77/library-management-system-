"""Entry point.  Run with:   python main.py"""
import shutil
import tkinter as tk

import config
from database.db import DB_PATH, db_exists, schema_is_current, init_db
from database.seed_data import seed
from gui import theme
from gui.login import LoginFrame
from gui.main_window import MainWindow
from services.requests import cleanup_expired_requests
from services.preorders import promote_preorders


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(config.APP_TITLE)
        theme.apply(self)                       # colors, fonts, ttk styles
        self.minsize(1000, 640)
        self._center(1200, 720)
        self.current_frame = None
        self.show_login()
        self._cleanup_job = self.after(0, self._cleanup_requests)

    def _cleanup_requests(self):
        """Purge decided requests after their 24-hour display period."""
        try:
            cleanup_expired_requests()
            promote_preorders()
        finally:
            if self.winfo_exists():
                self._cleanup_job = self.after(60_000, self._cleanup_requests)

    def _center(self, width, height):
        """Open the window in the middle of the screen (and never taller than the screen)."""
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        height = min(height, screen_h - 80)
        self.geometry(f"{width}x{height}+{(screen_w - width) // 2}+{(screen_h - height) // 3}")

    def _switch_to(self, frame):
        """Replace whatever is on the screen with a new frame."""
        if self.current_frame is not None:
            self.current_frame.destroy()
        self.current_frame = frame
        frame.pack(fill="both", expand=True)

    def show_login(self):
        self._switch_to(LoginFrame(self, on_login_success=self.show_main))

    def show_main(self, user):
        self._switch_to(MainWindow(self, user, on_logout=self.show_login))


def prepare_database():
    """First run: build the database. Old file from a previous version: keep a backup, then rebuild."""
    if not db_exists():
        seed()
    elif not schema_is_current():
        backup = DB_PATH.with_name("library_backup_old_version.db")
        shutil.copy(DB_PATH, backup)
        print(f"The database was created by an older version. A copy was saved as {backup.name}.")
        seed()
    else:
        # CREATE TABLE IF NOT EXISTS adds new feature tables without deleting existing data.
        init_db()


if __name__ == "__main__":
    prepare_database()
    App().mainloop()
