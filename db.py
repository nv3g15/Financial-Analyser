import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).parent / "finance.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                date        TEXT    NOT NULL,
                description TEXT    NOT NULL,
                amount      REAL    NOT NULL,
                category    TEXT    DEFAULT 'Uncategorized',
                type        TEXT    NOT NULL CHECK(type IN ('income', 'expense', 'savings')),
                source      TEXT    DEFAULT 'manual',
                created_at  TEXT    DEFAULT (datetime('now'))
            )
        """)
        conn.commit()


def add_transaction(date, description, amount, category="Uncategorized", type_="expense", source="manual"):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO transactions (date, description, amount, category, type, source) VALUES (?, ?, ?, ?, ?, ?)",
            (date, description, amount, category, type_, source),
        )
        conn.commit()


def get_transactions(limit=None, type_filter=None):
    with get_connection() as conn:
        query = "SELECT * FROM transactions"
        params = []
        if type_filter:
            query += " WHERE type = ?"
            params.append(type_filter)
        query += " ORDER BY date DESC"
        if limit:
            query += f" LIMIT {limit}"
        return conn.execute(query, params).fetchall()


def get_summary():
    with get_connection() as conn:
        type_rows = conn.execute("""
            SELECT
                type,
                COUNT(*)    AS count,
                SUM(amount) AS total,
                AVG(amount) AS average,
                MIN(date)   AS earliest,
                MAX(date)   AS latest
            FROM transactions
            GROUP BY type
        """).fetchall()

        category_rows = conn.execute("""
            SELECT category, COUNT(*) AS count, SUM(amount) AS total
            FROM transactions
            WHERE type = 'expense'
            GROUP BY category
            ORDER BY total DESC
        """).fetchall()

        return type_rows, category_rows


def get_monthly_summary():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                substr(date, 1, 7) AS month,
                type,
                SUM(amount)        AS total
            FROM transactions
            GROUP BY month, type
            ORDER BY month DESC
        """).fetchall()
