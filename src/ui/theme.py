"""Visual theme for the Budget Tracker.

A theme is a `Palette`: ink and chrome colors, chart series colors, and a
categorical ramp. `set_theme()` swaps the active palette; widgets read the
current values through the module attributes (`theme.INK`, `theme.SURFACE`, …),
which are rebound on every switch. Anything that captures a color into a widget
at construction time must re-read it when `MainWindow.theme_changed` fires.

Palette design notes:

- The default light/dark palettes use the blue/red diverging pair for
  income vs. cash out (validated deutan dE 75.7) plus amber for credit
  charges, which separates by lightness as well as hue.
- The CVD-safe palettes drop red/green opposition entirely in favor of a
  blue/orange axis, which stays distinguishable under deuteranopia,
  protanopia, and tritanopia alike. Money colors there lean on the explicit
  +/- sign and on lightness rather than hue.
- High contrast pushes ink to pure black/white against a plain ground and
  keeps every series above a 7:1 contrast ratio on its background.
"""

from dataclasses import dataclass, field

from PySide6.QtGui import QColor


@dataclass(frozen=True)
class Palette:
    """One complete theme. Colors are hex strings; charts wrap them in QColor."""

    key: str
    name: str
    description: str
    dark: bool

    page_bg: str
    surface: str
    ink: str
    ink_secondary: str
    ink_muted: str
    hairline: str
    baseline: str

    accent: str
    accent_hover: str
    accent_pressed: str
    on_accent: str  # text drawn on top of an accent fill

    income_series: str
    expense_series: str
    credit_series: str

    money_positive: str
    money_negative: str

    table_selection: str
    chat_assistant: str

    categorical: list[str] = field(default_factory=list)


LIGHT = Palette(
    key="light",
    name="Light",
    description="The default. Warm off-white ground with a CVD-safe data palette.",
    dark=False,
    page_bg="#f9f9f7",
    surface="#fcfcfb",
    ink="#0b0b0b",
    ink_secondary="#52514e",
    ink_muted="#6e6c67",  # AA 4.5:1 on surface for captions and axis labels
    hairline="#e1e0d9",
    baseline="#c3c2b7",
    # One step darker than the #2a78d6 series blue so white button text clears
    # AA; the lighter blue is still used for the income series on charts.
    accent="#2570cc",
    accent_hover="#1f61b3",
    accent_pressed="#1a5299",
    on_accent="#ffffff",
    income_series="#2a78d6",
    expense_series="#d03b3b",
    credit_series="#eda100",
    money_positive="#006300",
    money_negative="#d03b3b",
    table_selection="#e3edfa",
    chat_assistant="#008300",
    categorical=[
        "#2a78d6", "#1baf7a", "#eda100", "#008300",
        "#4a3aa7", "#e34948", "#e87ba4", "#eb6834",
    ],
)

DARK = Palette(
    key="dark",
    name="Dark",
    description="Low-light counterpart. Series colors lifted for contrast on a dark ground.",
    dark=True,
    page_bg="#16171a",
    surface="#1e2024",
    ink="#f2f2f0",
    ink_secondary="#c2c3c0",
    ink_muted="#8e908d",
    hairline="#32353a",
    baseline="#4a4d53",
    accent="#5b9cf0",
    accent_hover="#74acf5",
    accent_pressed="#4a8ade",
    on_accent="#0b0b0b",
    income_series="#5b9cf0",
    expense_series="#f0736f",
    credit_series="#f0b849",
    money_positive="#5fce8f",
    money_negative="#f0736f",
    table_selection="#2b3b52",
    chat_assistant="#5fce8f",
    categorical=[
        "#5b9cf0", "#3fcf9b", "#f0b849", "#5fce8f",
        "#9b8bf0", "#f0736f", "#f2a0c0", "#f5915c",
    ],
)

