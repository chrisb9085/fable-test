"""SQLite storage layer for the Budget Tracker."""

import sqlite3
from datetime import date, timedelta
from typing import Optional

from src.data.models import (
    CREDIT_PAYMENT_CATEGORY,
    CREDIT_PAYMENT_METHOD,
    Transaction,
)

DEFAULT_DB_PATH = "budget.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    payment_method TEXT NOT NULL DEFAULT '',
    amount REAL NOT NULL,
    transaction_type TEXT NOT NULL CHECK (transaction_type IN ('expense', 'income'))
);
CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);
CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category);
"""

# An expense charged to the card is funded by credit, not cash — with the one
# exception of a Credit Payment, which is cash leaving the account to pay the
# card down (some users record it against the card it settles).
_IS_CREDIT_CHARGE = (
    "transaction_type = 'expense' AND payment_method = ? AND category <> ?"
)


class Database:
    def __init__(self, path: str = DEFAULT_DB_PATH):
        self.path = path
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # ------------------------------------------------------------------ CRUD

    def add_transaction(
        self,
        date_str: str,
        category: str,
        description: str,
        payment_method: str,
        amount: float,
        transaction_type: str,
    ) -> Transaction:
        signed = Transaction.signed_amount(amount, transaction_type)
        cur = self._conn.execute(
            "INSERT INTO transactions (date, category, description, payment_method, amount, transaction_type) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (date_str, category, description, payment_method, signed, transaction_type),
        )
        self._conn.commit()
        return Transaction(
            cur.lastrowid, date_str, category, description, payment_method, signed, transaction_type
        )

    def add_transactions_bulk(self, rows: list[dict]) -> int:
        """Insert many transactions in one commit. Each row is a dict of the
        add_transaction keyword args (date_str, category, description,
        payment_method, amount, transaction_type). Returns the count inserted."""
        params = [
            (
                r["date_str"],
                r["category"],
                r["description"],
                r["payment_method"],
                Transaction.signed_amount(r["amount"], r["transaction_type"]),
                r["transaction_type"],
            )
            for r in rows
        ]
        if not params:
            return 0
        self._conn.executemany(
            "INSERT INTO transactions (date, category, description, payment_method, amount, transaction_type) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            params,
        )
        self._conn.commit()
        return len(params)

    def update_transaction(
        self,
        transaction_id: int,
        date_str: str,
        category: str,
        description: str,
        payment_method: str,
        amount: float,
        transaction_type: str,
    ) -> None:
        signed = Transaction.signed_amount(amount, transaction_type)
        self._conn.execute(
            "UPDATE transactions SET date=?, category=?, description=?, payment_method=?, "
            "amount=?, transaction_type=? WHERE id=?",
            (date_str, category, description, payment_method, signed, transaction_type, transaction_id),
        )
        self._conn.commit()

    def delete_transaction(self, transaction_id: int) -> None:
        self._conn.execute("DELETE FROM transactions WHERE id=?", (transaction_id,))
        self._conn.commit()

    def get_transaction(self, transaction_id: int) -> Optional[Transaction]:
        row = self._conn.execute(
            "SELECT * FROM transactions WHERE id=?", (transaction_id,)
        ).fetchone()
        return self._row_to_transaction(row) if row else None

    def list_transactions(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        transaction_type: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> list[Transaction]:
        query = "SELECT * FROM transactions WHERE 1=1"
        params: list = []
        if search:
            query += " AND (description LIKE ? OR category LIKE ? OR payment_method LIKE ?)"
            like = f"%{search}%"
            params += [like, like, like]
        if category:
            query += " AND category = ?"
            params.append(category)
        if transaction_type:
            query += " AND transaction_type = ?"
            params.append(transaction_type)
        if start_date:
            query += " AND date >= ?"
            params.append(start_date)
        if end_date:
            query += " AND date <= ?"
            params.append(end_date)
        query += " ORDER BY date DESC, id DESC"
        if limit:
            query += " LIMIT ?"
            params.append(int(limit))
        rows = self._conn.execute(query, params).fetchall()
        return [self._row_to_transaction(r) for r in rows]

    # ------------------------------------------------------------- summaries

    def balance(self) -> float:
        """Cash on hand: everything except expenses funded by the credit card.

        A Credit Payment expense is included here (it is cash leaving the
        account), so paying the card down reduces this balance.
        """
        row = self._conn.execute(
            f"SELECT COALESCE(SUM(amount), 0) AS bal FROM transactions "
            f"WHERE NOT ({_IS_CREDIT_CHARGE})",
            (CREDIT_PAYMENT_METHOD, CREDIT_PAYMENT_CATEGORY),
        ).fetchone()
        return row["bal"]

    def credit_balance(self) -> float:
        """Outstanding credit card balance owed (positive means money owed).

        Expenses charged to the card add to it; Credit Payment expenses,
        whatever they were paid with, subtract from it.
        """
        row = self._conn.execute(
            f"SELECT COALESCE(SUM("
            f"  CASE WHEN {_IS_CREDIT_CHARGE} THEN -amount "
            f"       WHEN transaction_type = 'expense' AND category = ? THEN amount "
            f"       ELSE 0 END"
            f"), 0) AS bal FROM transactions",
            (CREDIT_PAYMENT_METHOD, CREDIT_PAYMENT_CATEGORY, CREDIT_PAYMENT_CATEGORY),
        ).fetchone()
        return row["bal"]

    def totals(self, start_date: Optional[str] = None, end_date: Optional[str] = None) -> dict:
        """Spending figures for a date range, all positive magnitudes.

        Expenses are counted three ways, because a credit card splits *when you
        spend* from *when the money leaves*:

        - ``expenses``      — everything spent, however it was funded.
        - ``cash_outflow``  — cash that actually left: non-card expenses plus
                              Credit Payments. This is what moves `balance()`.
        - ``credit_charges``— new spending charged to the card. Not cash yet.

        ``expenses == cash_outflow + credit_charges`` — the two are disjoint, so
        they can be charted side by side without double-counting. A Credit
        Payment counts inside ``cash_outflow`` (it is cash leaving) and is also
        reported separately as ``credit_payments``. ``net`` is income minus cash
        outflow, so it reconciles with the current balance.
        """
        query = (
            "SELECT "
            "COALESCE(SUM(CASE WHEN transaction_type='income' THEN amount ELSE 0 END), 0) AS income, "
            "COALESCE(SUM(CASE WHEN transaction_type='expense' THEN -amount ELSE 0 END), 0) AS expenses, "
            f"COALESCE(SUM(CASE WHEN {_IS_CREDIT_CHARGE} THEN -amount ELSE 0 END), 0) AS credit_charges, "
            "COALESCE(SUM(CASE WHEN transaction_type='expense' AND category = ? "
            "THEN -amount ELSE 0 END), 0) AS credit_payments "
            "FROM transactions WHERE 1=1"
        )
        params: list = [CREDIT_PAYMENT_METHOD, CREDIT_PAYMENT_CATEGORY, CREDIT_PAYMENT_CATEGORY]
        if start_date:
            query += " AND date >= ?"
            params.append(start_date)
        if end_date:
            query += " AND date <= ?"
            params.append(end_date)
        row = self._conn.execute(query, params).fetchone()
        income, expenses = row["income"], row["expenses"]
        credit_charges, credit_payments = row["credit_charges"], row["credit_payments"]
        cash_outflow = expenses - credit_charges
        return {
            "income": income,
            "expenses": expenses,
            "cash_outflow": cash_outflow,
            "credit_charges": credit_charges,
            "credit_payments": credit_payments,
            "net": income - cash_outflow,
        }

    def category_breakdown(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        transaction_type: str = "expense",
    ) -> list[tuple[str, float]]:
        """Spending (or income) per category, largest first. Amounts are positive."""
        query = (
            "SELECT category, SUM(ABS(amount)) AS total FROM transactions "
            "WHERE transaction_type = ?"
        )
        params: list = [transaction_type]
        if start_date:
            query += " AND date >= ?"
            params.append(start_date)
        if end_date:
            query += " AND date <= ?"
            params.append(end_date)
        query += " GROUP BY category ORDER BY total DESC"
        rows = self._conn.execute(query, params).fetchall()
        return [(r["category"], r["total"]) for r in rows]

    def monthly_summary(
        self, months: int = 6, end_month: Optional[str] = None
    ) -> list[tuple[str, float, float, float]]:
        """(YYYY-MM, income, cash_outflow, credit_charges) for the `months`
        calendar months ending at `end_month` (YYYY-MM, default: current month),
        oldest first.

        Cash outflow and credit charges are disjoint, so the two never
        double-count the same transaction. See `totals` for the definitions.
        """
        if end_month:
            year, month = int(end_month[:4]), int(end_month[5:7])
            last = date(year, month, 1)
        else:
            last = date.today().replace(day=1)
        first = last
        for _ in range(months - 1):
            first = (first - timedelta(days=1)).replace(day=1)
        end = (last + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        rows = self._conn.execute(
            "SELECT substr(date, 1, 7) AS month, "
            "COALESCE(SUM(CASE WHEN transaction_type='income' THEN amount ELSE 0 END), 0) AS income, "
            "COALESCE(SUM(CASE WHEN transaction_type='expense' THEN -amount ELSE 0 END), 0) AS expenses, "
            f"COALESCE(SUM(CASE WHEN {_IS_CREDIT_CHARGE} THEN -amount ELSE 0 END), 0) AS credit_charges "
            "FROM transactions WHERE date >= ? AND date <= ? GROUP BY month ORDER BY month",
            (
                CREDIT_PAYMENT_METHOD,
                CREDIT_PAYMENT_CATEGORY,
                first.isoformat(),
                end.isoformat(),
            ),
        ).fetchall()
        by_month = {
            r["month"]: (r["income"], r["expenses"] - r["credit_charges"], r["credit_charges"])
            for r in rows
        }

        # Zero-fill months with no transactions so the window is always complete
        result = []
        cursor = first
        while cursor <= last:
            key = cursor.strftime("%Y-%m")
            income, cash_outflow, credit_charges = by_month.get(key, (0.0, 0.0, 0.0))
            result.append((key, income, cash_outflow, credit_charges))
            cursor = (cursor + timedelta(days=32)).replace(day=1)
        return result

    def months_with_data(self) -> list[str]:
        """Distinct YYYY-MM months that have transactions, newest first."""
        rows = self._conn.execute(
            "SELECT DISTINCT substr(date, 1, 7) AS month FROM transactions ORDER BY month DESC"
        ).fetchall()
        return [r["month"] for r in rows]

    def distinct_categories(self) -> list[str]:
        rows = self._conn.execute(
            "SELECT DISTINCT category FROM transactions ORDER BY category"
        ).fetchall()
        return [r["category"] for r in rows]

    # -------------------------------------------------------------- internal

    @staticmethod
    def _row_to_transaction(row: sqlite3.Row) -> Transaction:
        return Transaction(
            id=row["id"],
            date=row["date"],
            category=row["category"],
            description=row["description"],
            payment_method=row["payment_method"],
            amount=row["amount"],
            transaction_type=row["transaction_type"],
        )
