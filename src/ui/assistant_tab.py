"""AI Assistant tab: chat interface over the budget database."""

import os

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from src.ai.chatbot import BudgetAssistant
from src.data.database import Database
from src.data.importer import SUPPORTED_EXTENSIONS
from src.ui import theme
from src.ui.widgets import NO_AI_MESSAGE
from src.ui.workers import AssistantWorker, ImportWorker


class AssistantTab(QWidget):
    transactions_changed = Signal()

    def __init__(self, db: Database, assistant: BudgetAssistant | None, parent=None):
        super().__init__(parent)
        self.assistant = assistant
        self.setObjectName("pageBody")
        self._worker: AssistantWorker | None = None
        # Speaker colors are baked into the chat HTML, so keep the transcript
        # and re-render it whenever the palette changes.
        self._transcript: list[tuple[str, str]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        self.chat_log = QTextBrowser()
        layout.addWidget(self.chat_log, stretch=1)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.attach_btn = QPushButton("📎")
        self.attach_btn.setToolTip("Import transactions from a spreadsheet (CSV or Excel)")
        self.attach_btn.setFixedWidth(40)
        self.attach_btn.clicked.connect(self.attach_spreadsheet)
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText(
            'Ask about your finances, e.g. "How much did I spend on groceries this month?"'
        )
        self.input_edit.returnPressed.connect(self.send)
        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("primaryButton")
        self.send_btn.clicked.connect(self.send)
        input_row.addWidget(self.attach_btn)
        input_row.addWidget(self.input_edit, stretch=1)
        input_row.addWidget(self.send_btn)
        layout.addLayout(input_row)

        if assistant is None:
            self.input_edit.setEnabled(False)
            self.send_btn.setEnabled(False)
            self.attach_btn.setEnabled(False)
            self.chat_log.setPlainText(NO_AI_MESSAGE)
        else:
            self._append(
                "Assistant",
                "Hi! I can answer questions about your spending and record new "
                "transactions for you. Try: *Create a $42.15 grocery purchase from "
                "Walmart using my debit card.* You can also click 📎 to import "
                "transactions from a CSV or Excel spreadsheet.",
            )

    def _append(self, who: str, text: str):
        self._transcript.append((who, text))
        self._write(who, text)

    def _write(self, who: str, text: str):
        color = theme.CHAT_USER if who == "You" else theme.CHAT_ASSISTANT
        self.chat_log.append(
            f'<span style="color:{color}; font-weight:600; font-size:11px; '
            f'letter-spacing:1px;">{who.upper()}</span>'
        )
        for line in text.split("\n"):
            self.chat_log.append(line if line.strip() else "")
        self.chat_log.append("")

    def on_theme_changed(self):
        """Re-render the transcript so earlier messages pick up the new colors."""
        if not self._transcript:
            return
        scrollbar = self.chat_log.verticalScrollBar()
        at_bottom = scrollbar.value() >= scrollbar.maximum() - 4
        position = scrollbar.value()
        self.chat_log.clear()
        for who, text in self._transcript:
            self._write(who, text)
        scrollbar.setValue(scrollbar.maximum() if at_bottom else position)

    def send(self):
        if self.assistant is None or self._worker is not None:
            return
        message = self.input_edit.text().strip()
        if not message:
            return
        self.input_edit.clear()
        self._append("You", message)
        self._set_busy(True)

        self._worker = AssistantWorker(self.assistant, message, self)
        self._worker.finished_ok.connect(self._on_answer)
        self._worker.failed.connect(self._on_error)
        self._worker.start()

    def attach_spreadsheet(self):
        if self.assistant is None or self._worker is not None:
            return
        pattern = " ".join(f"*{ext}" for ext in SUPPORTED_EXTENSIONS)
        path, _ = QFileDialog.getOpenFileName(
            self, "Import transactions from spreadsheet", "", f"Spreadsheets ({pattern})"
        )
        if not path:
            return
        self._append("You", f"📎 Importing transactions from {os.path.basename(path)}…")
        self._set_busy(True)

        self._worker = ImportWorker(self.assistant, path, self)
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

    def _set_busy(self, busy: bool):
        self.send_btn.setEnabled(not busy)
        self.input_edit.setEnabled(not busy)
        self.attach_btn.setEnabled(not busy)

    def _reset_input(self):
        self._worker = None
        self._set_busy(False)
        self.input_edit.setFocus()
