"""Background threads for AI calls so the UI never blocks."""

from PySide6.QtCore import QThread, Signal

from src.ai.chatbot import BudgetAssistant
from src.ai.insights import generate_insights
from src.ai.provider import get_provider
from src.data.database import Database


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


class ImportWorker(QThread):
    """Parse an uploaded spreadsheet and let the assistant import it."""

    finished_ok = Signal(str, bool)  # answer, transactions_changed
    failed = Signal(str)

    def __init__(self, assistant: BudgetAssistant, path: str, parent=None):
        super().__init__(parent)
        self._assistant = assistant
        self._path = path

    def run(self):
        try:
            answer = self._assistant.import_file(self._path)
            self.finished_ok.emit(answer, self._assistant.transactions_changed)
        except Exception as exc:
            self.failed.emit(str(exc))
