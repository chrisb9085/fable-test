"""AI Budget Assistant: natural-language Q&A, transaction entry, and
spreadsheet import.

The assistant is given four tools backed by the SQLite database:
search_transactions, create_transaction, get_financial_summary, and
import_spreadsheet. The provider (Anthropic or OpenAI) runs the tool loop
and returns a final text answer.
"""

import json
from datetime import date

from src.ai.provider import AIProvider
from src.data import importer
from src.data.database import Database
from src.data.models import CATEGORIES, PAYMENT_METHODS

TOOLS = [
    {
        "name": "search_transactions",
        "description": (
            "Search the transaction history. Call this whenever the user asks about "
            "specific purchases, merchants, categories, dates, or amounts. Returns a "
            "JSON list of matching transactions (amounts are signed: negative = expense, "
            "positive = income)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "search": {
                    "type": "string",
                    "description": "Free-text match against description, category, and payment method (e.g. 'Walmart', 'Amazon').",
                },
                "category": {"type": "string", "description": "Exact category name to filter by."},
                "transaction_type": {"type": "string", "enum": ["expense", "income"]},
                "start_date": {"type": "string", "description": "Earliest date, YYYY-MM-DD."},
                "end_date": {"type": "string", "description": "Latest date, YYYY-MM-DD."},
                "limit": {"type": "integer", "description": "Max results to return (default 50)."},
            },
        },
    },
    {
        "name": "create_transaction",
        "description": (
            "Create a new transaction. Call this when the user asks to record, add, or "
            "log a purchase, expense, or income. Amount must be a positive number; the "
            "sign is derived from transaction_type."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "YYYY-MM-DD. Defaults to today if omitted."},
                "category": {
                    "type": "string",
                    "description": f"Category. Prefer one of: {', '.join(CATEGORIES)}.",
                },
                "description": {"type": "string", "description": "Merchant or short description, e.g. 'Walmart'."},
                "payment_method": {
                    "type": "string",
                    "description": f"Prefer one of: {', '.join(PAYMENT_METHODS)}.",
                },
                "amount": {"type": "number", "description": "Positive amount, e.g. 42.15."},
                "transaction_type": {"type": "string", "enum": ["expense", "income"]},
            },
            "required": ["category", "amount", "transaction_type"],
        },
    },
    {
        "name": "get_financial_summary",
        "description": (
            "Get aggregate financial statistics: income, spending by category, a "
            "month-by-month breakdown, the current cash balance, and the outstanding "
            "credit card balance owed. Expenses come three ways: 'expenses' (all "
            "spending), 'cash_outflow' (money that actually left the account: "
            "non-card spending plus credit card payments), and 'credit_charges' "
            "(new spending put on the card). 'net' is income minus cash outflow. "
            "Call this for questions about totals, averages, balances, biggest "
            "categories, or trends."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "start_date": {"type": "string", "description": "Earliest date, YYYY-MM-DD. Omit for all time."},
                "end_date": {"type": "string", "description": "Latest date, YYYY-MM-DD. Omit for all time."},
            },
        },
    },
    {
        "name": "import_spreadsheet",
        "description": (
            "Import all rows of the spreadsheet the user just uploaded into the "
            "transaction database. You are shown the column names and a preview of "
            "the rows; your job is to map each transaction field to a source column "
            "(or a constant) and call this tool ONCE. The app then applies your "
            "mapping to every row — you do not list the rows yourself. Only call this "
            "when a spreadsheet has been uploaded."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "date": {
                    "type": "object",
                    "description": "Where the transaction date comes from.",
                    "properties": {
                        "column": {"type": "string", "description": "Source column holding the date."},
                        "constant": {"type": "string", "description": "A fixed YYYY-MM-DD date for every row (rare)."},
                    },
                },
                "amount": {
                    "type": "object",
                    "description": "Where the amount comes from. Values may be like '$1,234.56' or '(52.31)'.",
                    "properties": {
                        "column": {"type": "string", "description": "Source column holding the amount."},
                    },
                },
                "transaction_type": {
                    "type": "object",
                    "description": "How to decide income vs expense for each row.",
                    "properties": {
                        "mode": {
                            "type": "string",
                            "enum": ["sign", "column", "constant"],
                            "description": (
                                "'sign': negative/parenthesized amount = expense, positive = income. "
                                "'column': read a type/debit-credit column. 'constant': all rows are one type."
                            ),
                        },
                        "column": {"type": "string", "description": "Type column (when mode='column')."},
                        "constant": {
                            "type": "string",
                            "enum": ["income", "expense"],
                            "description": "Fixed type (when mode='constant').",
                        },
                    },
                    "required": ["mode"],
                },
                "category": {
                    "type": "object",
                    "description": f"Category source. Prefer known categories: {', '.join(CATEGORIES)}.",
                    "properties": {
                        "column": {"type": "string"},
                        "constant": {"type": "string", "description": "Fixed category if the file has none (e.g. 'Other')."},
                    },
                },
                "description": {
                    "type": "object",
                    "properties": {"column": {"type": "string"}, "constant": {"type": "string"}},
                },
                "payment_method": {
                    "type": "object",
                    "description": f"Payment method source. Known values: {', '.join(PAYMENT_METHODS)}.",
                    "properties": {"column": {"type": "string"}, "constant": {"type": "string"}},
                },
            },
            "required": ["date", "amount", "transaction_type"],
        },
    },
]

