"""Populate budget.db with a few months of realistic demo transactions.

Usage: python seed_demo_data.py
"""

import random
from datetime import date, timedelta

from database import Database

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


if __name__ == "__main__":
    db = Database()
    n = seed(db)
    print(f"Inserted {n} demo transactions into {db.path}")
    db.close()
