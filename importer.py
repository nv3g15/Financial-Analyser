import csv
import re
from datetime import datetime
from pathlib import Path

import db

DATE_FORMATS = [
    "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y",
    "%d %b %Y", "%d %B %Y", "%Y/%m/%d", "%d.%m.%Y",
    "%m-%d-%Y", "%b %d, %Y", "%d/%m/%y", "%m/%d/%y",
]


def parse_date(raw):
    raw = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return raw  # return as-is if nothing matched


def parse_amount(raw):
    if not raw or not raw.strip():
        return 0.0
    cleaned = re.sub(r"[£$€,\s]", "", raw.strip())
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def detect_columns(headers):
    hl = [h.lower().strip() for h in headers]

    def find(keywords, exclude=None):
        for i, h in enumerate(hl):
            if exclude and any(x in h for x in exclude):
                continue
            if any(k in h for k in keywords):
                return i
        return None

    return {
        "date": find(["date", "time", "posted", "transaction date", "trans date"]),
        "description": find(["description", "narrative", "details", "merchant",
                              "payee", "name", "memo", "reference", "particulars"]),
        "amount": find(["amount", "value", "sum"], exclude=["debit", "credit"]),
        "debit": find(["debit", "withdrawal", "dr", "debit amount"]),
        "credit": find(["credit", "deposit", "credit amount", " cr "], exclude=["card"]),
    }


def infer_type(amount, description=""):
    desc = description.lower()
    if any(k in desc for k in ["salary", "payroll", "income", "wage", "wages",
                                "deposit from", "transfer in", "refund"]):
        return "income"
    if any(k in desc for k in ["savings", "investment", "isa", "401k", "pension",
                                "transfer to savings", "sav acc"]):
        return "savings"
    return "income" if amount > 0 else "expense"


def import_csv(
    filepath,
    date_col=None,
    desc_col=None,
    amount_col=None,
    debit_col=None,
    credit_col=None,
    skip_rows=0,
):
    filepath = Path(filepath)
    if not filepath.exists():
        print(f"Error: file not found: {filepath}")
        return 0, 0

    imported = 0
    skipped = 0

    with open(filepath, newline="", encoding="utf-8-sig") as f:
        for _ in range(skip_rows):
            next(f)

        reader = csv.reader(f)
        headers = next(reader)

        detected = detect_columns(headers)
        d_col  = date_col   if date_col   is not None else detected["date"]
        n_col  = desc_col   if desc_col   is not None else detected["description"]
        a_col  = amount_col if amount_col is not None else detected["amount"]
        db_col = debit_col  if debit_col  is not None else detected["debit"]
        cr_col = credit_col if credit_col is not None else detected["credit"]

        def col_name(idx):
            return f'"{headers[idx]}"' if idx is not None and idx < len(headers) else "not found"

        print(f"\nDetected columns in '{filepath.name}':")
        print(f"  Date        → col {d_col}  {col_name(d_col)}")
        print(f"  Description → col {n_col}  {col_name(n_col)}")
        if a_col is not None:
            print(f"  Amount      → col {a_col}  {col_name(a_col)}")
        if db_col is not None:
            print(f"  Debit       → col {db_col}  {col_name(db_col)}")
        if cr_col is not None:
            print(f"  Credit      → col {cr_col}  {col_name(cr_col)}")
        print()

        for row_num, row in enumerate(reader, start=2):
            if not any(row):
                continue
            try:
                date = parse_date(row[d_col]) if d_col is not None and d_col < len(row) else datetime.now().strftime("%Y-%m-%d")
                description = row[n_col].strip() if n_col is not None and n_col < len(row) else f"Row {row_num}"

                if a_col is not None and a_col < len(row):
                    raw_amount = parse_amount(row[a_col])
                elif db_col is not None or cr_col is not None:
                    debit  = parse_amount(row[db_col]) if db_col is not None and db_col < len(row) and row[db_col].strip() else 0.0
                    credit = parse_amount(row[cr_col]) if cr_col is not None and cr_col < len(row) and row[cr_col].strip() else 0.0
                    raw_amount = credit - debit
                else:
                    skipped += 1
                    continue

                if raw_amount == 0.0:
                    skipped += 1
                    continue

                trans_type = infer_type(raw_amount, description)
                db.add_transaction(
                    date=date,
                    description=description,
                    amount=abs(raw_amount),
                    type_=trans_type,
                    source="csv",
                )
                imported += 1

            except Exception as e:
                print(f"  Warning: skipping row {row_num}: {e}")
                skipped += 1

    return imported, skipped
