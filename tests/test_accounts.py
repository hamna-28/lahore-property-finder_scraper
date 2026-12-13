import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import HTTPException

import app.database as database
import app.routes.accounts as accounts


class AccountCreditTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database_path = database.DATABASE_PATH
        database.DATABASE_PATH = Path(self.temp_dir.name) / "test.sqlite3"
        database.initialize_database()
        self.user, _ = accounts.create_account(
            "Test User",
            "test@example.com",
            "correct horse battery",
        )
        accounts.activate_free_plan(self.user["id"])

    def tearDown(self):
        database.DATABASE_PATH = self.original_database_path
        self.temp_dir.cleanup()

    def test_failed_search_releases_credit_without_transaction(self):
        reservation = accounts.reserve_search_credit(self.user["id"])

        accounts.finish_search_credit(reservation, successful=False)

        self.assertEqual(accounts.credits_for_user(self.user["id"])["available"], 5)
        history = accounts.credit_history(self.user["id"], 10)
        self.assertEqual([item["transaction_type"] for item in history], ["plan_grant"])

    def test_successful_search_charges_exactly_one_credit(self):
        reservation = accounts.reserve_search_credit(self.user["id"])

        accounts.finish_search_credit(reservation, successful=True)

        self.assertEqual(accounts.credits_for_user(self.user["id"])["available"], 4)
        self.assertEqual(accounts.credits_for_user(self.user["id"])["used"], 1)
        history = accounts.credit_history(self.user["id"], 10)
        self.assertEqual(history[0]["transaction_type"], "search")
        self.assertEqual(history[0]["amount"], -1)

    def test_only_one_request_can_reserve_the_last_credit(self):
        with database.transaction() as connection:
            connection.execute(
                "UPDATE subscriptions SET remaining_credits = 1 WHERE user_id = ?",
                (self.user["id"],),
            )

        def reserve():
            try:
                return accounts.reserve_search_credit(self.user["id"])
            except HTTPException as error:
                return error.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: reserve(), range(2)))

        reservations = [value for value in outcomes if isinstance(value, str)]
        rejected = [value for value in outcomes if isinstance(value, int)]
        self.assertEqual(len(reservations), 1)
        self.assertEqual(rejected, [402])

        accounts.finish_search_credit(reservations[0], successful=False)
        self.assertEqual(accounts.credits_for_user(self.user["id"])["available"], 1)

    def test_expired_or_missing_plan_cannot_reserve_search(self):
        with database.transaction() as connection:
            connection.execute(
                "UPDATE subscriptions SET expiry_date = '2000-01-01T00:00:00+00:00' WHERE user_id = ?",
                (self.user["id"],),
            )

        with self.assertRaises(HTTPException) as error:
            accounts.reserve_search_credit(self.user["id"])

        self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