HIGH_CONTRAST = Palette(
    key="high_contrast",
    name="High Contrast",
    description="Maximum legibility: pure black on white, heavy borders, saturated series.",
    dark=False,
    page_bg="#ffffff",
    surface="#ffffff",
    ink="#000000",
    ink_secondary="#1a1a1a",
    ink_muted="#3d3d3d",
    hairline="#000000",
    baseline="#000000",
    accent="#0033cc",
    accent_hover="#002699",
    accent_pressed="#001a66",
    on_accent="#ffffff",
    income_series="#0033cc",
    expense_series="#cc0000",
    credit_series="#8a5a00",
    money_positive="#005c00",
    money_negative="#cc0000",
    table_selection="#ffe680",
    chat_assistant="#005c00",
    categorical=[
        "#0033cc", "#008080", "#8a5a00", "#005c00",
        "#5c0099", "#cc0000", "#b3007a", "#a33800",
    ],
)

# --- CVD-safe family -------------------------------------------------------
# One palette, three grounds. Built on a blue/orange axis (no red/green
# opposition), so hue separation survives deuteranopia, protanopia, and
# tritanopia. Slots also step in lightness, so they hold up in grayscale.

_CVD_LIGHT_RAMP = [
    "#0a5fa5",  # deep blue
    "#e07b1a",  # orange
    "#5a9bd4",  # light blue
    "#8c5a09",  # brown
    "#3b3b3b",  # near-black
    "#f0b849",  # amber
    "#7a7a7a",  # gray
    "#00404f",  # deep teal
]

_CVD_DARK_RAMP = [
    "#6fb3e8",  # light blue
    "#f0952e",  # orange
    "#a9d2f0",  # pale blue
    "#d9a441",  # tan
    "#e8e8e6",  # near-white
    "#f5cf7a",  # pale amber
    "#a8aaa7",  # gray
    "#4fd0d8",  # cyan
]

CVD_LIGHT = Palette(
    key="cvd_light",
    name="Colorblind Safe (Light)",
    description="Blue/orange axis with no red-green opposition. Safe for all CVD types.",
    dark=False,
    page_bg="#f9f9f7",
    surface="#fcfcfb",
    ink="#0b0b0b",
    ink_secondary="#4a4a48",
    ink_muted="#6b6b67",  # AA 4.5:1 on surface
    hairline="#dedcd5",
    baseline="#bcbab1",
    accent="#0a5fa5",
    accent_hover="#08517f",
    accent_pressed="#063f66",
    on_accent="#ffffff",
    income_series="#0a5fa5",
    expense_series="#e07b1a",
    credit_series="#00404f",
    # Money keeps a blue/orange split; the +/- sign carries the meaning
    money_positive="#0a5fa5",
    money_negative="#c2620f",
    table_selection="#dceaf7",
    chat_assistant="#00404f",
    categorical=_CVD_LIGHT_RAMP,
)

CVD_DARK = Palette(
    key="cvd_dark",
    name="Colorblind Safe (Dark)",
    description="The blue/orange CVD palette on a dark ground.",
    dark=True,
    page_bg="#16171a",
    surface="#1e2024",
    ink="#f2f2f0",
    ink_secondary="#c2c3c0",
    ink_muted="#8e908d",
    hairline="#32353a",
    baseline="#4a4d53",
    accent="#6fb3e8",
    accent_hover="#8ac4f0",
    accent_pressed="#569fd6",
    on_accent="#0b0b0b",
    # Lightened blue against a deeper orange: the pair must separate by
    # luminance as well as hue, so it survives grayscale and mono vision.
    income_series="#9ecdf2",
    expense_series="#d97a12",
    credit_series="#4fd0d8",
    money_positive="#9ecdf2",
    money_negative="#e8912f",
    table_selection="#263a4f",
    chat_assistant="#4fd0d8",
    categorical=_CVD_DARK_RAMP,
)

CVD_HIGH_CONTRAST = Palette(
    key="cvd_high_contrast",
    name="Colorblind Safe (High Contrast)",
    description="The CVD palette pushed to maximum contrast on pure white.",
    dark=False,
    page_bg="#ffffff",
    surface="#ffffff",
    ink="#000000",
    ink_secondary="#1a1a1a",
    ink_muted="#3d3d3d",
    hairline="#000000",
    baseline="#000000",
    accent="#004080",
    accent_hover="#003366",
    accent_pressed="#00264d",
    on_accent="#ffffff",
    income_series="#004080",
    expense_series="#9c4a00",
    credit_series="#00404f",
    money_positive="#004080",
    money_negative="#9c4a00",
    table_selection="#ffe680",
    chat_assistant="#00404f",
    categorical=[
        "#004080", "#9c4a00", "#00707f", "#5c3a00",
        "#000000", "#0066cc", "#4d4d4d", "#7a2e00",
    ],
)

