"""Spreadsheet import: parse CSV/XLSX files and apply an AI-supplied column
mapping to produce normalized transactions.

The AI assistant inspects a small preview and returns a *mapping* (which source
column feeds each transaction field); this module then applies that mapping to
*every* row in Python. That keeps large files cheap — the model never has to
echo hundreds of rows back through a tool call.
"""

import csv
import os
from dataclasses import dataclass
from datetime import date, datetime

SUPPORTED_EXTENSIONS = (".csv", ".xlsx", ".xlsm")

# Date formats tried in order. US-style month-first is preferred for ambiguous
# values (m/d/y) since that matches the app's sample data.
_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%m-%d-%Y",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%d-%b-%Y",
    "%d %b %Y",
)

MAX_PREVIEW_ROWS = 20


class ImportError(Exception):
    """Raised when a file can't be read or has no usable data."""


@dataclass
class ParsedSheet:
    filename: str
    columns: list[str]
    rows: list[dict[str, str]]  # each row keyed by column name, values as strings

    @property
    def row_count(self) -> int:
        return len(self.rows)


# --------------------------------------------------------------------- parsing


def parse_spreadsheet(path: str) -> ParsedSheet:
    """Read a CSV or XLSX file into a ParsedSheet (header row + string cells)."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".csv":
        columns, rows = _read_csv(path)
    elif ext in (".xlsx", ".xlsm"):
        columns, rows = _read_xlsx(path)
    else:
        raise ImportError(
            f"Unsupported file type '{ext}'. Supported: {', '.join(SUPPORTED_EXTENSIONS)}."
        )

    if not columns:
        raise ImportError("The file appears to be empty (no header row found).")
    if not rows:
        raise ImportError("The file has a header but no data rows.")
    return ParsedSheet(os.path.basename(path), columns, rows)


def _read_csv(path: str) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        try:
            header = next(reader)
        except StopIteration:
            return [], []
        columns = [h.strip() for h in header]
        rows = []
        for raw in reader:
            if not any(cell.strip() for cell in raw):
                continue  # skip blank lines
            row = {columns[i]: (raw[i].strip() if i < len(raw) else "") for i in range(len(columns))}
            rows.append(row)
    return columns, rows


def _read_xlsx(path: str) -> tuple[list[str], list[dict[str, str]]]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise ImportError(
            "Reading .xlsx files requires the 'openpyxl' package (pip install openpyxl)."
        ) from exc

    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    try:
        header = next(rows_iter)
    except StopIteration:
        wb.close()
        return [], []

    columns = [str(h).strip() if h is not None else f"Column {i + 1}" for i, h in enumerate(header)]
    rows = []
    for raw in rows_iter:
        if raw is None or not any(cell is not None and str(cell).strip() for cell in raw):
            continue
        row = {}
        for i, col in enumerate(columns):
            row[col] = _cell_to_str(raw[i]) if i < len(raw) else ""
        rows.append(row)
    wb.close()
    return columns, rows


def _cell_to_str(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def preview_text(sheet: ParsedSheet, limit: int = MAX_PREVIEW_ROWS) -> str:
    """Render the first `limit` rows as a plain text table for the model."""
    lines = [" | ".join(sheet.columns)]
    lines.append(" | ".join("-" * max(3, len(c)) for c in sheet.columns))
    for row in sheet.rows[:limit]:
        lines.append(" | ".join(row.get(col, "") for col in sheet.columns))
    if sheet.row_count > limit:
        lines.append(f"… ({sheet.row_count - limit} more rows)")
    return "\n".join(lines)


# ----------------------------------------------------------------- normalizing


def normalize_amount(raw: str) -> float:
    """Parse a money string like '$1,234.56' or '(52.31)' into a float.

    Parentheses and a leading '-' both mean negative.
    """
    s = str(raw).strip()
    if not s:
        raise ValueError("empty amount")
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1]
    s = s.replace("$", "").replace(",", "").replace(" ", "").replace("USD", "")
    if s.startswith("-"):
        negative = True
        s = s[1:]
    if s.startswith("+"):
        s = s[1:]
    value = float(s)
    return -value if negative else value


def normalize_date(raw) -> str:
    """Parse a date cell into ISO 'YYYY-MM-DD'."""
    if isinstance(raw, (datetime, date)):
        return raw.strftime("%Y-%m-%d") if isinstance(raw, datetime) else raw.isoformat()
    s = str(raw).strip()
    if not s:
        raise ValueError("empty date")
    # Trim a trailing time component ("2026-07-01 00:00:00")
    s_date = s.split(" ")[0].split("T")[0]
    for candidate in (s, s_date):
        for fmt in _DATE_FORMATS:
            try:
                return datetime.strptime(candidate, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
    raise ValueError(f"unrecognized date '{s}'")


# ------------------------------------------------------------ apply the mapping

# A field mapping is a dict describing where a transaction field comes from:
#   {"column": "Txn Date"}      -> take the value from that source column
#   {"constant": "Groceries"}   -> use a fixed value for every row
# transaction_type additionally supports {"mode": "sign"} to derive
# income/expense from the amount's sign.


def _resolve(spec: dict | None, row: dict[str, str]) -> str | None:
    if not spec:
        return None
    column = spec.get("column")
    if column:
        return row.get(column, "")
    if "constant" in spec:
        return spec["constant"]
    return None


def build_transactions(sheet: ParsedSheet, mapping: dict) -> tuple[list[dict], list[str]]:
    """Apply `mapping` to every row. Returns (transactions, per-row errors).

    Each transaction dict matches Database.add_transaction keyword args:
    date_str, category, description, payment_method, amount, transaction_type.
    Amount is stored as a positive magnitude; the type carries the sign.
    """
    date_spec = mapping.get("date")
    amount_spec = mapping.get("amount")
    type_spec = mapping.get("transaction_type") or {}
    category_spec = mapping.get("category")
    description_spec = mapping.get("description")
    payment_spec = mapping.get("payment_method")

    if not date_spec or not amount_spec:
        raise ValueError("mapping must include 'date' and 'amount'")

    type_mode = type_spec.get("mode", "column" if type_spec.get("column") else "constant")

    transactions: list[dict] = []
    errors: list[str] = []

    for i, row in enumerate(sheet.rows, start=2):  # row 1 is the header
        try:
            iso_date = normalize_date(_resolve(date_spec, row))
            signed = normalize_amount(_resolve(amount_spec, row))

            if type_mode == "sign":
                ttype = "expense" if signed < 0 else "income"
            elif type_mode == "column":
                raw_type = (_resolve(type_spec, row) or "").strip().lower()
                ttype = _coerce_type(raw_type, signed)
            else:  # constant
                ttype = (type_spec.get("constant") or "expense").strip().lower()
                if ttype not in ("income", "expense"):
                    ttype = "expense"

            transactions.append(
                {
                    "date_str": iso_date,
                    "category": (_resolve(category_spec, row) or "Other").strip() or "Other",
                    "description": (_resolve(description_spec, row) or "").strip(),
                    "payment_method": (_resolve(payment_spec, row) or "Other").strip() or "Other",
                    "amount": abs(signed),
                    "transaction_type": ttype,
                }
            )
        except (ValueError, KeyError) as exc:
            errors.append(f"Row {i}: {exc}")

    return transactions, errors


def _coerce_type(raw_type: str, signed_amount: float) -> str:
    """Map a free-text type cell to 'income' or 'expense'."""
    if raw_type in ("income", "credit", "deposit", "cr", "in"):
        return "income"
    if raw_type in ("expense", "debit", "withdrawal", "dr", "out", "purchase"):
        return "expense"
    # Fall back to the amount's sign when the label is unfamiliar
    return "expense" if signed_amount < 0 else "income"
