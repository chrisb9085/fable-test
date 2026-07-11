"""Budget Tracker — desktop application entry point (PySide6)."""

import os
import sys
from datetime import datetime

from PySide6.QtCharts import (
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QChart,
    QChartView,
    QPieSeries,
    QValueAxis,
)
from PySide6.QtCore import QDate, QMargins, Qt, QThread, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPen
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

import theme
from ai_provider import get_provider
from chatbot import BudgetAssistant
from database import Database
from insights import generate_insights
from models import CATEGORIES, PAYMENT_METHODS, Transaction

NO_AI_MESSAGE = (
    "AI features are disabled because no API key was found.\n\n"
    "Set ANTHROPIC_API_KEY (Anthropic Claude) or OPENAI_API_KEY (OpenAI) in your "
    "environment and restart the app. If both are set, AI_PROVIDER=anthropic|openai "
    "chooses which one to use."
)

OTHER_SLICE_COLOR = QColor(theme.BASELINE)


def format_money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.2f}"


def money_color(value: float) -> QColor:
    return QColor(theme.MONEY_POSITIVE if value >= 0 else theme.MONEY_NEGATIVE)


def month_label(month: str) -> str:
    """'2026-07' -> 'July 2026'."""
    return datetime.strptime(month, "%Y-%m").strftime("%B %Y")


def month_tick(month: str) -> str:
    """'2026-07' -> "Jul '26" for compact chart axes."""
    return datetime.strptime(month, "%Y-%m").strftime("%b '%y")


def style_chart(chart: QChart) -> None:
    """Recessive chart chrome: quiet surface, muted ink, no heavy borders."""
    chart.setBackgroundBrush(QBrush(QColor(theme.SURFACE)))
    chart.setBackgroundRoundness(0)
    chart.setDropShadowEnabled(False)
    chart.setMargins(QMargins(8, 8, 8, 8))
    title_font = QFont()
    title_font.setPointSize(10)
    title_font.setWeight(QFont.DemiBold)
    chart.setTitleFont(title_font)
    chart.setTitleBrush(QBrush(QColor(theme.INK_SECONDARY)))
    legend = chart.legend()
    legend.setLabelColor(QColor(theme.INK_SECONDARY))
    legend_font = QFont()
    legend_font.setPointSize(9)
    legend.setFont(legend_font)


def make_card(parent_layout, title: str) -> QLabel:
    """A stat tile: muted caption over a large value. Returns the value label."""
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    box.setContentsMargins(14, 12, 14, 12)
    box.setSpacing(4)
    title_label = QLabel(title.upper())
    title_label.setObjectName("cardTitle")
    value_label = QLabel("—")
    value_label.setObjectName("cardValue")
    box.addWidget(title_label)
    box.addWidget(value_label)
    parent_layout.addWidget(frame)
    value_label.card_title_label = title_label  # keep a handle for retitling
    return value_label


# --------------------------------------------------------------------- dialogs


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


