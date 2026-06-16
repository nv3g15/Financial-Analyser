#!/usr/bin/env python3
"""Personal Finance Tracker — CLI entry point."""

import argparse
import sys
from datetime import datetime

import db
import importer
import insights


# ─── command handlers ─────────────────────────────────────────────────────────

def cmd_import(args):
    db.init_db()
    print(f"Importing from: {args.file}")
    imported, skipped = importer.import_csv(
        args.file,
        date_col=args.date_col,
        desc_col=args.desc_col,
        amount_col=args.amount_col,
        debit_col=args.debit_col,
        credit_col=args.credit_col,
        skip_rows=args.skip_rows,
    )
    print(f"Result: {imported} imported, {skipped} skipped.")


def cmd_add(args):
    db.init_db()
    date = args.date or datetime.now().strftime("%Y-%m-%d")
    db.add_transaction(
        date=date,
        description=args.description,
        amount=abs(args.amount),
        category=args.category,
        type_=args.type,
        source="manual",
    )
    print(f"Added {args.type}: £{abs(args.amount):.2f}  '{args.description}'  [{date}]")


def cmd_list(args):
    db.init_db()
    rows = db.get_transactions(limit=args.limit, type_filter=args.type)
    if not rows:
        print("No transactions found.")
        return
    print(f"\n{'Date':<12} {'Type':<10} {'Amount':>10}  {'Description'}")
    print("─" * 70)
    for t in rows:
        print(f"{t['date']:<12} {t['type']:<10} £{t['amount']:>9.2f}  {t['description'][:45]}")
    print(f"\n{len(rows)} transaction(s) shown.")


def cmd_summary(args):
    db.init_db()
    type_rows, category_rows = db.get_summary()
    if not type_rows:
        print("No transactions found.")
        return

    print("\n=== FINANCIAL SUMMARY ===\n")
    for r in type_rows:
        print(f"  {r['type'].capitalize():<10}  total: £{r['total']:>10.2f}  "
              f"count: {r['count']:>4}  avg: £{r['average']:>8.2f}")

    if category_rows:
        print("\n=== TOP EXPENSE CATEGORIES ===\n")
        for r in category_rows[:10]:
            print(f"  {r['category']:<28} £{r['total']:>10.2f}  ({r['count']} txns)")


def cmd_insights(args):
    db.init_db()
    insights.get_insights()


# ─── CLI definition ───────────────────────────────────────────────────────────

EPILOG = """
examples:
  # Import a bank statement (columns auto-detected)
  python main.py import statement.csv

  # Import with explicit 0-based column indices
  python main.py import statement.csv --date-col 0 --desc-col 2 --amount-col 3

  # Import where debit/credit are separate columns
  python main.py import statement.csv --debit-col 3 --credit-col 4

  # Add a manual transaction
  python main.py add -d "Tesco" -a 42.80 -t expense -c Groceries
  python main.py add -d "June salary" -a 3500 -t income --date 2026-06-01

  # Browse transactions
  python main.py list --limit 50 --type expense

  # Financial summary
  python main.py summary

  # AI-powered insights  (set ANTHROPIC_API_KEY first)
  python main.py insights
"""


def build_parser():
    parser = argparse.ArgumentParser(
        prog="finance",
        description="Personal Finance Tracker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=EPILOG,
    )
    sub = parser.add_subparsers(dest="command")

    # import
    p = sub.add_parser("import", help="Import transactions from a CSV bank statement")
    p.add_argument("file", help="Path to the CSV file")
    p.add_argument("--date-col",   type=int, dest="date_col",   default=None, metavar="N",
                   help="Column index for date (0-based; auto-detected if omitted)")
    p.add_argument("--desc-col",   type=int, dest="desc_col",   default=None, metavar="N",
                   help="Column index for description")
    p.add_argument("--amount-col", type=int, dest="amount_col", default=None, metavar="N",
                   help="Column index for a single amount column")
    p.add_argument("--debit-col",  type=int, dest="debit_col",  default=None, metavar="N",
                   help="Column index for debit/withdrawal amounts")
    p.add_argument("--credit-col", type=int, dest="credit_col", default=None, metavar="N",
                   help="Column index for credit/deposit amounts")
    p.add_argument("--skip-rows",  type=int, dest="skip_rows",  default=0,    metavar="N",
                   help="Extra rows to skip before the header row (default: 0)")

    # add
    p = sub.add_parser("add", help="Add a single transaction manually")
    p.add_argument("--description", "-d", required=True, help="Transaction description")
    p.add_argument("--amount",      "-a", type=float, required=True, help="Amount (always positive)")
    p.add_argument("--type",        "-t", choices=["income", "expense", "savings"],
                   default="expense", help="Transaction type (default: expense)")
    p.add_argument("--category",    "-c", default="Uncategorized", help="Category label")
    p.add_argument("--date",              default=None, metavar="YYYY-MM-DD",
                   help="Date (default: today)")

    # list
    p = sub.add_parser("list", help="List recent transactions")
    p.add_argument("--limit", "-n", type=int, default=30, help="Number of rows (default: 30)")
    p.add_argument("--type",        choices=["income", "expense", "savings"], default=None,
                   help="Filter by type")

    # summary
    sub.add_parser("summary", help="Show totals and top expense categories")

    # insights
    sub.add_parser("insights", help="Get AI-powered spending insights (needs ANTHROPIC_API_KEY)")

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    dispatch = {
        "import":   cmd_import,
        "add":      cmd_add,
        "list":     cmd_list,
        "summary":  cmd_summary,
        "insights": cmd_insights,
    }
    dispatch[args.command](args)


if __name__ == "__main__":
    main()
