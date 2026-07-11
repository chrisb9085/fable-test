"""Modal dialogs."""

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLineEdit,
)

from src.data.models import CATEGORIES, PAYMENT_METHODS, Transaction


class TransactionDialog(QDialog):
    """Add/edit form for a single transaction."""

    def __init__(self, parent=None, transaction: Transaction | None = None):
        super().__init__(parent)
        self.setWindowTitle("Edit Transaction" if transaction else "Add Transaction")
        self.setMinimumWidth(380)

        form = QFormLayout(self)
        form.setVerticalSpacing(10)

        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")

        self.type_combo = QComboBox()
        self.type_combo.addItems(["expense", "income"])

        self.category_combo = QComboBox()
        self.category_combo.setEditable(True)
        self.category_combo.addItems(CATEGORIES)

        self.description_edit = QLineEdit()
        self.description_edit.setPlaceholderText("e.g. Walmart")

        self.payment_combo = QComboBox()
        self.payment_combo.setEditable(True)
        self.payment_combo.addItems(PAYMENT_METHODS)

        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(0.01, 1_000_000_000)
        self.amount_spin.setDecimals(2)
        self.amount_spin.setPrefix("$ ")
        self.amount_spin.setValue(10.00)

        form.addRow("Date", self.date_edit)
        form.addRow("Type", self.type_combo)
        form.addRow("Category", self.category_combo)
        form.addRow("Description", self.description_edit)
        form.addRow("Payment method", self.payment_combo)
        form.addRow("Amount", self.amount_spin)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setObjectName("primaryButton")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

        if transaction:
            self.date_edit.setDate(QDate.fromString(transaction.date, "yyyy-MM-dd"))
            self.type_combo.setCurrentText(transaction.transaction_type)
            self.category_combo.setCurrentText(transaction.category)
            self.description_edit.setText(transaction.description)
            self.payment_combo.setCurrentText(transaction.payment_method)
            self.amount_spin.setValue(transaction.display_amount)

    def values(self) -> dict:
        return {
            "date_str": self.date_edit.date().toString("yyyy-MM-dd"),
            "category": self.category_combo.currentText().strip() or "Other",
            "description": self.description_edit.text().strip(),
            "payment_method": self.payment_combo.currentText().strip() or "Other",
            "amount": self.amount_spin.value(),
            "transaction_type": self.type_combo.currentText(),
        }
