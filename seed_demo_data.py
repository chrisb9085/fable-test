"""Populate budget.db with demo transactions.

Usage:
    python seed_demo_data.py            # generate a few months of random data
    python seed_demo_data.py --csv      # import data/sample_transactions.csv
    python seed_demo_data.py --csv path/to/file.csv
"""

import csv
import random
import sys
from datetime import date, timedelta

from src.data.database import Database

DEFAULT_CSV = "data/sample_transactions.csv"

random.seed(7)

EXPENSES = [
    ("Groceries", ["Walmart", "Trader Joe's", "Publix", "Costco"], "Debit Card", (25, 140)),
    ("Dining Out", ["Chipotle", "Local Diner", "Pizza Night", "Sushi Bar"], "Credit Card", (12, 65)),
    ("Transportation", ["Gas Station", "Uber", "Metro Card"], "Credit Card", (8, 60)),
    ("Utilities", ["Electric Bill", "Water Bill", "Internet"], "Bank Transfer", (40, 130)),
    ("Entertainment", ["Movie Tickets", "Concert", "Steam"], "Credit Card", (10, 80)),
    ("Subscriptions", ["Netflix", "Spotify", "iCloud"], "Credit Card", (5, 20)),
    ("Shopping", ["Amazon", "Target", "Best Buy"], "Credit Card", (15, 200)),
    ("Health", ["Pharmacy", "Gym Membership"], "Debit Card", (10, 70)),
]


def seed(db: Database, months: int = 5) -> int:
    count = 0
    today = date.today()
    start = (today.replace(day=1) - timedelta(days=months * 31)).replace(day=1)

    # Monthly salary and rent
    cursor = start
    while cursor <= today:
        db.add_transaction(cursor.isoformat(), "Salary", "Monthly paycheck", "Bank Transfer", 4200, "income")
        db.add_transaction(cursor.isoformat(), "Rent", "Apartment rent", "Bank Transfer", 1450, "expense")
        count += 2
        cursor = (cursor + timedelta(days=32)).replace(day=1)

    # Everyday spending
    day = start
    while day <= today:
        for _ in range(random.randint(0, 3)):
            category, merchants, method, (low, high) = random.choice(EXPENSES)
            db.add_transaction(
                day.isoformat(),
                category,
                random.choice(merchants),
                method,
                round(random.uniform(low, high), 2),
                "expense",
            )
            count += 1
        day += timedelta(days=random.randint(1, 3))

    # Occasional side income
    for _ in range(months):
        offset = random.randint(0, (today - start).days)
        db.add_transaction(
            (start + timedelta(days=offset)).isoformat(),
            "Freelance",
            "Side project payment",
            "Bank Transfer",
            round(random.uniform(150, 600), 2),
            "income",
        )
        count += 1

    return count


def load_csv(db: Database, path: str = DEFAULT_CSV) -> int:
    """Import transactions from a CSV with columns:
    date, category, description, payment_method, amount, transaction_type."""
    count = 0
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            db.add_transaction(
                row["date"],
                row["category"],
                row.get("description", ""),
                row.get("payment_method", "Other"),
                float(row["amount"]),
                row["transaction_type"],
            )
            count += 1
    return count


if __name__ == "__main__":
    db = Database()
    if "--csv" in sys.argv:
        args = [a for a in sys.argv[1:] if a != "--csv"]
        path = args[0] if args else DEFAULT_CSV
        n = load_csv(db, path)
        print(f"Imported {n} transactions from {path} into {db.path}")
    else:
        n = seed(db)
        print(f"Inserted {n} demo transactions into {db.path}")
    db.close()
