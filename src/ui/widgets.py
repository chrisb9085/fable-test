"""Shared UI helpers: formatting, chart chrome, stat cards, and the header bar."""

from datetime import datetime

from PySide6.QtCharts import QChart
from PySide6.QtCore import QMargins, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from src.data.database import Database
from src.ui import theme

NO_AI_MESSAGE = (
    "AI features are disabled because no API key was found.\n\n"
    "Set ANTHROPIC_API_KEY (Anthropic Claude) or OPENAI_API_KEY (OpenAI) in your "
    "environment and restart the app. If both are set, AI_PROVIDER=anthropic|openai "
    "chooses which one to use."
)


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
    chart.setBackgroundPen(QPen(Qt.NoPen))  # else a light edge rings dark themes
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

        credit_box = QVBoxLayout()
        credit_box.setSpacing(1)
        credit_caption = QLabel("CREDIT BALANCE")
        credit_caption.setObjectName("headerBalanceLabel")
        credit_caption.setAlignment(Qt.AlignRight)
        self.credit_value = QLabel("—")
        self.credit_value.setObjectName("headerBalanceValue")
        self.credit_value.setAlignment(Qt.AlignRight)
        credit_box.addWidget(credit_caption)
        credit_box.addWidget(self.credit_value)
        layout.addLayout(credit_box)
        layout.addSpacing(24)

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
        # Debt owed reads as negative money; a fully paid card is neutral.
        credit = self.db.credit_balance()
        self.credit_value.setText(format_money(credit))
        self.credit_value.setStyleSheet(
            f"color: {theme.MONEY_NEGATIVE if credit > 0 else theme.INK_SECONDARY};"
        )