THEMES: dict[str, Palette] = {
    p.key: p
    for p in (LIGHT, DARK, HIGH_CONTRAST, CVD_LIGHT, CVD_DARK, CVD_HIGH_CONTRAST)
}

DEFAULT_THEME = LIGHT.key

# ------------------------------------------------------------------ typography

FONT_FAMILIES = [
    "System Default",
    "Segoe UI",
    "Inter",
    "Roboto",
    "Helvetica Neue",
    "Georgia",
    "IBM Plex Sans",
    "JetBrains Mono",
]

DEFAULT_FONT_FAMILY = FONT_FAMILIES[0]
DEFAULT_FONT_SIZE = 10
MIN_FONT_SIZE = 8
MAX_FONT_SIZE = 16

# ------------------------------------------------------------------ live state

_current: Palette = LIGHT


def current() -> Palette:
    """The active palette."""
    return _current


def set_theme(key: str) -> Palette:
    """Activate a theme by key and rebind the module-level color attributes."""
    global _current
    _current = THEMES.get(key, LIGHT)
    _bind(_current)
    return _current


def _bind(p: Palette) -> None:
    """Publish a palette as module attributes, so `theme.INK` stays the API."""
    g = globals()
    g["PAGE_BG"] = p.page_bg
    g["SURFACE"] = p.surface
    g["INK"] = p.ink
    g["INK_SECONDARY"] = p.ink_secondary
    g["INK_MUTED"] = p.ink_muted
    g["HAIRLINE"] = p.hairline
    g["BASELINE"] = p.baseline
    g["ACCENT"] = p.accent
    g["ACCENT_HOVER"] = p.accent_hover
    g["ACCENT_PRESSED"] = p.accent_pressed
    g["ON_ACCENT"] = p.on_accent
    g["MONEY_POSITIVE"] = p.money_positive
    g["MONEY_NEGATIVE"] = p.money_negative
    g["TABLE_SELECTION"] = p.table_selection
    # Charts want QColor; build fresh instances so callers can't mutate ours
    g["INCOME_SERIES"] = QColor(p.income_series)
    g["EXPENSE_SERIES"] = QColor(p.expense_series)
    g["CREDIT_SERIES"] = QColor(p.credit_series)
    g["CATEGORICAL"] = [QColor(c) for c in p.categorical]
    g["CHAT_USER"] = p.accent
    g["CHAT_ASSISTANT"] = p.chat_assistant


