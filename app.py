"""Budget Tracker — desktop application entry point (PySide6)."""

import sys

from PySide6.QtCharts import (
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QChart,
    QChartView,
    QPieSeries,
    QValueAxis,
)
from PySide6.QtCore import QDate, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ai_provider import get_provider
from chatbot import BudgetAssistant
from database import Database
from insights import generate_insights
from models import CATEGORIES, PAYMENT_METHODS, Transaction

INCOME_COLOR = QColor("#2e7d32")
EXPENSE_COLOR = QColor("#c62828")

NO_AI_MESSAGE = (
    "AI features are disabled because no API key was found.\n\n"
    "Set ANTHROPIC_API_KEY (Anthropic Claude) or OPENAI_API_KEY (OpenAI) in your "
    "environment and restart the app. If both are set, AI_PROVIDER=anthropic|openai "
    "chooses which one to use."
)


def format_money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.2f}"


# --------------------------------------------------------------------- dialogs


class TransactionDialog(QDialog):
    """Add/edit form for a single transaction."""

    def __init__(self, parent=None, transaction: Transaction | None = None):
        super().__init__(parent)
        self.setWindowTitle("Edit Transaction" if transaction else "Add Transaction")
        self.setMinimumWidth(360)

        form = QFormLayout(self)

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


# --------------------------------------------------------------------- workers


class InsightsWorker(QThread):
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, db_path: str, parent=None):
        super().__init__(parent)
        self._db_path = db_path

    def run(self):
        try:
            provider = get_provider()
            db = Database(self._db_path)  # own connection for this thread
            try:
                self.finished_ok.emit(generate_insights(db, provider))
            finally:
                db.close()
        except Exception as exc:
            self.failed.emit(str(exc))


class AssistantWorker(QThread):
    finished_ok = Signal(str, bool)  # answer, transactions_changed
    failed = Signal(str)

    def __init__(self, assistant: BudgetAssistant, message: str, parent=None):
        super().__init__(parent)
        self._assistant = assistant
        self._message = message

    def run(self):
        try:
            answer = self._assistant.ask(self._message)
            self.finished_ok.emit(answer, self._assistant.transactions_changed)
        except Exception as exc:
            self.failed.emit(str(exc))


# ------------------------------------------------------------------------ tabs