class DashboardTab(QWidget):
    ALL_TIME = "All time"

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setObjectName("pageBody")
        # Stable category -> color assignment; a category keeps its color as
        # the selected period changes (color follows the entity, not its rank).
        self._category_slots: dict[str, QColor] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        # Period selector
        period_row = QHBoxLayout()
        period_label = QLabel("Period")
        period_label.setObjectName("sectionLabel")
        self.month_combo = QComboBox()
        self.month_combo.setMinimumWidth(160)
        self.month_combo.currentIndexChanged.connect(self.refresh)
        period_row.addWidget(period_label)
        period_row.addWidget(self.month_combo)
        period_row.addStretch(1)
        layout.addLayout(period_row)

        # Stat cards
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.balance_label = make_card(cards, "Current Balance")
        self.income_label = make_card(cards, "Income")
        self.expenses_label = make_card(cards, "Expenses")
        self.net_label = make_card(cards, "Net")
        layout.addLayout(cards)

        # Charts
        charts = QHBoxLayout()
        charts.setSpacing(10)
        self.pie_chart = QChart()
        style_chart(self.pie_chart)
        self.pie_view = QChartView(self.pie_chart)
        self.pie_view.setRenderHint(QPainter.Antialiasing)

        self.bar_chart = QChart()
        style_chart(self.bar_chart)
        self.bar_view = QChartView(self.bar_chart)
        self.bar_view.setRenderHint(QPainter.Antialiasing)

        # Persistent axes: recreating axes per refresh leaves stale labels behind
        tick_font = QFont()
        tick_font.setPointSize(8)
        muted = QColor(theme.INK_MUTED)
        self.bar_x_axis = QBarCategoryAxis()
        self.bar_x_axis.setLabelsFont(tick_font)
        self.bar_x_axis.setLabelsColor(muted)
        self.bar_x_axis.setGridLineVisible(False)
        self.bar_x_axis.setLinePen(QPen(QColor(theme.BASELINE), 1))
        self.bar_y_axis = QValueAxis()
        self.bar_y_axis.setLabelFormat("$%.0f")
        self.bar_y_axis.setLabelsFont(tick_font)
        self.bar_y_axis.setLabelsColor(muted)
        self.bar_y_axis.setGridLinePen(QPen(QColor(theme.HAIRLINE), 1))
        self.bar_y_axis.setLinePen(QPen(Qt.NoPen))
        self.bar_chart.addAxis(self.bar_x_axis, Qt.AlignBottom)
        self.bar_chart.addAxis(self.bar_y_axis, Qt.AlignLeft)

        for view in (self.pie_view, self.bar_view):
            frame = QFrame()
            frame.setObjectName("card")
            box = QVBoxLayout(frame)
            box.setContentsMargins(4, 4, 4, 4)
            box.addWidget(view)
            charts.addWidget(frame)
        layout.addLayout(charts, stretch=1)

        self._populate_months(initial=True)
        self.refresh()

    # -- period selector ---------------------------------------------------

    def _populate_months(self, initial: bool = False):
        """Fill the dropdown with All time + every month that has data."""
        previous = self.month_combo.currentData()
        months = self.db.months_with_data()
        self.month_combo.blockSignals(True)
        self.month_combo.clear()
        self.month_combo.addItem(self.ALL_TIME, None)
        for month in months:
            self.month_combo.addItem(month_label(month), month)

        if initial:
            # Default to the newest month with data, else All time
            self.month_combo.setCurrentIndex(1 if months else 0)
        else:
            index = self.month_combo.findData(previous)
            self.month_combo.setCurrentIndex(index if index >= 0 else 0)
        self.month_combo.blockSignals(False)

    def _selected_period(self) -> tuple[str | None, str | None, str]:
        """(start_date, end_date, human label) for the current selection."""
        month = self.month_combo.currentData()
        if month is None:
            return None, None, "all time"
        year, mon = int(month[:4]), int(month[5:7])
        start = QDate(year, mon, 1)
        end = QDate(year, mon, start.daysInMonth())
        return start.toString("yyyy-MM-dd"), end.toString("yyyy-MM-dd"), month_label(month)

    def on_data_changed(self):
        self._populate_months()
        self.refresh()

    # -- rendering ----------------------------------------------------------

    def refresh(self):
        start, end, label = self._selected_period()

        totals = self.db.totals(start, end)
        self.balance_label.setText(format_money(self.db.balance()))
        self.income_label.setText(format_money(totals["income"]))
        self.expenses_label.setText(format_money(totals["expenses"]))
        self.net_label.setText(format_money(totals["net"]))
        self.net_label.setStyleSheet(f"color: {theme.MONEY_POSITIVE if totals['net'] >= 0 else theme.MONEY_NEGATIVE};")
        self.income_label.card_title_label.setText(f"INCOME ({label.upper()})")
        self.expenses_label.card_title_label.setText(f"EXPENSES ({label.upper()})")
        self.net_label.card_title_label.setText(f"NET ({label.upper()})")

        self._render_pie(start, end, label)
        self._render_bars()

    def _slot_for(self, category: str) -> QColor:
        """Assign a stable categorical color per category, first-come first-slot;
        categories beyond the 8 slots fold into the muted 'Other' color."""
        if category not in self._category_slots:
            used = len(self._category_slots)
            color = (
                theme.CATEGORICAL[used]
                if used < len(theme.CATEGORICAL)
                else OTHER_SLICE_COLOR
            )
            self._category_slots[category] = QColor(color)
        return self._category_slots[category]

    def _render_pie(self, start, end, label):
        breakdown = self.db.category_breakdown(start, end)
        self.pie_chart.setTitle(f"Spending by category — {label}")

        # Seed stable colors from the all-time ranking so they never re-rank
        if not self._category_slots:
            for category, _ in self.db.category_breakdown():
                self._slot_for(category)

        self.pie_chart.removeAllSeries()
        pie = QPieSeries()
        pie.setHoleSize(0.42)
        pie.setPieSize(0.78)

        top, other_total = breakdown[:7], sum(v for _, v in breakdown[7:])
        for category, total in top:
            slice_ = pie.append(f"{category}  {format_money(total)}", total)
            slice_.setBrush(QBrush(self._slot_for(category)))
            slice_.setPen(QPen(QColor(theme.SURFACE), 2))  # 2px surface gap
        if other_total > 0:
            slice_ = pie.append(f"Other  {format_money(other_total)}", other_total)
            slice_.setBrush(QBrush(OTHER_SLICE_COLOR))
            slice_.setPen(QPen(QColor(theme.SURFACE), 2))

        self.pie_chart.addSeries(pie)
        self.pie_chart.legend().setAlignment(Qt.AlignRight)
        self.pie_chart.legend().setLabelColor(QColor(theme.INK_SECONDARY))

    def _render_bars(self):
        self.bar_chart.removeAllSeries()

        end_month = self.month_combo.currentData()  # None -> current month
        monthly = self.db.monthly_summary(months=6, end_month=end_month)
        window = "6 months to " + (month_label(end_month) if end_month else "now")
        self.bar_chart.setTitle(f"Income vs expenses — {window}")

        income_set = QBarSet("Income")
        income_set.setColor(theme.INCOME_SERIES)
        income_set.setBorderColor(QColor(theme.SURFACE))
        expense_set = QBarSet("Expenses")
        expense_set.setColor(theme.EXPENSE_SERIES)
        expense_set.setBorderColor(QColor(theme.SURFACE))

        months, max_value = [], 0.0
        for month, income, expenses in monthly:
            months.append(month_tick(month))
            income_set.append(income)
            expense_set.append(expenses)
            max_value = max(max_value, income, expenses)

        series = QBarSeries()
        series.setBarWidth(0.7)
        series.append(income_set)
        series.append(expense_set)
        self.bar_chart.addSeries(series)

        self.bar_x_axis.clear()
        self.bar_x_axis.append(months or ["—"])
        self.bar_y_axis.setTickCount(6)
        self.bar_y_axis.setRange(0, max_value * 1.1 if max_value else 100)
        self.bar_y_axis.applyNiceNumbers()
        series.attachAxis(self.bar_x_axis)
        series.attachAxis(self.bar_y_axis)

        self.bar_chart.legend().setAlignment(Qt.AlignBottom)


