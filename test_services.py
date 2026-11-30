"""Automatic tests for the services layer.

Run from the project folder:   python -m unittest discover -s tests -v
Every test uses a TEMPORARY copy of the database, so library.db is never touched.
"""
import contextlib
import io
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database import db                       # noqa: E402
from database.seed_data import seed           # noqa: E402
from database.db import get_connection        # noqa: E402
from services import auth, books, dashboard, export, loans, members, reports  # noqa: E402


class DatabaseTestCase(unittest.TestCase):
    """Builds a fresh sample database before every test."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original_path = db.DB_PATH
        db.DB_PATH = Path(self.tmp.name) / "test.db"
        with contextlib.redirect_stdout(io.StringIO()):
            seed()
        self.admin = auth.login("admin", "admin123")

    def tearDown(self):
        db.DB_PATH = self.original_path
        self.tmp.cleanup()

    # helpers ---------------------------------------------------------
    def query(self, sql, params=()):
        conn = get_connection()
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()

    def new_member(self, name="Test Member"):
        return members.add_member(name, "01012345678", None)

    def new_book(self, copies=2, title="A Brand New Book"):
        category = books.get_categories()[0]["id"]
        return books.add_book(title, "Some Author", category, 2020, copies)

    def assert_copies_consistent(self):
        """copies_available must always equal copies_total minus the open loans."""
        bad = self.query("""
            SELECT b.id FROM books b WHERE b.copies_available !=
              b.copies_total - (SELECT COUNT(*) FROM loans l WHERE l.book_id = b.id AND l.return_date IS NULL)""")
        self.assertEqual(bad, [])


class TestAuth(DatabaseTestCase):
    def test_default_accounts_can_log_in(self):
        self.assertEqual(auth.login("admin", "admin123")["role"], "admin")
        self.assertEqual(auth.login("librarian", "lib123")["role"], "librarian")

    def test_wrong_credentials_are_rejected(self):
        self.assertIsNone(auth.login("admin", "wrong"))
        self.assertIsNone(auth.login("nobody", "admin123"))
        self.assertIsNone(auth.login("", ""))

    def test_passwords_are_hashed_with_salt(self):
        self.assertNotEqual(auth.hash_password("secret1"), auth.hash_password("secret1"))
        stored = self.query("SELECT password_hash FROM users WHERE username = 'admin'")[0][0]
        self.assertNotIn("admin123", stored)
        self.assertTrue(auth.verify_password("admin123", stored))
        self.assertFalse(auth.verify_password("admin124", stored))
        self.assertFalse(auth.verify_password("x", "damaged"))

    def test_create_user_validation(self):
        with self.assertRaises(ValueError):
            auth.create_user("ab", "secret1", "Short Name", "librarian")      # username too short
        with self.assertRaises(ValueError):
            auth.create_user("newuser", "123", "Weak Password", "librarian")  # password too short
        with self.assertRaises(ValueError):
            auth.create_user("newuser", "secret1", "Bad Role", "boss")
        with self.assertRaises(ValueError):
            auth.create_user("admin", "secret1", "Duplicate", "librarian")    # username taken
        auth.create_user("newuser", "secret1", "New User", "librarian")
        self.assertEqual(auth.login("newuser", "secret1")["full_name"], "New User")

    def test_change_and_delete_user_rules(self):
        user_id = auth.create_user("temp", "secret1", "Temp User", "librarian")
        auth.change_password(user_id, "another1")
        self.assertIsNotNone(auth.login("temp", "another1"))
        with self.assertRaises(ValueError):
            auth.delete_user(self.admin["id"], self.admin["id"])             # cannot delete yourself
        auth.delete_user(user_id, self.admin["id"])
        self.assertIsNone(auth.login("temp", "another1"))

    def test_last_admin_and_users_with_loans_are_protected(self):
        other_admin = auth.create_user("admin2", "secret1", "Second Admin", "admin")
        with self.assertRaises(ValueError):
            auth.delete_user(self.admin["id"], other_admin)                   # admin issued loans in the sample data
        librarian = auth.login("librarian", "lib123")
        with self.assertRaises(ValueError):
            auth.delete_user(librarian["id"], self.admin["id"])               # librarian issued loans


class TestBooks(DatabaseTestCase):
    def test_sample_data_size(self):
        self.assertEqual(len(books.get_all_books()), 50)

    def test_search_by_title_and_author(self):
        self.assertEqual({b["author"] for b in books.search_books("orwell")}, {"George Orwell"})
        self.assertEqual(len(books.search_books("orwell")), 2)
        self.assertEqual(books.search_books("1984")[0]["title"], "1984")
        self.assertEqual(books.search_books("zzzz-nothing"), [])

    def test_search_treats_percent_as_normal_text(self):
        self.assertEqual(books.search_books("%"), [])

    def test_filters(self):
        category = [c for c in books.get_categories() if c["name"] == "Technology"][0]["id"]
        tech = books.search_books(category_id=category)
        self.assertEqual(len(tech), 8)
        self.assertTrue(all(b["category"] == "Technology" for b in tech))
        for b in books.search_books(status="available"):
            self.assertGreater(b["copies_available"], 0)
        for b in books.search_books(status="borrowed"):
            self.assertEqual(b["copies_available"], 0)
        combined = books.search_books("python", category, "available")
        self.assertTrue(all("python" in b["title"].lower() for b in combined))

    def test_add_book_creates_author_once(self):
        book_id = self.new_book(3, "Fresh Title")
        book = books.get_book(book_id)
        self.assertEqual((book["copies_total"], book["copies_available"]), (3, 3))
        self.new_book(1, "Another Fresh Title")
        authors = self.query("SELECT COUNT(*) FROM authors WHERE name = 'Some Author'")[0][0]
        self.assertEqual(authors, 1)

    def test_add_book_validation(self):
        category = books.get_categories()[0]["id"]
        bad_inputs = [
            ("", "Author", category, "2000", "1"),            # no title
            ("Title", "", category, "2000", "1"),             # no author
            ("Title", "Author", None, "2000", "1"),           # no category
            ("Title", "Author", category, "abcd", "1"),       # year not a number
            ("Title", "Author", category, "3000", "1"),       # year in the future
            ("Title", "Author", category, "2000", "0"),       # zero copies
            ("Title", "Author", category, "2000", "x"),       # copies not a number
        ]
        for args in bad_inputs:
            with self.assertRaises(ValueError, msg=str(args)):
                books.add_book(*args)
        self.assertEqual(len(books.get_all_books()), 50)       # nothing was saved

    def test_duplicate_book_is_rejected(self):
        category = books.get_categories()[0]["id"]
        with self.assertRaises(ValueError):
            books.add_book("1984", "George Orwell", category, 1949, 1)

    def test_update_keeps_borrowed_copies(self):
        book_id, member_id = self.new_book(3), self.new_member()
        loans.borrow_book(book_id, member_id, self.admin["id"])
        category = books.get_categories()[0]["id"]
        books.update_book(book_id, "A Brand New Book", "Some Author", category, 2021, 5)
        book = books.get_book(book_id)
        self.assertEqual((book["copies_total"], book["copies_available"]), (5, 4))
        with self.assertRaises(ValueError):                    # 1 copy is out, total cannot be 0
            books.update_book(book_id, "A Brand New Book", "Some Author", category, 2021, 0)
        self.assert_copies_consistent()

    def test_delete_rules(self):
        book_id = self.new_book()
        books.delete_book(book_id)
        self.assertIsNone(books.get_book(book_id))
        borrowed_before = self.query("SELECT book_id FROM loans LIMIT 1")[0][0]
        with self.assertRaises(ValueError):                    # has loan history
            books.delete_book(borrowed_before)


class TestMembers(DatabaseTestCase):
    def test_search(self):
        self.assertEqual(len(members.get_all_members()), 20)
        self.assertEqual(members.search_members("ahmed")[0]["name"], "Ahmed Hassan")
        self.assertEqual(len(members.search_members("example.com")), 20)

    def test_add_validation(self):
        for name, phone, email in [("", "01012345678", None), ("Ok", "abc", None), ("Ok", "01012345678", "not-an-email")]:
            with self.assertRaises(ValueError):
                members.add_member(name, phone, email)

    def test_empty_email_is_allowed_more_than_once(self):
        members.add_member("First", "", "")
        members.add_member("Second", "", "")                   # two NULL emails must not clash
        self.assertEqual(len(members.search_members("First")), 1)

    def test_duplicate_email_is_rejected(self):
        members.add_member("First", "", "same@example.com")
        with self.assertRaises(ValueError):
            members.add_member("Second", "", "SAME@example.com")

    def test_update_and_delete(self):
        member_id = members.add_member("Old Name", "", "")
        members.update_member(member_id, "New Name", "01099999999", "new@example.com")
        self.assertEqual(members.get_member(member_id)["name"], "New Name")
        members.delete_member(member_id)
        self.assertIsNone(members.get_member(member_id))
        with_loans = self.query("SELECT member_id FROM loans LIMIT 1")[0][0]
        with self.assertRaises(ValueError):
            members.delete_member(with_loans)


class TestLoans(DatabaseTestCase):
    def test_fine_calculation(self):
        today = date.today()
        self.assertEqual(loans.days_overdue((today + timedelta(days=3)).isoformat()), 0)
        self.assertEqual(loans.calculate_fine((today - timedelta(days=5)).isoformat()), 10.0)
        self.assertEqual(loans.calculate_fine("2026-01-01", "2026-01-11"), 20.0)   # returned 10 days late
        self.assertEqual(loans.calculate_fine("2026-01-10", "2026-01-05"), 0.0)    # returned early

    def test_borrow_and_return(self):
        book_id, member_id = self.new_book(2), self.new_member()
        result = loans.borrow_book(book_id, member_id, self.admin["id"])
        expected_due = (date.today() + timedelta(days=14)).isoformat()
        self.assertEqual(result["due_date"], expected_due)
        self.assertEqual(books.get_book(book_id)["copies_available"], 1)
        outcome = loans.return_book(result["loan_id"])
        self.assertEqual(outcome, {"days_late": 0, "fine": 0.0})
        self.assertEqual(books.get_book(book_id)["copies_available"], 2)
        self.assert_copies_consistent()

    def test_cannot_borrow_without_free_copy(self):
        book_id = self.new_book(1)
        first, second = self.new_member("First"), self.new_member("Second")
        loans.borrow_book(book_id, first, self.admin["id"])
        with self.assertRaises(ValueError):
            loans.borrow_book(book_id, second, self.admin["id"])
        self.assertEqual(books.get_book(book_id)["copies_available"], 0)   # never negative
        self.assert_copies_consistent()

    def test_same_member_cannot_take_same_book_twice(self):
        book_id, member_id = self.new_book(3), self.new_member()
        loans.borrow_book(book_id, member_id, self.admin["id"])
        with self.assertRaises(ValueError):
            loans.borrow_book(book_id, member_id, self.admin["id"])

    def test_member_loan_limit(self):
        member_id = self.new_member()
        for number in range(5):
            loans.borrow_book(self.new_book(1, f"Limit Book {number}"), member_id, self.admin["id"])
        with self.assertRaises(ValueError):
            loans.borrow_book(self.new_book(1, "Limit Book 6"), member_id, self.admin["id"])
        self.assert_copies_consistent()

    def test_member_with_overdue_book_is_blocked(self):
        overdue = loans.get_overdue_loans()[0]
        member_id = self.query("SELECT member_id FROM loans WHERE id = ?", (overdue["id"],))[0][0]
        with self.assertRaises(ValueError):
            loans.borrow_book(self.new_book(1), member_id, self.admin["id"])

    def test_invalid_book_or_member(self):
        with self.assertRaises(ValueError):
            loans.borrow_book(None, self.new_member(), self.admin["id"])
        with self.assertRaises(ValueError):
            loans.borrow_book(self.new_book(), None, self.admin["id"])
        with self.assertRaises(ValueError):
            loans.borrow_book(99999, self.new_member(), self.admin["id"])

    def test_return_twice_is_rejected(self):
        result = loans.borrow_book(self.new_book(), self.new_member(), self.admin["id"])
        loans.return_book(result["loan_id"])
        with self.assertRaises(ValueError):
            loans.return_book(result["loan_id"])
        with self.assertRaises(ValueError):
            loans.return_book(99999)

    def test_returning_a_late_book_charges_a_fine(self):
        late = loans.get_overdue_loans()[0]
        outcome = loans.return_book(late["id"])
        self.assertEqual(outcome["days_late"], late["days_late"])
        self.assertEqual(outcome["fine"], late["days_late"] * 2.0)
        self.assert_copies_consistent()

    def test_listing_filters(self):
        everything = loans.get_loans("all")
        self.assertEqual(len(everything), 100)
        self.assertEqual(len(loans.get_loans("active")), 15)
        self.assertEqual(len(loans.get_loans("overdue")), 8)
        self.assertEqual(len(loans.get_loans("returned")), 85)
        self.assertTrue(all(l["status"] == "Overdue" and l["fine"] > 0 for l in loans.get_loans("overdue")))
        first_book = everything[0]["book"]
        self.assertTrue(all(first_book.lower() in l["book"].lower() or first_book.lower() in l["member"].lower()
                            for l in loans.get_loans("all", first_book)))

    def test_failed_borrow_changes_nothing(self):
        book_id = self.new_book(1)
        loans_before = len(loans.get_loans("all"))
        with self.assertRaises(ValueError):
            loans.borrow_book(book_id, 99999, self.admin["id"])
        self.assertEqual(len(loans.get_loans("all")), loans_before)
        self.assertEqual(books.get_book(book_id)["copies_available"], 1)


class TestReportsAndDashboard(DatabaseTestCase):
    def test_every_report_runs_and_has_matching_columns(self):
        for report in reports.REPORTS:
            rows = reports.run_report(report["key"])
            self.assertGreater(len(rows), 0, report["title"])
            for row in rows:
                self.assertEqual(len(row), len(report["columns"]), report["title"])
        with self.assertRaises(ValueError):
            reports.run_report("does-not-exist")

    def test_report_numbers_agree_with_the_data(self):
        self.assertEqual(sum(r[1] for r in reports.run_report("per_month")), 100)
        per_category = reports.run_report("per_category")
        self.assertEqual(sum(r[1] for r in per_category), 50)
        self.assertEqual(sum(r[4] for r in per_category), 100)
        self.assertEqual(len(reports.run_report("overdue")), 8)
        ranking = [r[3] for r in reports.run_report("most_borrowed")]
        self.assertEqual(ranking, sorted(ranking, reverse=True))

    def test_dashboard_stats(self):
        stats = dashboard.get_stats()
        self.assertEqual((stats["titles"], stats["members"], stats["active_loans"], stats["overdue"]),
                         (50, 20, 15, 8))
        self.assertEqual(len(dashboard.get_recent_loans(5)), 5)
        self.assertEqual(len(dashboard.get_overdue_preview(3)), 3)


class TestExport(DatabaseTestCase):
    def test_csv_file(self):
        path = Path(self.tmp.name) / "out.csv"
        export.write_csv(path, ["Name", "Value"], [("Ahmed أحمد", 1), ("Sara", 2)])
        text = path.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(text[0], "Name,Value")
        self.assertIn("أحمد", text[1])


if __name__ == "__main__":
    unittest.main()