SYSTEM_PROMPT = """\
You are the AI assistant inside a personal budget tracking app. Today's date is {today}.

The user's finances live in a local SQLite database of transactions with fields:
date, category, description, payment method, amount, and type (income/expense).
Use the provided tools to answer questions and to create transactions — never
guess numbers you can look up.

Guidelines:
- When the user asks about spending, purchases, totals, or trends, query the
  data first, then answer with concrete figures formatted as currency (e.g. $42.15).
- When the user asks to record a purchase or income, call create_transaction.
  Use today's date unless they say otherwise, and confirm what you recorded.
- Relative dates ("this month", "last week", "this year") are relative to today.
- Cash and credit are tracked separately. An expense paid with "Credit Card"
  adds to the credit balance owed and does not reduce the current (cash)
  balance. Paying the card off is an expense in the "Credit Payment" category,
  which reduces both the credit balance owed and the cash balance. Record card
  payoffs that way, and use the payment method the money actually came from.
- When asked what they spent, answer with total expenses — that is what people
  mean by spending. Use cash outflow for questions about money actually leaving
  the account, affording something, or reconciling the balance. Don't add the
  two together; card charges are already inside total expenses.
- Keep answers short and friendly. If a search returns nothing, say so plainly.
- When the user uploads a spreadsheet, inspect the columns and preview, map each
  field to a source column, and call import_spreadsheet exactly once. Infer the
  transaction type: use mode 'sign' when the file has one signed amount column,
  mode 'column' when there is a type/debit-credit column, or mode 'constant' if
  the whole file is clearly one type. After importing, briefly summarize how many
  transactions were added and note any rows that were skipped.
"""

IMPORT_INSTRUCTION = """\
The user uploaded a spreadsheet named "{filename}" to import as transactions.
It has {n} data rows and these columns:

{columns}

Here is a preview of the first rows:

{preview}

Map each transaction field to a source column (or a constant) and call
import_spreadsheet once to import ALL {n} rows. Do not list the rows yourself —
the app applies your mapping to every row.
"""


