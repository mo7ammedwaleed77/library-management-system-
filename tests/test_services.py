"""Automatic tests for the services layer.

Run from the project folder:   python -m unittest discover -s tests -v
Every test uses a TEMPORARY copy of the database, so library.db is never touched.
"""
import contextlib
import io
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config                             # noqa: E402
from database import db                       # noqa: E402
from database.seed_data import seed           # noqa: E402
from database.db import get_connection        # noqa: E402
from services import auth, books, dashboard, export, loans, members, reports, requests as book_requests, wallet  # noqa: E402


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


class TestVisitors(DatabaseTestCase):
    """Visitors sign up themselves and get a limited 'member' account."""

    def sign_up(self, username="visitor2", email="v2@example.com", **overrides):
        data = dict(full_name="Visitor Two", phone="01055556666", email=email, username=username,
                    password="secret1", confirm_password="secret1")
        data.update(overrides)
        return auth.register_member(data["full_name"], data["phone"], data["email"], data["username"],
                                    data["password"], data["confirm_password"])

    def test_sign_up_creates_member_and_linked_login(self):
        before = len(members.get_all_members())
        self.sign_up()
        user = auth.login("visitor2", "secret1")
        self.assertEqual((user["role"], user["full_name"]), ("member", "Visitor Two"))
        self.assertIsNotNone(user["member_id"])
        self.assertEqual(len(members.get_all_members()), before + 1)
        member = members.get_member(user["member_id"])
        self.assertEqual((member["name"], member["has_account"]), ("Visitor Two", 1))

    def test_demo_visitor_account_exists_and_has_loans(self):
        user = auth.login("visitor", "visitor123")
        self.assertEqual(user["role"], "member")
        self.assertGreater(len(loans.get_loans("all", member_id=user["member_id"])), 0)

    def test_sign_up_validation(self):
        bad = [dict(full_name=""), dict(username="ab"), dict(password="123", confirm_password="123"),
               dict(confirm_password="different"), dict(email="not-an-email"), dict(phone="abc")]
        before = len(members.get_all_members())
        for overrides in bad:
            with self.assertRaises(ValueError, msg=str(overrides)):
                self.sign_up(**overrides)
        self.assertEqual(len(members.get_all_members()), before)          # nothing half-created

    def test_username_and_email_must_be_unique(self):
        self.sign_up()
        with self.assertRaises(ValueError):
            self.sign_up(email="other@example.com")                        # same username
        with self.assertRaises(ValueError):
            self.sign_up(username="visitor3")                              # same email
        with self.assertRaises(ValueError):
            self.sign_up(username="ADMIN", email="x@example.com")          # taken by staff, any letter case
        with self.assertRaises(ValueError):
            self.sign_up(username="visitor3", email="ahmed.hassan@example.com")   # email of a sample member

    def test_failed_sign_up_leaves_no_member_behind(self):
        self.sign_up()
        before = len(members.get_all_members())
        with self.assertRaises(ValueError):
            self.sign_up(email="brand.new@example.com")                    # username taken -> rolled back
        self.assertEqual(len(members.get_all_members()), before)

    def test_sign_up_can_be_turned_off(self):
        with mock.patch.object(config, "ALLOW_SIGN_UP", False):
            with self.assertRaises(ValueError):
                self.sign_up()

    def test_staff_cannot_be_created_as_member_and_database_enforces_it(self):
        with self.assertRaises(ValueError):
            auth.create_user("fake", "secret1", "Fake Member", "member")
        conn = get_connection()
        try:
            with self.assertRaises(Exception):                             # CHECK constraint
                conn.execute("INSERT INTO users (username, password_hash, full_name, role) "
                             "VALUES ('x', 'h', 'X', 'member')")
        finally:
            conn.close()

    def test_login_ignores_letter_case_of_the_username(self):
        self.assertIsNotNone(auth.login("ADMIN", "admin123"))

    def test_visitor_sees_only_his_own_loans(self):
        user = auth.login("visitor", "visitor123")
        mine = loans.get_loans("all", member_id=user["member_id"])
        self.assertTrue(all(l["member"] == user["full_name"] for l in mine))
        self.assertLess(len(mine), 100)
        summary = loans.get_member_summary(user["member_id"])
        self.assertEqual(summary["total"], len(mine))
        self.assertEqual(summary["borrowed"], len([l for l in mine if l["status"] != "Returned"]))
        self.assertEqual(summary["fine_due"], sum(l["fine"] for l in mine))
        self.sign_up()
        newcomer = auth.login("visitor2", "secret1")
        self.assertEqual(loans.get_loans("all", member_id=newcomer["member_id"]), [])

    def test_new_visitor_can_borrow_at_the_desk(self):
        self.sign_up()
        member_id = auth.login("visitor2", "secret1")["member_id"]
        loans.borrow_book(self.new_book(1), member_id, self.admin["id"])
        self.assertEqual(loans.get_member_summary(member_id)["borrowed"], 1)

    def test_renaming_a_member_updates_the_login_name(self):
        self.sign_up()
        member_id = auth.login("visitor2", "secret1")["member_id"]
        members.update_member(member_id, "Renamed Visitor", "", "")
        self.assertEqual(auth.login("visitor2", "secret1")["full_name"], "Renamed Visitor")

    def test_deleting_a_member_deletes_his_login(self):
        self.sign_up()
        member_id = auth.login("visitor2", "secret1")["member_id"]
        members.delete_member(member_id)
        self.assertIsNone(auth.login("visitor2", "secret1"))

    def test_admin_can_see_and_delete_visitor_accounts(self):
        self.sign_up()
        accounts = {u["username"]: u for u in auth.list_users()}
        self.assertEqual(accounts["visitor2"]["role"], "member")
        auth.delete_user(accounts["visitor2"]["id"], self.admin["id"])
        self.assertIsNone(auth.login("visitor2", "secret1"))

    def test_change_own_password(self):
        user = auth.login("visitor", "visitor123")
        with self.assertRaises(ValueError):
            auth.change_own_password(user["id"], "wrong", "newpass1", "newpass1")
        with self.assertRaises(ValueError):
            auth.change_own_password(user["id"], "visitor123", "newpass1", "different")
        with self.assertRaises(ValueError):
            auth.change_own_password(user["id"], "visitor123", "123", "123")
        auth.change_own_password(user["id"], "visitor123", "newpass1", "newpass1")
        self.assertIsNone(auth.login("visitor", "visitor123"))
        self.assertIsNotNone(auth.login("visitor", "newpass1"))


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

    def test_member_with_wallet_balance_cannot_be_deleted(self):
        member_id = members.add_member("Wallet Owner", "", "")
        wallet.deposit(member_id, "15")
        with self.assertRaisesRegex(ValueError, "still has 15.00"):
            members.delete_member(member_id)
        self.assertIsNotNone(members.get_member(member_id))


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