class TransactionsTab(QWidget):
    data_changed = Signal()

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db

        layout = QVBoxLayout(self)

        # Filter bar
        filters = QHBoxLayout()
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
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.doubleClicked.connect(self.edit_selected)
        layout.addWidget(self.table)

        # Action buttons
        actions = QHBoxLayout()
        add_btn = QPushButton("Add")
        add_btn.clicked.connect(self.add_transaction)
        edit_btn = QPushButton("Edit")
        edit_btn.clicked.connect(self.edit_selected)
        delete_btn = QPushButton("Delete")
        delete_btn.clicked.connect(self.delete_selected)
        self.summary_label = QLabel()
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
            amount_item.setForeground(INCOME_COLOR if t.amount >= 0 else EXPENSE_COLOR)
            amount_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            cells = [
                QTableWidgetItem(t.date),
                QTableWidgetItem(t.category),
                QTableWidgetItem(t.description),
                QTableWidgetItem(t.payment_method),
                amount_item,
                QTableWidgetItem(t.transaction_type),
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


class DashboardTab(QWidget):
    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db

        layout = QVBoxLayout(self)

        # Stat cards
        cards = QHBoxLayout()
        self.balance_label = self._make_card(cards, "Current Balance")
        self.income_label = self._make_card(cards, "Income (this month)")
        self.expenses_label = self._make_card(cards, "Expenses (this month)")
        self.net_label = self._make_card(cards, "Net (this month)")
        layout.addLayout(cards)

        # Charts
        charts = QHBoxLayout()
        self.pie_chart = QChart()
        self.pie_chart.setTitle("Spending by Category (this month)")
        self.pie_view = QChartView(self.pie_chart)
        self.pie_view.setRenderHint(QPainter.Antialiasing)

        self.bar_chart = QChart()
        self.bar_chart.setTitle("Income vs Expenses (last 6 months)")
        self.bar_view = QChartView(self.bar_chart)
        self.bar_view.setRenderHint(QPainter.Antialiasing)

        charts.addWidget(self.pie_view)
        charts.addWidget(self.bar_view)
        layout.addLayout(charts, stretch=1)

        self.refresh()

    @staticmethod
    def _make_card(parent_layout: QHBoxLayout, title: str) -> QLabel:
        frame = QFrame()
        frame.setFrameShape(QFrame.StyledPanel)
        box = QVBoxLayout(frame)
        title_label = QLabel(title)
        title_label.setStyleSheet("color: gray; font-size: 11px;")
        value_label = QLabel("—")
        value_label.setStyleSheet("font-size: 20px; font-weight: bold;")
        box.addWidget(title_label)
        box.addWidget(value_label)
        parent_layout.addWidget(frame)
        return value_label

    def refresh(self):
        today = QDate.currentDate()
        month_start = QDate(today.year(), today.month(), 1).toString("yyyy-MM-dd")
        month_end = today.toString("yyyy-MM-dd")

        totals = self.db.totals(month_start, month_end)
        self.balance_label.setText(format_money(self.db.balance()))
        self.income_label.setText(format_money(totals["income"]))
        self.expenses_label.setText(format_money(totals["expenses"]))
        self.net_label.setText(format_money(totals["net"]))

        # Pie: this month's spending by category (fall back to all time)
        breakdown = self.db.category_breakdown(month_start, month_end)
        if not breakdown:
            breakdown = self.db.category_breakdown()
            self.pie_chart.setTitle("Spending by Category (all time)")
        else:
            self.pie_chart.setTitle("Spending by Category (this month)")

        self.pie_chart.removeAllSeries()
        pie = QPieSeries()
        for category, total in breakdown[:10]:
            pie.append(f"{category} ({format_money(total)})", total)
        self.pie_chart.addSeries(pie)
        self.pie_chart.legend().setAlignment(Qt.AlignRight)

        # Bar: income vs expenses per month
        for axis in self.bar_chart.axes():
            self.bar_chart.removeAxis(axis)
        self.bar_chart.removeAllSeries()

        monthly = self.db.monthly_summary(months=6)
        income_set = QBarSet("Income")
        income_set.setColor(INCOME_COLOR)
        expense_set = QBarSet("Expenses")
        expense_set.setColor(EXPENSE_COLOR)
        months = []
        max_value = 0.0
        for month, income, expenses in monthly:
            months.append(month)
            income_set.append(income)
            expense_set.append(expenses)
            max_value = max(max_value, income, expenses)

        series = QBarSeries()
        series.append(income_set)
        series.append(expense_set)
        self.bar_chart.addSeries(series)

        x_axis = QBarCategoryAxis()
        x_axis.append(months or ["—"])
        self.bar_chart.addAxis(x_axis, Qt.AlignBottom)
        series.attachAxis(x_axis)

        y_axis = QValueAxis()
        y_axis.setRange(0, max_value * 1.1 if max_value else 100)
        y_axis.setLabelFormat("$%.0f")
        self.bar_chart.addAxis(y_axis, Qt.AlignLeft)
        series.attachAxis(y_axis)


class InsightsTab(QWidget):
    def __init__(self, db: Database, ai_available: bool, parent=None):
        super().__init__(parent)
        self.db = db
        self._worker: InsightsWorker | None = None

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.generate_btn = QPushButton("Generate Insights")
        self.generate_btn.clicked.connect(self.generate)
        self.status_label = QLabel()
        top.addWidget(self.generate_btn)
        top.addWidget(self.status_label)
        top.addStretch(1)
        layout.addLayout(top)

        self.output = QTextBrowser()
        self.output.setOpenExternalLinks(True)
        layout.addWidget(self.output)

        if ai_available:
            self.output.setMarkdown(
                "Click **Generate Insights** to get an AI analysis of your spending: "
                "trends, category breakdowns, overspending alerts, and recommendations."
            )
        else:
            self.generate_btn.setEnabled(False)
            self.output.setPlainText(NO_AI_MESSAGE)

    def generate(self):
        self.generate_btn.setEnabled(False)
        self.status_label.setText("Analyzing your finances…")
        self._worker = InsightsWorker(self.db.path, self)
        self._worker.finished_ok.connect(self._on_done)
        self._worker.failed.connect(self._on_error)
        self._worker.start()

    def _on_done(self, markdown: str):
        self.output.setMarkdown(markdown)
        self.status_label.setText("")
        self.generate_btn.setEnabled(True)

    def _on_error(self, message: str):
        self.status_label.setText("")
        self.generate_btn.setEnabled(True)
        QMessageBox.warning(self, "Insights failed", message)


class AssistantTab(QWidget):
    transactions_changed = Signal()

    def __init__(self, db: Database, assistant: BudgetAssistant | None, parent=None):
        super().__init__(parent)
        self.assistant = assistant
        self._worker: AssistantWorker | None = None

        layout = QVBoxLayout(self)
        self.chat_log = QTextBrowser()
        layout.addWidget(self.chat_log, stretch=1)

        input_row = QHBoxLayout()
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText(
            'Ask about your finances, e.g. "How much did I spend on groceries this month?"'
        )
        self.input_edit.returnPressed.connect(self.send)
        self.send_btn = QPushButton("Send")
        self.send_btn.clicked.connect(self.send)
        input_row.addWidget(self.input_edit, stretch=1)
        input_row.addWidget(self.send_btn)
        layout.addLayout(input_row)

        if assistant is None:
            self.input_edit.setEnabled(False)
            self.send_btn.setEnabled(False)
            self.chat_log.setPlainText(NO_AI_MESSAGE)
        else:
            self._append(
                "Assistant",
                "Hi! I can answer questions about your spending and record new "
                "transactions for you. Try: *Create a $42.15 grocery purchase from "
                "Walmart using my debit card.*",
            )

    def _append(self, who: str, text: str):
        color = "#1565c0" if who == "You" else "#2e7d32"
        self.chat_log.append(f'<b style="color:{color}">{who}:</b>')
        # Render the message body as Markdown-ish plain HTML paragraphs
        for line in text.split("\n"):
            self.chat_log.append(line if line.strip() else "")
        self.chat_log.append("")

    def send(self):
        if self.assistant is None or self._worker is not None:
            return
        message = self.input_edit.text().strip()
        if not message:
            return
        self.input_edit.clear()
        self._append("You", message)
        self.send_btn.setEnabled(False)
        self.input_edit.setEnabled(False)

        self._worker = AssistantWorker(self.assistant, message, self)
        self._worker.finished_ok.connect(self._on_answer)
        self._worker.failed.connect(self._on_error)
        self._worker.start()

    def _on_answer(self, answer: str, changed: bool):
        self._append("Assistant", answer)
        self._reset_input()
        if changed:
            self.transactions_changed.emit()

    def _on_error(self, message: str):
        self._append("Assistant", f"Sorry, something went wrong: {message}")
        self._reset_input()

    def _reset_input(self):
        self._worker = None
        self.send_btn.setEnabled(True)
        self.input_edit.setEnabled(True)
        self.input_edit.setFocus()


# ----------------------------------------------------------------- main window


class MainWindow(QMainWindow):
    def __init__(self, db: Database):
        super().__init__()
        self.setWindowTitle("💰 Budget Tracker")
        self.resize(1000, 640)

        provider = get_provider()
        assistant = BudgetAssistant(db, provider) if provider else None

        self.tabs = QTabWidget()
        self.transactions_tab = TransactionsTab(db)
        self.dashboard_tab = DashboardTab(db)
        self.insights_tab = InsightsTab(db, ai_available=provider is not None)
        self.assistant_tab = AssistantTab(db, assistant)

        self.tabs.addTab(self.transactions_tab, "Transactions")
        self.tabs.addTab(self.dashboard_tab, "Dashboard")
        self.tabs.addTab(self.insights_tab, "AI Insights")
        self.tabs.addTab(self.assistant_tab, "AI Assistant")
        self.setCentralWidget(self.tabs)

        # Keep views in sync when data changes anywhere
        self.transactions_tab.data_changed.connect(self.dashboard_tab.refresh)
        self.assistant_tab.transactions_changed.connect(self.transactions_tab.refresh)
        self.assistant_tab.transactions_changed.connect(self.dashboard_tab.refresh)
        self.tabs.currentChanged.connect(self._on_tab_changed)

        provider_name = provider.name.capitalize() if provider else "disabled (no API key)"
        self.statusBar().showMessage(f"Database: {db.path}   |   AI provider: {provider_name}")

    def _on_tab_changed(self, index: int):
        if self.tabs.widget(index) is self.dashboard_tab:
            self.dashboard_tab.refresh()


def main():
    app = QApplication(sys.argv)
    db = Database()
    window = MainWindow(db)
    window.show()
    exit_code = app.exec()
    db.close()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
