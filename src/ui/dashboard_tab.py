"""Dashboard tab: period selector, stat cards, and charts."""

from PySide6.QtCharts import (
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QChart,
    QChartView,
    QPieSeries,
    QValueAxis,
)
from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from src.data.database import Database
from src.ui import theme
from src.ui.widgets import format_money, make_card, month_label, month_tick, style_chart

OTHER_SLICE_COLOR = QColor(theme.BASELINE)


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

        # Stat cards, two rows of four: standing balances on top, then the
        # figures for the selected period. Eight across one row would squeeze
        # each card narrower than its own title.
        balances_row = QHBoxLayout()
        balances_row.setSpacing(10)
        self.balance_label = make_card(balances_row, "Current Balance")
        self.credit_label = make_card(balances_row, "Credit Balance")
        self.income_label = make_card(balances_row, "Income")
        self.net_label = make_card(balances_row, "Net")
        layout.addLayout(balances_row)

        spending_row = QHBoxLayout()
        spending_row.setSpacing(10)
        self.expenses_label = make_card(spending_row, "Total Expenses")
        self.cash_outflow_label = make_card(spending_row, "Cash Outflow")
        # Sits next to Cash Outflow on purpose: it is a component of it, so the
        # pair reads as "of the cash that left, this much went to the card".
        self.credit_payments_label = make_card(spending_row, "Credit Payments")
        self.credit_charges_label = make_card(spending_row, "Credit Transactions")
        layout.addLayout(spending_row)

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
            # The view paints its own ground behind the chart; left unstyled it
            # stays white and rings the chart on dark themes.
            view.setStyleSheet("background: transparent;")
            view.setFrameShape(QFrame.NoFrame)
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

    def on_theme_changed(self):
        """Repaint chart chrome, which is set once at build time and so does
        not follow the stylesheet. Series colors are re-read by refresh()."""
        style_chart(self.pie_chart)
        style_chart(self.bar_chart)
        muted = QColor(theme.INK_MUTED)
        for axis in (self.bar_x_axis, self.bar_y_axis):
            axis.setLabelsColor(muted)
        self.bar_x_axis.setLinePen(QPen(QColor(theme.BASELINE), 1))
        self.bar_y_axis.setGridLinePen(QPen(QColor(theme.HAIRLINE), 1))
        # Category colors come from the palette's ramp, so drop the cached
        # assignments and let them re-seed from the new theme.
        self._category_slots.clear()
        self.refresh()

    # -- rendering ----------------------------------------------------------

    def refresh(self):
        start, end, label = self._selected_period()

        totals = self.db.totals(start, end)
        self.balance_label.setText(format_money(self.db.balance()))
        credit = self.db.credit_balance()
        self.credit_label.setText(format_money(credit))
        self.credit_label.setStyleSheet(
            f"color: {theme.MONEY_NEGATIVE if credit > 0 else theme.INK_SECONDARY};"
        )
        self.income_label.setText(format_money(totals["income"]))
        self.expenses_label.setText(format_money(totals["expenses"]))
        self.cash_outflow_label.setText(format_money(totals["cash_outflow"]))
        self.credit_payments_label.setText(format_money(totals["credit_payments"]))
        self.credit_charges_label.setText(format_money(totals["credit_charges"]))
        self.net_label.setText(format_money(totals["net"]))
        self.net_label.setStyleSheet(
            f"color: {theme.MONEY_POSITIVE if totals['net'] >= 0 else theme.MONEY_NEGATIVE};"
        )
        period = label.upper()
        self.income_label.card_title_label.setText(f"INCOME ({period})")
        self.expenses_label.card_title_label.setText(f"TOTAL EXPENSES ({period})")
        self.cash_outflow_label.card_title_label.setText(f"CASH OUTFLOW ({period})")
        self.credit_payments_label.card_title_label.setText(f"CREDIT PAYMENTS ({period})")
        self.credit_charges_label.card_title_label.setText(f"CREDIT TRANSACTIONS ({period})")
        self.net_label.card_title_label.setText(f"NET ({period})")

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

        # Share is of all spending in the period, including whatever is folded
        # into "Other", so the visible slices are never inflated.
        grand_total = sum(v for _, v in breakdown)

        def slice_label(name: str, total: float) -> str:
            if not grand_total:
                return f"{name}  {format_money(total)}"
            return f"{name}  {format_money(total)} ({total / grand_total * 100:.1f}%)"

        top, other_total = breakdown[:7], sum(v for _, v in breakdown[7:])
        for category, total in top:
            slice_ = pie.append(slice_label(category, total), total)
            slice_.setBrush(QBrush(self._slot_for(category)))
            slice_.setPen(QPen(QColor(theme.SURFACE), 2))  # 2px surface gap
        if other_total > 0:
            slice_ = pie.append(slice_label("Other", other_total), other_total)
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
        self.bar_chart.setTitle(f"Cash flow vs credit spending — {window}")

        # Cash in vs cash out, with card charges alongside as money committed
        # but not yet paid. The three sets are disjoint, so nothing is counted twice.
        income_set = QBarSet("Income")
        income_set.setColor(theme.INCOME_SERIES)
        income_set.setBorderColor(QColor(theme.SURFACE))
        expense_set = QBarSet("Cash out")
        expense_set.setColor(theme.EXPENSE_SERIES)
        expense_set.setBorderColor(QColor(theme.SURFACE))
        credit_set = QBarSet("Credit charges")
        credit_set.setColor(theme.CREDIT_SERIES)
        credit_set.setBorderColor(QColor(theme.SURFACE))

        months, max_value = [], 0.0
        for month, income, cash_outflow, credit_charges in monthly:
            months.append(month_tick(month))
            income_set.append(income)
            expense_set.append(cash_outflow)
            credit_set.append(credit_charges)
            max_value = max(max_value, income, cash_outflow, credit_charges)

        series = QBarSeries()
        series.setBarWidth(0.7)
        series.append(income_set)
        series.append(expense_set)
        series.append(credit_set)
        self.bar_chart.addSeries(series)

        self.bar_x_axis.clear()
        self.bar_x_axis.append(months or ["—"])
        self.bar_y_axis.setTickCount(6)
        self.bar_y_axis.setRange(0, max_value * 1.1 if max_value else 100)
        self.bar_y_axis.applyNiceNumbers()
        series.attachAxis(self.bar_x_axis)
        series.attachAxis(self.bar_y_axis)

        self.bar_chart.legend().setAlignment(Qt.AlignBottom)