class TestWallet(DatabaseTestCase):
    def _create_fine(self, member_id=None):
        member_id = member_id or self.new_member("Wallet Member")
        book_id = self.new_book(1, "Wallet Fine Book")
        result = loans.borrow_book(book_id, member_id, self.admin["id"])
        conn = get_connection()
        try:
            conn.execute("UPDATE loans SET due_date = ? WHERE id = ?",
                         ((date.today() - timedelta(days=5)).isoformat(), result["loan_id"]))
            conn.commit()
        finally:
            conn.close()
        loans.return_book(result["loan_id"])
        return member_id, result["loan_id"]

    def test_every_member_starts_with_an_empty_wallet(self):
        member_id = self.new_member("Empty Wallet")
        self.assertEqual(wallet.get_wallet(member_id)["balance"], 0.0)

    def test_deposit_adds_money_and_records_history(self):
        member_id = self.new_member("Deposit Member")
        result = wallet.deposit(member_id, "125.50")
        self.assertEqual(result, {"deposited": 125.5, "balance": 125.5})
        history = wallet.list_transactions(member_id)
        self.assertEqual(len(history), 1)
        self.assertEqual((history[0]["transaction_type"], history[0]["amount"]), ("top_up", 125.5))

    def test_deposit_rejects_invalid_amounts(self):
        member_id = self.new_member("Invalid Deposit")
        for amount in ("0", "-5", "abc", "1.234"):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                wallet.deposit(member_id, amount)
        self.assertEqual(wallet.get_wallet(member_id)["balance"], 0.0)

    def test_member_can_pay_part_of_a_fine(self):
        member_id, loan_id = self._create_fine()
        wallet.deposit(member_id, "20")
        payment = wallet.pay_fine(member_id, loan_id, "4.25")
        self.assertEqual(payment, {"paid": 4.25, "remaining_fine": 5.75, "balance": 15.75})
        fine = next(row for row in loans.get_loans("all", member_id=member_id) if row["id"] == loan_id)
        self.assertEqual((fine["fine"], fine["fine_paid_amount"], fine["fine_paid"]), (5.75, 4.25, False))
        history = wallet.list_transactions(member_id)
        self.assertEqual([row["transaction_type"] for row in history], ["fine_payment", "top_up"])

    def test_member_can_pay_fine_in_multiple_payments_until_settled(self):
        member_id, loan_id = self._create_fine()
        wallet.deposit(member_id, "20")
        wallet.pay_fine(member_id, loan_id, "3")
        payment = wallet.pay_fine(member_id, loan_id, "7")
        self.assertEqual(payment, {"paid": 7.0, "remaining_fine": 0.0, "balance": 10.0})
        fine = next(row for row in loans.get_loans("all", member_id=member_id) if row["id"] == loan_id)
        self.assertEqual(fine["fine"], 0.0)
        self.assertTrue(fine["fine_paid"])

    def test_partial_payment_before_return_leaves_only_the_unpaid_amount(self):
        member_id = self.new_member("Still Borrowing")
        book_id = self.new_book(1, "Still Borrowed Fine Book")
        result = loans.borrow_book(book_id, member_id, self.admin["id"])
        conn = get_connection()
        try:
            conn.execute("UPDATE loans SET due_date = ? WHERE id = ?",
                         ((date.today() - timedelta(days=5)).isoformat(), result["loan_id"]))
            conn.commit()
        finally:
            conn.close()
        wallet.deposit(member_id, "20")
        payment = wallet.pay_fine(member_id, result["loan_id"], "4")
        self.assertEqual(payment["remaining_fine"], 6.0)
        returned = loans.return_book(result["loan_id"])
        self.assertEqual(returned["fine"], 6.0)
        row = next(item for item in loans.get_loans("all", member_id=member_id)
                   if item["id"] == result["loan_id"])
        self.assertEqual(row["fine"], 6.0)

    def test_payment_cannot_exceed_wallet_balance_or_fine(self):
        member_id, loan_id = self._create_fine()
        with self.assertRaisesRegex(ValueError, "Insufficient wallet balance"):
            wallet.pay_fine(member_id, loan_id, "1")
        wallet.deposit(member_id, "20")
        with self.assertRaisesRegex(ValueError, "cannot exceed the outstanding fine"):
            wallet.pay_fine(member_id, loan_id, "10.01")
        self.assertEqual(wallet.get_wallet(member_id)["balance"], 20.0)

    def test_member_cannot_pay_another_members_fine(self):
        owner, loan_id = self._create_fine()
        other = self.new_member("Other Wallet")
        wallet.deposit(other, "50")
        with self.assertRaisesRegex(ValueError, "does not belong"):
            wallet.pay_fine(other, loan_id, "1")
        self.assertEqual(wallet.get_wallet(other)["balance"], 50.0)

    def test_fully_paid_accrued_fine_does_not_block_renewal_checks(self):
        member_id, loan_id = self._create_fine()
        wallet.deposit(member_id, "20")
        wallet.pay_fine(member_id, loan_id, "10")
        conn = get_connection()
        try:
            row = conn.execute("SELECT fine_paid_amount FROM loans WHERE id = ?", (loan_id,)).fetchone()
            self.assertEqual(row["fine_paid_amount"], 10.0)
        finally:
            conn.close()


