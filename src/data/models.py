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
    "Credit Payment",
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

# Expenses charged to this payment method grow the credit card balance owed
# instead of drawing down cash.
CREDIT_PAYMENT_METHOD = "Credit Card"

# Expenses in this category are money moved from cash to the card issuer: they
# reduce both the cash balance and the credit card balance owed.
CREDIT_PAYMENT_CATEGORY = "Credit Payment"

TRANSACTION_TYPES = ["expense", "income"]


@dataclass
class Transaction:
    """A single income or expense entry.

    Amounts are stored signed: negative for expenses, positive for income.

    Cash and credit are tracked as two separate balances. An expense charged to
    a Credit Card does not move cash; it adds to the credit balance owed. A
    "Credit Payment" expense (paid from cash) draws down both: cash goes down
    and the card balance owed goes down with it. See Database.balance and
    Database.credit_balance.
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
