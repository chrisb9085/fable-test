"""Main application window: header bar + tabbed pages, kept in sync."""

from PySide6.QtWidgets import QMainWindow, QTabWidget, QVBoxLayout, QWidget

from src.ai.chatbot import BudgetAssistant
from src.ai.provider import get_provider
from src.data.database import Database
from src.ui.assistant_tab import AssistantTab
from src.ui.dashboard_tab import DashboardTab
from src.ui.insights_tab import InsightsTab
from src.ui.transactions_tab import TransactionsTab
from src.ui.widgets import HeaderBar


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
