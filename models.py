"""Transaction model and shared constants for the Budget Tracker."""

from dataclasses import dataclass
from typing import Optional

CATEGORIES = [
    "Groceries",
    "Dining Out",
    "Rent",
    "Utilities",
    "Transportation",
    "Entertainment",
    "Health",
    "Shopping",
    "Subscriptions",
    "Travel",
    "Education",
    "Salary",
    "Freelance",
    "Gifts",
    "Other",
]

PAYMENT_METHODS = [
    "Cash",
    "Debit Card",
    "Credit Card",
    "Bank Transfer",
    "Mobile Payment",
    "Check",
    "Other",
]

TRANSACTION_TYPES = ["expense", "income"]


@dataclass
class Transaction:
    """A single income or expense entry.

    Amounts are stored signed: negative for expenses, positive for income,
    so the account balance is simply SUM(amount).
    """

    id: Optional[int]
    date: str  # ISO format YYYY-MM-DD
    category: str
    description: str
    payment_method: str
    amount: float
    transaction_type: str  # "expense" | "income"

    @property
    def display_amount(self) -> float:
        """Magnitude of the transaction (always positive)."""
        return abs(self.amount)

    @staticmethod
    def signed_amount(amount: float, transaction_type: str) -> float:
        """Normalize a user-entered amount to the signed storage convention."""
        magnitude = abs(float(amount))
        return -magnitude if transaction_type == "expense" else magnitude
