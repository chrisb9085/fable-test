"""AI Insights tab: one-click spending analysis."""

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from src.data.database import Database
from src.ui.widgets import NO_AI_MESSAGE
from src.ui.workers import InsightsWorker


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
