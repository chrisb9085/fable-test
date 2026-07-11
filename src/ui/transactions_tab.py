"""Transactions tab: table, search/filters, and add/edit/delete actions."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.data.database import Database
from src.ui import theme
from src.ui.dialogs import TransactionDialog
from src.ui.widgets import format_money, money_color


class TransactionsTab(QWidget):
    data_changed = Signal()

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setObjectName("pageBody")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        # Filter bar
        filters = QHBoxLayout()
        filters.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search description, category, payment method…")
        self.search_edit.textChanged.connect(self.refresh)

        self.category_filter = QComboBox()
        self.category_filter.addItem("All categories")
        self.category_filter.currentIndexChanged.connect(self.refresh)

        self.type_filter = QComboBox()
        self.type_filter.addItems(["All types", "expense", "income"])
        self.type_filter.currentIndexChanged.connect(self.refresh)

        filters.addWidget(self.search_edit, stretch=1)
        filters.addWidget(self.category_filter)
        filters.addWidget(self.type_filter)
        layout.addLayout(filters)

        # Table
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Date", "Category", "Description", "Payment Method", "Amount", "Type"]
        )
        header = self.table.horizontalHeader()
        for col in (0, 1, 3, 4, 5):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.doubleClicked.connect(self.edit_selected)
        layout.addWidget(self.table)

        # Action buttons
        actions = QHBoxLayout()
        actions.setSpacing(8)
        add_btn = QPushButton("+  Add Transaction")
        add_btn.setObjectName("primaryButton")
        add_btn.clicked.connect(self.add_transaction)
        edit_btn = QPushButton("Edit")
        edit_btn.clicked.connect(self.edit_selected)
        delete_btn = QPushButton("Delete")
        delete_btn.setObjectName("dangerButton")
        delete_btn.clicked.connect(self.delete_selected)
        self.summary_label = QLabel()
        self.summary_label.setObjectName("mutedLabel")
        actions.addWidget(add_btn)
        actions.addWidget(edit_btn)
        actions.addWidget(delete_btn)
        actions.addStretch(1)
        actions.addWidget(self.summary_label)
        layout.addLayout(actions)

        self.refresh()

    # -- data ------------------------------------------------------------

    def refresh(self):
        search = self.search_edit.text().strip() or None
        category = self.category_filter.currentText()
        if self.category_filter.currentIndex() == 0:
            category = None
        ttype = self.type_filter.currentText()
        if self.type_filter.currentIndex() == 0:
            ttype = None

        transactions = self.db.list_transactions(
            search=search, category=category, transaction_type=ttype
        )

        self.table.setRowCount(len(transactions))
        for row, t in enumerate(transactions):
            amount_item = QTableWidgetItem(format_money(t.amount))
            amount_item.setForeground(money_color(t.amount))
            amount_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            type_item = QTableWidgetItem(t.transaction_type)
            type_item.setForeground(QColor(theme.INK_MUTED))
            date_item = QTableWidgetItem(t.date)
            date_item.setForeground(QColor(theme.INK_SECONDARY))
            cells = [
                date_item,
                QTableWidgetItem(t.category),
                QTableWidgetItem(t.description),
                QTableWidgetItem(t.payment_method),
                amount_item,
                type_item,
            ]
            for col, item in enumerate(cells):
                self.table.setItem(row, col, item)
            cells[0].setData(Qt.UserRole, t.id)

        total = sum(t.amount for t in transactions)
        self.summary_label.setText(
            f"{len(transactions)} transaction(s) shown — net {format_money(total)}"
        )
        self._refresh_category_filter()

    def _refresh_category_filter(self):
        current = self.category_filter.currentText()
        categories = self.db.distinct_categories()
        self.category_filter.blockSignals(True)
        self.category_filter.clear()
        self.category_filter.addItem("All categories")
        self.category_filter.addItems(categories)
        index = self.category_filter.findText(current)
        self.category_filter.setCurrentIndex(index if index >= 0 else 0)
        self.category_filter.blockSignals(False)

    def _selected_id(self) -> int | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.data(Qt.UserRole) if item else None

    # -- actions ----------------------------------------------------------

    def add_transaction(self):
        dialog = TransactionDialog(self)
        if dialog.exec() == QDialog.Accepted:
            self.db.add_transaction(**dialog.values())
            self.refresh()
            self.data_changed.emit()

    def edit_selected(self):
        transaction_id = self._selected_id()
        if transaction_id is None:
            QMessageBox.information(self, "Edit", "Select a transaction first.")
            return
        transaction = self.db.get_transaction(transaction_id)
        dialog = TransactionDialog(self, transaction)
        if dialog.exec() == QDialog.Accepted:
            self.db.update_transaction(transaction_id, **dialog.values())
            self.refresh()
            self.data_changed.emit()

    def delete_selected(self):
        transaction_id = self._selected_id()
        if transaction_id is None:
            QMessageBox.information(self, "Delete", "Select a transaction first.")
            return
        confirm = QMessageBox.question(
            self, "Delete", "Delete the selected transaction?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if confirm == QMessageBox.Yes:
            self.db.delete_transaction(transaction_id)
            self.refresh()
            self.data_changed.emit()
