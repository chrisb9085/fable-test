"""Settings tab: theme, typography, and a live preview of the result."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.data.settings import Settings
from src.ui import theme
from src.ui.widgets import format_money


class SwatchStrip(QWidget):
    """The series + categorical colors of a palette, as a row of chips."""

    def __init__(self, palette: theme.Palette, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        colors = [
            palette.income_series,
            palette.expense_series,
            palette.credit_series,
        ] + palette.categorical[:5]
        for color in colors:
            chip = QFrame()
            chip.setFixedSize(18, 18)
            chip.setStyleSheet(
                f"background: {color}; border-radius: 3px; "
                f"border: 1px solid {palette.hairline};"
            )
            layout.addWidget(chip)
        layout.addStretch(1)


class ThemeCard(QFrame):
    """A selectable theme option: radio, name, description, and swatches."""

    def __init__(self, palette: theme.Palette, parent=None):
        super().__init__(parent)
        self.palette_def = palette
        self.setObjectName("card")
        layout = QGridLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setHorizontalSpacing(10)
        layout.setVerticalSpacing(2)

        self.radio = QRadioButton(palette.name)
        font = self.radio.font()
        font.setBold(True)
        self.radio.setFont(font)

        description = QLabel(palette.description)
        description.setObjectName("mutedLabel")
        description.setWordWrap(True)

        layout.addWidget(self.radio, 0, 0)
        layout.addWidget(SwatchStrip(palette), 0, 1, Qt.AlignRight)
        layout.addWidget(description, 1, 0, 1, 2)
        layout.setColumnStretch(0, 1)

    def mousePressEvent(self, event):
        # The whole card is a click target, not just the radio itself
        self.radio.setChecked(True)
        super().mousePressEvent(event)


class SettingsTab(QWidget):
    """Appearance preferences. Emits `settings_changed` on every edit so the
    window can restyle immediately — changes apply live, not on save."""

    settings_changed = Signal(Settings)

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setObjectName("pageBody")
        self._loading = False  # guards against feedback loops while populating

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll)

        body = QWidget()
        body.setObjectName("pageBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        scroll.setWidget(body)

        # -- theme ---------------------------------------------------------
        heading = QLabel("Theme")
        heading.setObjectName("settingsHeading")
        layout.addWidget(heading)

        self.theme_group = QButtonGroup(self)
        self.theme_group.setExclusive(True)
        self.theme_cards: dict[str, ThemeCard] = {}
        for palette in theme.THEMES.values():
            card = ThemeCard(palette)
            self.theme_group.addButton(card.radio)
            card.radio.toggled.connect(
                lambda checked, key=palette.key: self._on_theme_picked(key, checked)
            )
            self.theme_cards[palette.key] = card
            layout.addWidget(card)

        # -- typography ----------------------------------------------------
        type_heading = QLabel("Text")
        type_heading.setObjectName("settingsHeading")
        layout.addSpacing(6)
        layout.addWidget(type_heading)

        type_card = QFrame()
        type_card.setObjectName("card")
        type_layout = QGridLayout(type_card)
        type_layout.setContentsMargins(12, 12, 12, 12)
        type_layout.setHorizontalSpacing(12)
        type_layout.setVerticalSpacing(10)

        family_label = QLabel("Font")
        family_label.setObjectName("sectionLabel")
        self.font_combo = QComboBox()
        self.font_combo.addItems(theme.FONT_FAMILIES)
        self.font_combo.currentTextChanged.connect(self._on_font_family)

        size_label = QLabel("Size")
        size_label.setObjectName("sectionLabel")
        self.size_spin = QSpinBox()
        self.size_spin.setRange(theme.MIN_FONT_SIZE, theme.MAX_FONT_SIZE)
        self.size_spin.setSuffix(" pt")
        self.size_spin.valueChanged.connect(self._on_font_size)

        type_layout.addWidget(family_label, 0, 0)
        type_layout.addWidget(self.font_combo, 0, 1)
        type_layout.addWidget(size_label, 1, 0)
        type_layout.addWidget(self.size_spin, 1, 1)
        type_layout.setColumnStretch(2, 1)
        layout.addWidget(type_card)

        # -- preview -------------------------------------------------------
        preview_heading = QLabel("Preview")
        preview_heading.setObjectName("settingsHeading")
        layout.addSpacing(6)
        layout.addWidget(preview_heading)

        preview = QFrame()
        preview.setObjectName("card")
        preview_layout = QVBoxLayout(preview)
        preview_layout.setContentsMargins(14, 12, 14, 12)
        preview_layout.setSpacing(8)

        sample_title = QLabel("SAMPLE BALANCE")
        sample_title.setObjectName("cardTitle")
        self.preview_positive = QLabel(format_money(2840.55))
        self.preview_positive.setObjectName("cardValue")
        self.preview_negative = QLabel(format_money(-125.50))
        self.preview_negative.setObjectName("cardValue")

        money_row = QHBoxLayout()
        money_row.setSpacing(18)
        money_row.addWidget(self.preview_positive)
        money_row.addWidget(self.preview_negative)
        money_row.addStretch(1)

        self.preview_body = QLabel(
            "Body text renders in the selected font and size. Muted captions, "
            "chart series, and money colors all follow the active theme."
        )
        self.preview_body.setWordWrap(True)
        self.preview_muted = QLabel("Muted caption text")
        self.preview_muted.setObjectName("mutedLabel")

        button_row = QHBoxLayout()
        button_row.setSpacing(8)
        primary = QPushButton("Primary action")
        primary.setObjectName("primaryButton")
        button_row.addWidget(primary)
        button_row.addWidget(QPushButton("Secondary"))
        button_row.addStretch(1)

        preview_layout.addWidget(sample_title)
        preview_layout.addLayout(money_row)
        preview_layout.addWidget(self.preview_body)
        preview_layout.addWidget(self.preview_muted)
        self.preview_swatches = SwatchStrip(theme.current())
        preview_layout.addWidget(self.preview_swatches)
        preview_layout.addLayout(button_row)
        layout.addWidget(preview)

        # -- reset ---------------------------------------------------------
        reset_row = QHBoxLayout()
        reset_row.addStretch(1)
        reset_button = QPushButton("Reset to defaults")
        reset_button.clicked.connect(self._on_reset)
        reset_row.addWidget(reset_button)
        layout.addSpacing(4)
        layout.addLayout(reset_row)
        layout.addStretch(1)

        self._load_from_settings()

    # -- state ------------------------------------------------------------

    def _load_from_settings(self):
        """Push the current settings into the controls without re-emitting."""
        self._loading = True
        card = self.theme_cards.get(self.settings.theme)
        if card is None:  # unknown key in settings.json
            card = self.theme_cards[theme.DEFAULT_THEME]
        card.radio.setChecked(True)

        index = self.font_combo.findText(self.settings.font_family)
        self.font_combo.setCurrentIndex(index if index >= 0 else 0)
        self.size_spin.setValue(self.settings.font_size)
        self._loading = False
        self.refresh_preview()

    def _emit(self):
        if not self._loading:
            self.settings_changed.emit(self.settings)

    def _on_theme_picked(self, key: str, checked: bool):
        if checked:
            self.settings.theme = key
            self._emit()

    def _on_font_family(self, family: str):
        self.settings.font_family = family
        self._emit()

    def _on_font_size(self, size: int):
        self.settings.font_size = size
        self._emit()

    def _on_reset(self):
        defaults = Settings()
        self.settings.theme = defaults.theme
        self.settings.font_family = defaults.font_family
        self.settings.font_size = defaults.font_size
        self._load_from_settings()
        self.settings_changed.emit(self.settings)

    # -- theming ----------------------------------------------------------

    def refresh_preview(self):
        """Re-color the preview for the active palette. Called after a switch."""
        self.preview_positive.setStyleSheet(f"color: {theme.MONEY_POSITIVE};")
        self.preview_negative.setStyleSheet(f"color: {theme.MONEY_NEGATIVE};")
        # Swatches are per-palette widgets, so rebuild rather than restyle
        layout = self.preview_swatches.parentWidget().layout()
        index = layout.indexOf(self.preview_swatches)
        layout.removeWidget(self.preview_swatches)
        self.preview_swatches.deleteLater()
        self.preview_swatches = SwatchStrip(theme.current())
        layout.insertWidget(index, self.preview_swatches)

    def on_theme_changed(self):
        self.refresh_preview()