class TestBookRequests(DatabaseTestCase):
    def test_accepted_request_stays_visible_for_24_hours_after_loans_are_created(self):
        member_id = self.new_member()
        book_id = self.new_book(copies=2)
        book_requests.create_request(member_id, book_id, 2)
        request_id = book_requests.list_requests(member_id)[0]["id"]

        book_requests.decide_request(request_id, self.admin["id"], "accepted")

        rows = book_requests.list_requests(member_id)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "accepted")
        self.assertIsNotNone(rows[0]["reviewed_date"])
        self.assertEqual(book_requests.request_time_left(rows[0]["status"], rows[0]["reviewed_date"]), "24:00:00")
        self.assertEqual(self.query("SELECT id FROM book_requests WHERE id = ?", (request_id,))[0][0], request_id)
        self.assertEqual(self.query(
            "SELECT COUNT(*) FROM loans WHERE member_id = ? AND book_id = ? AND return_date IS NULL",
            (member_id, book_id),
        )[0][0], 2)
        self.assertEqual(books.get_book(book_id)["copies_available"], 0)
        self.assert_copies_consistent()

    def test_rejected_request_stays_visible_for_24_hours_without_creating_loans(self):
        member_id = self.new_member()
        book_id = self.new_book(copies=2)
        book_requests.create_request(member_id, book_id, 1)
        request_id = book_requests.list_requests(member_id)[0]["id"]
        loans_before = self.query("SELECT COUNT(*) FROM loans")[0][0]

        book_requests.decide_request(request_id, self.admin["id"], "rejected")

        rows = book_requests.list_requests(member_id)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "rejected")
        self.assertIsNotNone(rows[0]["reviewed_date"])
        self.assertEqual(self.query("SELECT id FROM book_requests WHERE id = ?", (request_id,))[0][0], request_id)
        self.assertEqual(self.query("SELECT COUNT(*) FROM loans")[0][0], loans_before)
        self.assertEqual(books.get_book(book_id)["copies_available"], 2)

    def test_failed_acceptance_keeps_pending_request(self):
        member_id = self.new_member("Requesting Member")
        other_member_id = self.new_member("Other Member")
        book_id = self.new_book(copies=2)
        book_requests.create_request(member_id, book_id, 2)
        request_id = book_requests.list_requests(member_id)[0]["id"]
        loans.borrow_book(book_id, other_member_id, self.admin["id"])

        with self.assertRaises(ValueError):
            book_requests.decide_request(request_id, self.admin["id"], "accepted")

        rows = book_requests.list_requests(member_id)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "pending")
        self.assertIsNone(rows[0]["reviewed_date"])
        self.assertEqual(self.query("SELECT id FROM book_requests WHERE id = ?", (request_id,))[0][0], request_id)
        self.assert_copies_consistent()

    def test_decided_request_is_deleted_after_24_hours(self):
        member_id = self.new_member()
        book_id = self.new_book()
        book_requests.create_request(member_id, book_id, 1)
        request_id = book_requests.list_requests(member_id)[0]["id"]
        book_requests.decide_request(request_id, self.admin["id"], "rejected")
        old_reviewed_date = (datetime.now() - timedelta(hours=24, seconds=1)).isoformat(timespec="seconds")
        conn = get_connection()
        try:
            conn.execute("UPDATE book_requests SET reviewed_date = ? WHERE id = ?", (old_reviewed_date, request_id))
            conn.commit()
        finally:
            conn.close()

        self.assertEqual(book_requests.list_requests(member_id), [])
        self.assertEqual(self.query("SELECT id FROM book_requests WHERE id = ?", (request_id,)), [])

    def test_pending_request_is_not_deleted_even_when_it_is_old(self):
        member_id = self.new_member()
        book_id = self.new_book()
        book_requests.create_request(member_id, book_id, 1)
        request_id = book_requests.list_requests(member_id)[0]["id"]
        conn = get_connection()
        try:
            conn.execute("UPDATE book_requests SET request_date = '2000-01-01' WHERE id = ?", (request_id,))
            conn.commit()
        finally:
            conn.close()

        rows = book_requests.list_requests(member_id)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "pending")
        self.assertEqual(self.query("SELECT id FROM book_requests WHERE id = ?", (request_id,))[0][0], request_id)

    def test_expired_cleanup_ignores_pending_but_removes_decided_requests(self):
        member_id = self.new_member()
        book_id = self.new_book(copies=3)
        book_requests.create_request(member_id, book_id, 1)
        pending_id = book_requests.list_requests(member_id)[0]["id"]
        book_requests.create_request(self.new_member("Second Member"), book_id, 1)
        rejected = book_requests.list_requests()[0]
        book_requests.decide_request(rejected["id"], self.admin["id"], "rejected")
        expired_reviewed_date = (datetime.now() - timedelta(hours=25)).isoformat(timespec="seconds")
        conn = get_connection()
        try:
            conn.execute("UPDATE book_requests SET reviewed_date = ? WHERE id = ?",
                         (expired_reviewed_date, rejected["id"]))
            conn.commit()
        finally:
            conn.close()
        self.assertEqual(book_requests.cleanup_expired_requests(), 1)
        remaining = book_requests.list_requests()
        self.assertEqual([row["id"] for row in remaining], [pending_id])

    def test_request_countdown_formats_remaining_time(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        reviewed = (now - timedelta(hours=1, minutes=2, seconds=3)).isoformat()
        self.assertEqual(book_requests.request_time_left("accepted", reviewed, now), "22:57:57")
        self.assertEqual(book_requests.request_time_left("pending", None, now), "Waiting for decision")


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
