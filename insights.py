import anthropic
import db


def build_context():
    type_rows, category_rows = db.get_summary()
    monthly_rows = db.get_monthly_summary()
    recent = db.get_transactions(limit=25)

    if not type_rows:
        return None

    parts = ["=== OVERALL TOTALS ==="]
    for r in type_rows:
        parts.append(
            f"  {r['type'].upper()}: {r['count']} transactions, "
            f"total £{r['total']:.2f}, avg £{r['average']:.2f} "
            f"({r['earliest']} → {r['latest']})"
        )

    if category_rows:
        parts.append("\n=== TOP EXPENSE CATEGORIES ===")
        for r in category_rows[:12]:
            parts.append(f"  {r['category']:<28} £{r['total']:>10.2f}  ({r['count']} txns)")

    if monthly_rows:
        parts.append("\n=== MONTHLY BREAKDOWN (most recent first) ===")
        current = None
        for r in monthly_rows[:24]:  # up to 8 months across 3 types
            if r["month"] != current:
                current = r["month"]
                parts.append(f"\n  {r['month']}:")
            parts.append(f"    {r['type']:<10} £{r['total']:.2f}")

    if recent:
        parts.append("\n=== 25 MOST RECENT TRANSACTIONS ===")
        for t in recent:
            parts.append(
                f"  {t['date']}  {t['type']:<8}  £{t['amount']:>8.2f}  {t['description'][:55]}"
            )

    return "\n".join(parts)


def get_insights():
    context = build_context()
    if not context:
        print("No transactions found. Import some data first with:\n  python main.py import <file.csv>")
        return

    client = anthropic.Anthropic()

    print("Analysing your finances with Claude...\n")
    print("=" * 64)

    with client.messages.stream(
        model="claude-opus-4-8",
        max_tokens=2048,
        thinking={"type": "adaptive"},
        system=(
            "You are a concise, practical personal finance advisor. "
            "Analyse the provided transaction data and deliver clear, "
            "actionable insights. Structure your response as:\n"
            "1. Income vs Expense snapshot (2–3 lines)\n"
            "2. Top spending patterns (bullet list)\n"
            "3. Savings opportunities (bullet list)\n"
            "4. One or two specific action items\n"
            "Be direct. Use £ for amounts. No filler phrases."
        ),
        messages=[
            {
                "role": "user",
                "content": (
                    "Here is my financial data. Please analyse spending patterns, "
                    "flag concerns, and give me actionable recommendations.\n\n"
                    + context
                ),
            }
        ],
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)

    print("\n" + "=" * 64)
