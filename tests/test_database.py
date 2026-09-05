"""Unit tests for the SQLite storage layer. Run with: python -m unittest discover tests"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data.database import Database  # noqa: E402


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = Database(self.path)

    def tearDown(self):
        self.db.close()
        os.unlink(self.path)

    def test_add_and_signed_amounts(self):
        expense = self.db.add_transaction("2026-07-01", "Groceries", "Walmart", "Debit Card", 52.31, "expense")
        income = self.db.add_transaction("2026-07-01", "Salary", "Paycheck", "Bank Transfer", 4200, "income")
        self.assertLess(expense.amount, 0)
        self.assertGreater(income.amount, 0)
        self.assertAlmostEqual(self.db.balance(), 4200 - 52.31, places=2)

    def test_update_and_delete(self):
        t = self.db.add_transaction("2026-07-01", "Groceries", "Walmart", "Cash", 10, "expense")
        self.db.update_transaction(t.id, "2026-07-02", "Dining Out", "Diner", "Cash", 25, "expense")
        updated = self.db.get_transaction(t.id)
        self.assertEqual(updated.category, "Dining Out")
        self.assertAlmostEqual(updated.amount, -25)
        self.db.delete_transaction(t.id)
        self.assertIsNone(self.db.get_transaction(t.id))

    def test_filters(self):
        self.db.add_transaction("2026-07-01", "Groceries", "Walmart", "Debit Card", 50, "expense")
        self.db.add_transaction("2026-07-05", "Shopping", "Amazon", "Credit Card", 30, "expense")
        self.db.add_transaction("2026-06-15", "Salary", "Paycheck", "Bank Transfer", 1000, "income")

        self.assertEqual(len(self.db.list_transactions(search="amazon")), 1)
        self.assertEqual(len(self.db.list_transactions(category="Groceries")), 1)
        self.assertEqual(len(self.db.list_transactions(transaction_type="income")), 1)
        self.assertEqual(
            len(self.db.list_transactions(start_date="2026-07-01", end_date="2026-07-31")), 2
        )
        self.assertEqual(len(self.db.list_transactions(limit=2)), 2)

    def test_credit_card_expense_skips_cash_balance(self):
        self.db.add_transaction("2026-07-01", "Salary", "Paycheck", "Bank Transfer", 1000, "income")
        self.db.add_transaction("2026-07-02", "Shopping", "Amazon", "Credit Card", 200, "expense")
        self.db.add_transaction("2026-07-03", "Groceries", "Publix", "Debit Card", 50, "expense")

        # The card charge leaves cash untouched and shows up as money owed.
        self.assertAlmostEqual(self.db.balance(), 950)
        self.assertAlmostEqual(self.db.credit_balance(), 200)

    def test_credit_payment_reduces_both_balances(self):
        self.db.add_transaction("2026-07-01", "Salary", "Paycheck", "Bank Transfer", 1000, "income")
        self.db.add_transaction("2026-07-02", "Shopping", "Amazon", "Credit Card", 200, "expense")
        self.db.add_transaction(
            "2026-07-15", "Credit Payment", "Card payoff", "Bank Transfer", 120, "expense"
        )

        self.assertAlmostEqual(self.db.balance(), 880)
        self.assertAlmostEqual(self.db.credit_balance(), 80)

    def test_credit_payment_recorded_against_the_card_still_pays_it_down(self):
        """A payment logged with payment_method 'Credit Card' is the card being
        settled, not a new charge — it must not add to the balance owed."""
        self.db.add_transaction("2026-07-02", "Shopping", "Amazon", "Credit Card", 200, "expense")
        self.db.add_transaction(
            "2026-07-15", "Credit Payment", "Card payoff", "Credit Card", 200, "expense"
        )

        self.assertAlmostEqual(self.db.credit_balance(), 0)
        self.assertAlmostEqual(self.db.balance(), -200)

    def test_credit_balance_ignores_income_and_other_methods(self):
        self.db.add_transaction("2026-07-01", "Salary", "Paycheck", "Credit Card", 500, "income")
        self.db.add_transaction("2026-07-02", "Groceries", "Publix", "Debit Card", 50, "expense")

        self.assertAlmostEqual(self.db.credit_balance(), 0)
        self.assertAlmostEqual(self.db.balance(), 450)

    def test_totals_and_breakdown(self):
        self.db.add_transaction("2026-07-01", "Groceries", "Walmart", "Debit Card", 50, "expense")
        self.db.add_transaction("2026-07-02", "Groceries", "Publix", "Debit Card", 30, "expense")
        self.db.add_transaction("2026-07-03", "Dining Out", "Diner", "Cash", 20, "expense")
        self.db.add_transaction("2026-07-04", "Salary", "Paycheck", "Bank Transfer", 500, "income")

        totals = self.db.totals("2026-07-01", "2026-07-31")
        self.assertAlmostEqual(totals["income"], 500)
        self.assertAlmostEqual(totals["expenses"], 100)
        self.assertAlmostEqual(totals["net"], 400)

        breakdown = self.db.category_breakdown("2026-07-01", "2026-07-31")
        self.assertEqual(breakdown[0], ("Groceries", 80.0))
        self.assertEqual(breakdown[1], ("Dining Out", 20.0))

    def test_totals_split_cash_outflow_from_credit_charges(self):
        self.db.add_transaction("2026-07-01", "Salary", "Paycheck", "Bank Transfer", 1000, "income")
        self.db.add_transaction("2026-07-02", "Shopping", "Amazon", "Credit Card", 200, "expense")
        self.db.add_transaction("2026-07-03", "Groceries", "Publix", "Debit Card", 80, "expense")
        self.db.add_transaction(
            "2026-07-15", "Credit Payment", "Card payoff", "Bank Transfer", 120, "expense"
        )

        totals = self.db.totals("2026-07-01", "2026-07-31")
        # Everything spent, however funded
        self.assertAlmostEqual(totals["expenses"], 400)
        # Cash that actually left: groceries + the card payment, not the charge
        self.assertAlmostEqual(totals["cash_outflow"], 200)
        self.assertAlmostEqual(totals["credit_charges"], 200)
        self.assertAlmostEqual(totals["credit_payments"], 120)
        # Net is cash-based, so it reconciles with the current balance
        self.assertAlmostEqual(totals["net"], 800)
        self.assertAlmostEqual(totals["net"], self.db.balance())

    def test_totals_cash_and_credit_never_double_count(self):
        """Cash outflow and credit charges are disjoint: a transaction lands in
        exactly one, so the bar chart's series can never overstate a month."""
        self.db.add_transaction("2026-07-02", "Shopping", "Amazon", "Credit Card", 200, "expense")
        self.db.add_transaction("2026-07-03", "Groceries", "Publix", "Debit Card", 80, "expense")
        self.db.add_transaction(
            "2026-07-15", "Credit Payment", "Card payoff", "Bank Transfer", 120, "expense"
        )

        totals = self.db.totals()
        self.assertAlmostEqual(
            totals["expenses"], totals["cash_outflow"] + totals["credit_charges"]
        )
        # The card payment sits inside cash outflow, not alongside it
        self.assertAlmostEqual(totals["cash_outflow"], 200)
        self.assertAlmostEqual(totals["credit_payments"], 120)

    def test_partial_credit_payment_reports_cash_that_actually_left(self):
        """Paying less than the full balance: the KPI reports what left the
        account this period, not the amount originally charged."""
        self.db.add_transaction("2026-07-02", "Shopping", "Amazon", "Credit Card", 200, "expense")
        self.db.add_transaction("2026-07-04", "Groceries", "Publix", "Debit Card", 80, "expense")
        self.db.add_transaction(
            "2026-07-15", "Credit Payment", "Card payment", "Bank Transfer", 120, "expense"
        )

        totals = self.db.totals("2026-07-01", "2026-07-31")
        self.assertAlmostEqual(totals["credit_payments"], 120)
        self.assertAlmostEqual(self.db.credit_balance(), 80)  # rest still owed
        # Credit payments are part of cash outflow, never additional to it
        self.assertLessEqual(totals["credit_payments"], totals["cash_outflow"])
        self.assertAlmostEqual(totals["cash_outflow"], 200)

    def test_credit_payment_counts_in_the_month_it_was_paid(self):
        """Buy in July on the card, pay in August: the cash leaves in August."""
        self.db.add_transaction("2026-07-02", "Shopping", "Amazon", "Credit Card", 200, "expense")
        self.db.add_transaction(
            "2026-08-10", "Credit Payment", "Card payment", "Bank Transfer", 200, "expense"
        )

        july = self.db.totals("2026-07-01", "2026-07-31")
        self.assertAlmostEqual(july["credit_payments"], 0)
        self.assertAlmostEqual(july["cash_outflow"], 0)
        self.assertAlmostEqual(july["credit_charges"], 200)

        august = self.db.totals("2026-08-01", "2026-08-31")
        self.assertAlmostEqual(august["credit_payments"], 200)
        self.assertAlmostEqual(august["cash_outflow"], 200)
        self.assertAlmostEqual(august["credit_charges"], 0)

    def test_monthly_summary_splits_cash_and_credit(self):
        self.db.add_transaction("2026-07-01", "Salary", "Paycheck", "Bank Transfer", 900, "income")
        self.db.add_transaction("2026-07-02", "Shopping", "Amazon", "Credit Card", 200, "expense")
        self.db.add_transaction("2026-07-03", "Groceries", "Publix", "Debit Card", 80, "expense")
        self.db.add_transaction(
            "2026-07-20", "Credit Payment", "Card payoff", "Bank Transfer", 50, "expense"
        )

        summary = self.db.monthly_summary(months=1, end_month="2026-07")
        month, income, cash_outflow, credit_charges = summary[-1]
        self.assertEqual(month, "2026-07")
        self.assertAlmostEqual(income, 900)
        self.assertAlmostEqual(cash_outflow, 130)  # groceries + card payment
        self.assertAlmostEqual(credit_charges, 200)

    def test_monthly_summary_end_month_and_months_with_data(self):
        self.db.add_transaction("2026-03-10", "Groceries", "Walmart", "Cash", 10, "expense")
        self.db.add_transaction("2026-05-10", "Groceries", "Walmart", "Cash", 20, "expense")
        self.db.add_transaction("2026-07-10", "Groceries", "Walmart", "Cash", 30, "expense")

        self.assertEqual(self.db.months_with_data(), ["2026-07", "2026-05", "2026-03"])

        # Window ending at May should include March and May but not July
        summary = self.db.monthly_summary(months=6, end_month="2026-05")
        months = [m for m, _, _, _ in summary]
        self.assertIn("2026-03", months)
        self.assertIn("2026-05", months)
        self.assertNotIn("2026-07", months)

    def test_monthly_summary_shape(self):
        from datetime import date

        today = date.today().isoformat()
        self.db.add_transaction(today, "Groceries", "Walmart", "Cash", 40, "expense")
        summary = self.db.monthly_summary(months=3)
        self.assertTrue(summary)
        month, income, cash_outflow, credit_charges = summary[-1]
        self.assertEqual(month, today[:7])
        self.assertAlmostEqual(cash_outflow, 40)
        self.assertAlmostEqual(credit_charges, 0)
        self.assertAlmostEqual(income, 0)


if __name__ == "__main__":
    unittest.main()