class InsightsTab(QWidget):
    def __init__(self, db: Database, ai_available: bool, parent=None):
        super().__init__(parent)
        self.db = db
        self.setObjectName("pageBody")
        self._worker: InsightsWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        top = QHBoxLayout()
        self.generate_btn = QPushButton("✦  Generate Insights")
        self.generate_btn.setObjectName("primaryButton")
        self.generate_btn.clicked.connect(self.generate)
        self.status_label = QLabel()
        self.status_label.setObjectName("mutedLabel")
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
        self.setObjectName("pageBody")
        self._worker: AssistantWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        self.chat_log = QTextBrowser()
        layout.addWidget(self.chat_log, stretch=1)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText(
            'Ask about your finances, e.g. "How much did I spend on groceries this month?"'
        )
        self.input_edit.returnPressed.connect(self.send)
        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("primaryButton")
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
        color = theme.CHAT_USER if who == "You" else theme.CHAT_ASSISTANT
        self.chat_log.append(
            f'<span style="color:{color}; font-weight:600; font-size:11px; '
            f'letter-spacing:1px;">{who.upper()}</span>'
        )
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


class HeaderBar(QFrame):
    """App masthead: title on the left, live balance on the right."""

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setObjectName("headerBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)

        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel("💰 Budget Tracker")
        title.setObjectName("appTitle")
        subtitle = QLabel("Local, private, AI-assisted personal finance")
        subtitle.setObjectName("appSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)
        layout.addStretch(1)

        balance_box = QVBoxLayout()
        balance_box.setSpacing(1)
        caption = QLabel("CURRENT BALANCE")
        caption.setObjectName("headerBalanceLabel")
        caption.setAlignment(Qt.AlignRight)
        self.balance_value = QLabel("—")
        self.balance_value.setObjectName("headerBalanceValue")
        self.balance_value.setAlignment(Qt.AlignRight)
        balance_box.addWidget(caption)
        balance_box.addWidget(self.balance_value)
        layout.addLayout(balance_box)

        self.refresh()

    def refresh(self):
        balance = self.db.balance()
        self.balance_value.setText(format_money(balance))
        self.balance_value.setStyleSheet(
            f"color: {theme.MONEY_POSITIVE if balance >= 0 else theme.MONEY_NEGATIVE};"
        )


class MainWindow(QMainWindow):
    def __init__(self, db: Database):
        super().__init__()
        self.setWindowTitle("Budget Tracker")
        self.resize(1080, 700)

        provider = get_provider()
        assistant = BudgetAssistant(db, provider) if provider else None

        self.header = HeaderBar(db)

        self.tabs = QTabWidget()
        self.transactions_tab = TransactionsTab(db)
        self.dashboard_tab = DashboardTab(db)
        self.insights_tab = InsightsTab(db, ai_available=provider is not None)
        self.assistant_tab = AssistantTab(db, assistant)

        self.tabs.addTab(self.transactions_tab, "Transactions")
        self.tabs.addTab(self.dashboard_tab, "Dashboard")
        self.tabs.addTab(self.insights_tab, "AI Insights")
        self.tabs.addTab(self.assistant_tab, "AI Assistant")

        central = QWidget()
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)
        central_layout.addWidget(self.header)
        central_layout.addWidget(self.tabs)
        self.setCentralWidget(central)

        # Keep views in sync when data changes anywhere
        self.transactions_tab.data_changed.connect(self.dashboard_tab.on_data_changed)
        self.transactions_tab.data_changed.connect(self.header.refresh)
        self.assistant_tab.transactions_changed.connect(self.transactions_tab.refresh)
        self.assistant_tab.transactions_changed.connect(self.dashboard_tab.on_data_changed)
        self.assistant_tab.transactions_changed.connect(self.header.refresh)
        self.tabs.currentChanged.connect(self._on_tab_changed)

        provider_name = provider.name.capitalize() if provider else "disabled (no API key)"
        self.statusBar().showMessage(f"Database: {db.path}   |   AI provider: {provider_name}")

    def _on_tab_changed(self, index: int):
        if self.tabs.widget(index) is self.dashboard_tab:
            self.dashboard_tab.on_data_changed()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # consistent base for the stylesheet on all platforms
    font = app.font()
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(theme.APP_STYLESHEET)

    icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    db = Database()
    window = MainWindow(db)
    window.show()
    exit_code = app.exec()
    db.close()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
