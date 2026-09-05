"""Main application window: header bar + tabbed pages, kept in sync."""

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.ai.chatbot import BudgetAssistant
from src.ai.provider import get_provider
from src.data.database import Database
from src.data.settings import Settings
from src.ui import theme
from src.ui.assistant_tab import AssistantTab
from src.ui.dashboard_tab import DashboardTab
from src.ui.insights_tab import InsightsTab
from src.ui.settings_tab import SettingsTab
from src.ui.transactions_tab import TransactionsTab
from src.ui.widgets import HeaderBar


class MainWindow(QMainWindow):
    def __init__(self, db: Database, settings: Settings | None = None):
        super().__init__()
        self.setWindowTitle("Budget Tracker")
        self.resize(1080, 700)
        self.settings = settings or Settings()

        provider = get_provider()
        assistant = BudgetAssistant(db, provider) if provider else None

        self.header = HeaderBar(db)

        self.tabs = QTabWidget()
        self.transactions_tab = TransactionsTab(db)
        self.dashboard_tab = DashboardTab(db)
        self.insights_tab = InsightsTab(db, ai_available=provider is not None)
        self.assistant_tab = AssistantTab(db, assistant)
        self.settings_tab = SettingsTab(self.settings)

        self.tabs.addTab(self.transactions_tab, "Transactions")
        self.tabs.addTab(self.dashboard_tab, "Dashboard")
        self.tabs.addTab(self.insights_tab, "AI Insights")
        self.tabs.addTab(self.assistant_tab, "AI Assistant")
        self.tabs.addTab(self.settings_tab, "Settings")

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
        self.settings_tab.settings_changed.connect(self._on_settings_changed)

        provider_name = provider.name.capitalize() if provider else "disabled (no API key)"
        self.statusBar().showMessage(f"Database: {db.path}   |   AI provider: {provider_name}")

    def _on_tab_changed(self, index: int):
        if self.tabs.widget(index) is self.dashboard_tab:
            self.dashboard_tab.on_data_changed()

    def _on_settings_changed(self, settings: Settings):
        """Apply appearance settings live, then persist them."""
        apply_appearance(settings)
        # Colors captured into widgets at build time don't come from the
        # stylesheet, so every view that paints its own has to repaint.
        self.header.refresh()
        self.dashboard_tab.on_theme_changed()
        self.transactions_tab.refresh()
        self.assistant_tab.on_theme_changed()
        self.settings_tab.on_theme_changed()
        settings.save()


def apply_appearance(settings: Settings) -> None:
    """Activate the chosen palette and restyle the whole application."""
    theme.set_theme(settings.theme)
    app = QApplication.instance()
    if app is None:
        return
    font = app.font()
    if settings.font_family != theme.DEFAULT_FONT_FAMILY:
        font.setFamily(settings.font_family)
    font.setPointSize(settings.font_size)
    app.setFont(font)
    app.setStyleSheet(theme.stylesheet(settings.font_family, settings.font_size))
