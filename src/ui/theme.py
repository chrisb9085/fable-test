"""Visual theme for the Budget Tracker.

Palette follows a validated data-viz reference palette (light mode):
categorical slots are CVD-safe in fixed order; income/expenses use the
blue/red diverging pair (validated deutan dE 75.7); signed money *text*
uses green/red where the -$ sign provides the secondary encoding.
"""

from PySide6.QtGui import QColor

# ------------------------------------------------------------------ ink & chrome

PAGE_BG = "#f9f9f7"        # page plane
SURFACE = "#fcfcfb"        # card / chart surface
INK = "#0b0b0b"            # primary text
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"      # axis / captions
HAIRLINE = "#e1e0d9"       # gridlines / borders
BASELINE = "#c3c2b7"

ACCENT = "#2a78d6"         # primary action blue (categorical slot 1)
ACCENT_HOVER = "#256abf"
ACCENT_PRESSED = "#1c5cab"

# ------------------------------------------------------------------ data colors

# Series colors for charts: blue = income, red = cash out (CVD-safe pair).
# Amber = credit charges: money spent but not yet paid. It reads as a third
# category against the pair by lightness as well as hue, so the trio survives
# CVD and grayscale printing.
INCOME_SERIES = QColor("#2a78d6")
EXPENSE_SERIES = QColor("#d03b3b")
CREDIT_SERIES = QColor("#eda100")

# Signed money text: green/red, always paired with an explicit +/- sign
MONEY_POSITIVE = "#006300"
MONEY_NEGATIVE = "#d03b3b"

# Categorical palette, fixed slot order (never cycled or re-ranked)
CATEGORICAL = [
    QColor("#2a78d6"),  # blue
    QColor("#1baf7a"),  # aqua
    QColor("#eda100"),  # yellow
    QColor("#008300"),  # green
    QColor("#4a3aa7"),  # violet
    QColor("#e34948"),  # red
    QColor("#e87ba4"),  # magenta
    QColor("#eb6834"),  # orange
]

CHAT_USER = ACCENT
CHAT_ASSISTANT = "#008300"

# ------------------------------------------------------------------ stylesheet

APP_STYLESHEET = f"""
* {{
    color: {INK};
}}
QMainWindow, QDialog {{
    background: {PAGE_BG};
}}
QWidget#pageBody {{
    background: {PAGE_BG};
}}

/* ---- header bar ---- */
QFrame#headerBar {{
    background: {SURFACE};
    border-bottom: 1px solid {HAIRLINE};
}}
QLabel#appTitle {{
    font-size: 18px;
    font-weight: 700;
    color: {INK};
}}
QLabel#appSubtitle {{
    font-size: 11px;
    color: {INK_MUTED};
}}
QLabel#headerBalanceLabel {{
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1px;
    color: {INK_MUTED};
}}
QLabel#headerBalanceValue {{
    font-size: 18px;
    font-weight: 700;
}}

/* ---- tabs ---- */
QTabWidget::pane {{
    border: none;
    background: {PAGE_BG};
}}
QTabBar {{
    background: {SURFACE};
}}
QTabBar::tab {{
    background: transparent;
    color: {INK_SECONDARY};
    padding: 9px 18px;
    border: none;
    border-bottom: 2px solid transparent;
    font-size: 13px;
}}
QTabBar::tab:selected {{
    color: {ACCENT};
    font-weight: 600;
    border-bottom: 2px solid {ACCENT};
}}
QTabBar::tab:hover:!selected {{
    color: {INK};
}}

/* ---- cards / panels ---- */
QFrame#card {{
    background: {SURFACE};
    border: 1px solid {HAIRLINE};
    border-radius: 8px;
}}
QLabel#cardTitle {{
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1px;
    color: {INK_MUTED};
}}
QLabel#cardValue {{
    font-size: 22px;
    font-weight: 700;
}}
QLabel#sectionLabel {{
    font-size: 12px;
    font-weight: 600;
    color: {INK_SECONDARY};
}}
QLabel#mutedLabel {{
    color: {INK_MUTED};
    font-size: 12px;
}}

/* ---- inputs ---- */
QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox {{
    background: {SURFACE};
    border: 1px solid {HAIRLINE};
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: {ACCENT};
    selection-color: white;
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDoubleSpinBox:focus {{
    border: 1px solid {ACCENT};
}}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background: {SURFACE};
    border: 1px solid {HAIRLINE};
    selection-background-color: {ACCENT};
    selection-color: white;
}}

/* ---- buttons ---- */
QPushButton {{
    background: {SURFACE};
    border: 1px solid {HAIRLINE};
    border-radius: 6px;
    padding: 7px 16px;
    color: {INK};
}}
QPushButton:hover {{
    border-color: {BASELINE};
    background: {PAGE_BG};
}}
QPushButton:disabled {{
    color: {INK_MUTED};
    background: {PAGE_BG};
}}
QPushButton#primaryButton {{
    background: {ACCENT};
    border: 1px solid {ACCENT};
    color: white;
    font-weight: 600;
}}
QPushButton#primaryButton:hover {{
    background: {ACCENT_HOVER};
}}
QPushButton#primaryButton:pressed {{
    background: {ACCENT_PRESSED};
}}
QPushButton#primaryButton:disabled {{
    background: {BASELINE};
    border-color: {BASELINE};
    color: white;
}}
QPushButton#dangerButton:hover {{
    border-color: {MONEY_NEGATIVE};
    color: {MONEY_NEGATIVE};
}}

/* ---- table ---- */
QTableWidget {{
    background: {SURFACE};
    border: 1px solid {HAIRLINE};
    border-radius: 8px;
    gridline-color: {HAIRLINE};
    alternate-background-color: {PAGE_BG};
    selection-background-color: #e3edfa;
    selection-color: {INK};
}}
QHeaderView::section {{
    background: {SURFACE};
    color: {INK_MUTED};
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1px;
    text-transform: uppercase;
    border: none;
    border-bottom: 1px solid {HAIRLINE};
    padding: 8px 6px;
}}
QTableCornerButton::section {{
    background: {SURFACE};
    border: none;
    border-bottom: 1px solid {HAIRLINE};
}}

/* ---- text areas / chat ---- */
QTextBrowser {{
    background: {SURFACE};
    border: 1px solid {HAIRLINE};
    border-radius: 8px;
    padding: 10px;
}}

/* ---- misc chrome ---- */
QStatusBar {{
    background: {SURFACE};
    color: {INK_MUTED};
    border-top: 1px solid {HAIRLINE};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {BASELINE};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
}}
QScrollBar::handle:horizontal {{
    background: {BASELINE};
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QMessageBox {{
    background: {SURFACE};
}}
"""