class BudgetAssistant:
    """Holds the visible chat history and dispatches tool calls to the DB."""

    def __init__(self, db: Database, provider: AIProvider):
        self.db = db
        self.provider = provider
        self.history: list[dict] = []  # {"role": "user"|"assistant", "content": str}
        self.transactions_changed = False  # set when the AI creates/imports transactions
        self._pending_sheet: importer.ParsedSheet | None = None

    def ask(self, user_message: str) -> str:
        self.transactions_changed = False
        self.history.append({"role": "user", "content": user_message})
        return self._run()

    def import_file(self, path: str) -> str:
        """Parse an uploaded spreadsheet and let the assistant import it."""
        self.transactions_changed = False
        sheet = importer.parse_spreadsheet(path)  # may raise importer.ImportError
        self._pending_sheet = sheet
        instruction = IMPORT_INSTRUCTION.format(
            filename=sheet.filename,
            n=sheet.row_count,
            columns=", ".join(sheet.columns),
            preview=importer.preview_text(sheet),
        )
        self.history.append({"role": "user", "content": instruction})
        try:
            return self._run()
        finally:
            self._pending_sheet = None

    def _run(self) -> str:
        system = SYSTEM_PROMPT.format(today=date.today().isoformat())
        answer = self.provider.chat_with_tools(system, self.history, TOOLS, self._execute_tool)
        if not answer:
            answer = "(no response)"
        self.history.append({"role": "assistant", "content": answer})
        return answer

    # ------------------------------------------------------------ tool calls

    def _execute_tool(self, name: str, args: dict) -> str:
        try:
            if name == "search_transactions":
                return self._search_transactions(args)
            if name == "create_transaction":
                return self._create_transaction(args)
            if name == "get_financial_summary":
                return self._financial_summary(args)
            if name == "import_spreadsheet":
                return self._import_spreadsheet(args)
            return f"Unknown tool: {name}"
        except Exception as exc:  # report bad tool input back to the model
            return f"Error executing {name}: {exc}"

    def _search_transactions(self, args: dict) -> str:
        transactions = self.db.list_transactions(
            search=args.get("search"),
            category=args.get("category"),
            transaction_type=args.get("transaction_type"),
            start_date=args.get("start_date"),
            end_date=args.get("end_date"),
            limit=args.get("limit") or 50,
        )
        payload = [
            {
                "id": t.id,
                "date": t.date,
                "category": t.category,
                "description": t.description,
                "payment_method": t.payment_method,
                "amount": t.amount,
                "type": t.transaction_type,
            }
            for t in transactions
        ]
        return json.dumps({"count": len(payload), "transactions": payload})

    def _create_transaction(self, args: dict) -> str:
        transaction = self.db.add_transaction(
            date_str=args.get("date") or date.today().isoformat(),
            category=args.get("category", "Other"),
            description=args.get("description", ""),
            payment_method=args.get("payment_method", "Other"),
            amount=float(args["amount"]),
            transaction_type=args["transaction_type"],
        )
        self.transactions_changed = True
        return json.dumps(
            {
                "created": True,
                "id": transaction.id,
                "date": transaction.date,
                "category": transaction.category,
                "description": transaction.description,
                "payment_method": transaction.payment_method,
                "amount": transaction.amount,
                "type": transaction.transaction_type,
            }
        )

    def _import_spreadsheet(self, args: dict) -> str:
        if self._pending_sheet is None:
            return json.dumps(
                {"error": "No spreadsheet is pending import. Ask the user to upload a file first."}
            )
        transactions, errors = importer.build_transactions(self._pending_sheet, args)
        imported = self.db.add_transactions_bulk(transactions)
        if imported:
            self.transactions_changed = True

        income = sum(1 for t in transactions if t["transaction_type"] == "income")
        expenses = imported - income
        return json.dumps(
            {
                "imported": imported,
                "income_rows": income,
                "expense_rows": expenses,
                "skipped": len(errors),
                "sample_errors": errors[:5],
                "source_file": self._pending_sheet.filename,
                "source_rows": self._pending_sheet.row_count,
            }
        )

    def _financial_summary(self, args: dict) -> str:
        start, end = args.get("start_date"), args.get("end_date")
        totals = self.db.totals(start, end)
        breakdown = self.db.category_breakdown(start, end)
        monthly = self.db.monthly_summary(months=12)
        return json.dumps(
            {
                "totals": totals,
                "spending_by_category": [{"category": c, "total": v} for c, v in breakdown],
                "monthly": [
                    {"month": m, "income": i, "cash_outflow": c, "credit_charges": cc}
                    for m, i, c, cc in monthly
                ],
                "current_balance": self.db.balance(),
                "credit_card_balance_owed": self.db.credit_balance(),
            }
        )
