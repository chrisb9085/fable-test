"""Tests for spreadsheet parsing, value normalization, and mapping."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data import importer  # noqa: E402
from src.data.database import Database  # noqa: E402


class NormalizeTests(unittest.TestCase):
    def test_normalize_amount(self):
        self.assertEqual(importer.normalize_amount("$1,234.56"), 1234.56)
        self.assertEqual(importer.normalize_amount("(52.31)"), -52.31)
        self.assertEqual(importer.normalize_amount("-40"), -40.0)
        self.assertEqual(importer.normalize_amount("  86.42  "), 86.42)
        with self.assertRaises(ValueError):
            importer.normalize_amount("")

    def test_normalize_date(self):
        self.assertEqual(importer.normalize_date("2026-07-01"), "2026-07-01")
        self.assertEqual(importer.normalize_date("07/01/2026"), "2026-07-01")
        self.assertEqual(importer.normalize_date("7/1/26"), "2026-07-01")
        self.assertEqual(importer.normalize_date("2026-07-01 00:00:00"), "2026-07-01")
        with self.assertRaises(ValueError):
            importer.normalize_date("not a date")


class ParseTests(unittest.TestCase):
    def _write(self, text: str, suffix=".csv") -> str:
        fd, path = tempfile.mkstemp(suffix=suffix)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        self.addCleanup(os.unlink, path)
        return path

    def test_parse_csv(self):
        path = self._write(
            "date,category,amount,type\n"
            "2026-07-01,Groceries,50,expense\n"
            "\n"  # blank line should be skipped
            "2026-07-02,Salary,1000,income\n"
        )
        sheet = importer.parse_spreadsheet(path)
        self.assertEqual(sheet.columns, ["date", "category", "amount", "type"])
        self.assertEqual(sheet.row_count, 2)
        self.assertEqual(sheet.rows[0]["category"], "Groceries")

    def test_parse_xlsx(self):
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.append(["Txn Date", "Memo", "Amount"])
        ws.append(["2026-07-01", "Coffee", -4.50])
        ws.append(["2026-07-02", "Refund", 12.00])
        fd, path = tempfile.mkstemp(suffix=".xlsx")
        os.close(fd)
        wb.save(path)
        self.addCleanup(os.unlink, path)

        sheet = importer.parse_spreadsheet(path)
        self.assertEqual(sheet.columns, ["Txn Date", "Memo", "Amount"])
        self.assertEqual(sheet.row_count, 2)
        self.assertEqual(sheet.rows[0]["Amount"], "-4.5")

    def test_unsupported_extension(self):
        path = self._write("nope", suffix=".txt")
        with self.assertRaises(importer.ImportError):
            importer.parse_spreadsheet(path)

    def test_empty_file(self):
        path = self._write("date,amount\n")  # header only
        with self.assertRaises(importer.ImportError):
            importer.parse_spreadsheet(path)


class BuildTransactionsTests(unittest.TestCase):
    def _sheet(self, columns, rows):
        return importer.ParsedSheet("f.csv", columns, rows)

    def test_signed_amount_mapping(self):
        sheet = self._sheet(
            ["Date", "Amount", "Desc"],
            [
                {"Date": "07/01/2026", "Amount": "-50.00", "Desc": "Walmart"},
                {"Date": "07/02/2026", "Amount": "1000.00", "Desc": "Paycheck"},
            ],
        )
        mapping = {
            "date": {"column": "Date"},
            "amount": {"column": "Amount"},
            "transaction_type": {"mode": "sign"},
            "description": {"column": "Desc"},
            "category": {"constant": "Imported"},
        }
        txns, errors = importer.build_transactions(sheet, mapping)
        self.assertEqual(errors, [])
        self.assertEqual(txns[0]["transaction_type"], "expense")
        self.assertEqual(txns[0]["amount"], 50.0)  # stored as magnitude
        self.assertEqual(txns[0]["category"], "Imported")
        self.assertEqual(txns[1]["transaction_type"], "income")

    def test_debit_credit_columns(self):
        # Bank-export shape: separate Debit/Credit columns; map via constant type
        sheet = self._sheet(
            ["Date", "Debit", "Credit"],
            [
                {"Date": "2026-07-02", "Debit": "86.42", "Credit": ""},
                {"Date": "2026-07-09", "Debit": "", "Credit": "350.00"},
            ],
        )
        # Expenses: amount from Debit, all expense
        exp_map = {
            "date": {"column": "Date"},
            "amount": {"column": "Debit"},
            "transaction_type": {"mode": "constant", "constant": "expense"},
        }
        txns, errors = importer.build_transactions(sheet, exp_map)
        # Second row has empty Debit -> error, first row imports
        self.assertEqual(len(txns), 1)
        self.assertEqual(len(errors), 1)
        self.assertEqual(txns[0]["transaction_type"], "expense")
        self.assertEqual(txns[0]["amount"], 86.42)

    def test_type_column_coercion(self):
        sheet = self._sheet(
            ["Date", "Amount", "Kind"],
            [
                {"Date": "2026-07-01", "Amount": "50", "Kind": "DEBIT"},
                {"Date": "2026-07-02", "Amount": "1000", "Kind": "credit"},
            ],
        )
        mapping = {
            "date": {"column": "Date"},
            "amount": {"column": "Amount"},
            "transaction_type": {"mode": "column", "column": "Kind"},
        }
        txns, _ = importer.build_transactions(sheet, mapping)
        self.assertEqual(txns[0]["transaction_type"], "expense")
        self.assertEqual(txns[1]["transaction_type"], "income")

    def test_bad_rows_collected(self):
        sheet = self._sheet(
            ["Date", "Amount"],
            [
                {"Date": "2026-07-01", "Amount": "10"},
                {"Date": "garbage", "Amount": "20"},
                {"Date": "2026-07-03", "Amount": "notmoney"},
            ],
        )
        mapping = {
            "date": {"column": "Date"},
            "amount": {"column": "Amount"},
            "transaction_type": {"mode": "sign"},
        }
        txns, errors = importer.build_transactions(sheet, mapping)
        self.assertEqual(len(txns), 1)
        self.assertEqual(len(errors), 2)


class BulkInsertTests(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = Database(self.path)

    def tearDown(self):
        self.db.close()
        os.unlink(self.path)

    def test_add_transactions_bulk(self):
        rows = [
            {"date_str": "2026-07-01", "category": "Groceries", "description": "W",
             "payment_method": "Cash", "amount": 50, "transaction_type": "expense"},
            {"date_str": "2026-07-02", "category": "Salary", "description": "P",
             "payment_method": "Bank Transfer", "amount": 1000, "transaction_type": "income"},
        ]
        n = self.db.add_transactions_bulk(rows)
        self.assertEqual(n, 2)
        self.assertAlmostEqual(self.db.balance(), 950)
        self.assertEqual(self.db.add_transactions_bulk([]), 0)


if __name__ == "__main__":
    unittest.main()