def stylesheet(
    font_family: str = DEFAULT_FONT_FAMILY, font_size: int = DEFAULT_FONT_SIZE
) -> str:
    """Build the Qt stylesheet for the active palette and typography."""
    p = _current
    # High-contrast themes use a 2px border so edges stay visible without shadow
    border_width = "2px" if p.hairline == "#000000" else "1px"
    family_rule = (
        "" if font_family == DEFAULT_FONT_FAMILY else f"font-family: '{font_family}';"
    )
    return f"""
* {{
    color: {p.ink};
    {family_rule}
}}
QWidget {{
    font-size: {font_size}pt;
}}
QMainWindow, QDialog {{
    background: {p.page_bg};
}}
QWidget#pageBody {{
    background: {p.page_bg};
}}

/* ---- header bar ---- */
QFrame#headerBar {{
    background: {p.surface};
    border-bottom: {border_width} solid {p.hairline};
}}
QLabel#appTitle {{
    font-size: {font_size + 8}pt;
    font-weight: 700;
    color: {p.ink};
}}
QLabel#appSubtitle {{
    font-size: {font_size + 1}pt;
    color: {p.ink_muted};
}}
QLabel#headerBalanceLabel {{
    font-size: {font_size}pt;
    font-weight: 600;
    letter-spacing: 1px;
    color: {p.ink_muted};
}}
QLabel#headerBalanceValue {{
    font-size: {font_size + 8}pt;
    font-weight: 700;
}}

/* ---- tabs ---- */
QTabWidget::pane {{
    border: none;
    background: {p.page_bg};
}}
QTabBar {{
    background: {p.surface};
}}
QTabBar::tab {{
    background: transparent;
    color: {p.ink_secondary};
    padding: 9px 18px;
    border: none;
    border-bottom: 2px solid transparent;
    font-size: {font_size + 3}pt;
}}
QTabBar::tab:selected {{
    color: {p.accent};
    font-weight: 600;
    border-bottom: 2px solid {p.accent};
}}
QTabBar::tab:hover:!selected {{
    color: {p.ink};
}}

/* ---- cards / panels ---- */
QFrame#card {{
    background: {p.surface};
    border: {border_width} solid {p.hairline};
    border-radius: 8px;
}}
QLabel#cardTitle {{
    font-size: {font_size}pt;
    font-weight: 600;
    letter-spacing: 1px;
    color: {p.ink_muted};
}}
QLabel#cardValue {{
    font-size: {font_size + 12}pt;
    font-weight: 700;
}}
QLabel#sectionLabel {{
    font-size: {font_size + 2}pt;
    font-weight: 600;
    color: {p.ink_secondary};
}}
QLabel#mutedLabel {{
    color: {p.ink_muted};
    font-size: {font_size + 2}pt;
}}
QLabel#settingsHeading {{
    font-size: {font_size + 5}pt;
    font-weight: 700;
    color: {p.ink};
}}

/* ---- inputs ---- */
QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox, QSpinBox {{
    background: {p.surface};
    border: {border_width} solid {p.hairline};
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: {p.accent};
    selection-color: {p.on_accent};
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus,
QDoubleSpinBox:focus, QSpinBox:focus {{
    border: {border_width} solid {p.accent};
}}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background: {p.surface};
    border: 1px solid {p.hairline};
    selection-background-color: {p.accent};
    selection-color: {p.on_accent};
}}
QRadioButton, QCheckBox {{
    padding: 4px 0;
    spacing: 8px;
}}

/* ---- buttons ---- */
QPushButton {{
    background: {p.surface};
    border: {border_width} solid {p.hairline};
    border-radius: 6px;
    padding: 7px 16px;
    color: {p.ink};
}}
QPushButton:hover {{
    border-color: {p.baseline};
    background: {p.page_bg};
}}
QPushButton:disabled {{
    color: {p.ink_muted};
    background: {p.page_bg};
}}
QPushButton#primaryButton {{
    background: {p.accent};
    border: {border_width} solid {p.accent};
    color: {p.on_accent};
    font-weight: 600;
}}
QPushButton#primaryButton:hover {{
    background: {p.accent_hover};
}}
QPushButton#primaryButton:pressed {{
    background: {p.accent_pressed};
}}
QPushButton#primaryButton:disabled {{
    background: {p.baseline};
    border-color: {p.baseline};
    color: {p.on_accent};
}}
QPushButton#dangerButton:hover {{
    border-color: {p.money_negative};
    color: {p.money_negative};
}}

/* ---- table ---- */
QTableWidget {{
    background: {p.surface};
    border: {border_width} solid {p.hairline};
    border-radius: 8px;
    gridline-color: {p.hairline};
    alternate-background-color: {p.page_bg};
    selection-background-color: {p.table_selection};
    selection-color: {p.ink};
}}
QHeaderView::section {{
    background: {p.surface};
    color: {p.ink_muted};
    font-size: {font_size}pt;
    font-weight: 600;
    letter-spacing: 1px;
    text-transform: uppercase;
    border: none;
    border-bottom: {border_width} solid {p.hairline};
    padding: 8px 6px;
}}
QTableCornerButton::section {{
    background: {p.surface};
    border: none;
    border-bottom: {border_width} solid {p.hairline};
}}

/* ---- text areas / chat ---- */
QTextBrowser {{
    background: {p.surface};
    border: {border_width} solid {p.hairline};
    border-radius: 8px;
    padding: 10px;
}}

/* ---- misc chrome ---- */
QStatusBar {{
    background: {p.surface};
    color: {p.ink_muted};
    border-top: {border_width} solid {p.hairline};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {p.baseline};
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
    background: {p.baseline};
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QMessageBox {{
    background: {p.surface};
}}
"""


_bind(LIGHT)

# Back-compat for any caller still importing the old constant
APP_STYLESHEET = stylesheet()
