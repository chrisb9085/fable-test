"""AI-generated financial insights.

Aggregates spending statistics from the database into a compact report and
asks the LLM for analysis: trends, overspending alerts, recommendations,
and savings opportunities.
"""

from datetime import date, timedelta

from src.ai.provider import AIProvider
from src.data.database import Database

SYSTEM_PROMPT = """\
You are a personal finance analyst inside a budget tracking app. You are given
a statistical summary of the user's transactions. Produce clear, practical
insights in Markdown with these sections:

## Overview
## Spending Trends
## Category Breakdown
## Alerts
## Recommendations

Ground every statement in the numbers provided — do not invent figures. Flag
categories that grew notably month-over-month, point out savings
opportunities, and keep the tone encouraging and concise. If there is very
little data, say so and suggest what to track.
"""


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _previous_month_range(d: date) -> tuple[date, date]:
    end = _month_start(d) - timedelta(days=1)
    return _month_start(end), end


def build_report(db: Database) -> str:
    """Assemble the raw numbers the model will analyze."""
    today = date.today()
    this_month_start = _month_start(today)
    prev_start, prev_end = _previous_month_range(today)

    overall = db.totals()
    this_month = db.totals(this_month_start.isoformat(), today.isoformat())
    prev_month = db.totals(prev_start.isoformat(), prev_end.isoformat())

    lines = [
        f"Report date: {today.isoformat()}",
        f"Current balance (cash): {db.balance():.2f}",
        f"Credit card balance owed: {db.credit_balance():.2f}",
        "",
        f"All time: income {overall['income']:.2f}, expenses {overall['expenses']:.2f}, net {overall['net']:.2f}",
        f"This month ({this_month_start.strftime('%B %Y')}): income {this_month['income']:.2f}, "
        f"expenses {this_month['expenses']:.2f}, net {this_month['net']:.2f}",
        f"Last month ({prev_start.strftime('%B %Y')}): income {prev_month['income']:.2f}, "
        f"expenses {prev_month['expenses']:.2f}, net {prev_month['net']:.2f}",
        "",
        "Monthly history (last 6 months):",
    ]
    for month, income, expenses in db.monthly_summary(months=6):
        lines.append(f"  {month}: income {income:.2f}, expenses {expenses:.2f}, net {income - expenses:.2f}")

    lines.append("")
    lines.append("Spending by category, this month:")
    for cat, total in db.category_breakdown(this_month_start.isoformat(), today.isoformat()):
        lines.append(f"  {cat}: {total:.2f}")

    lines.append("")
    lines.append("Spending by category, last month:")
    for cat, total in db.category_breakdown(prev_start.isoformat(), prev_end.isoformat()):
        lines.append(f"  {cat}: {total:.2f}")

    lines.append("")
    lines.append("Spending by category, all time:")
    for cat, total in db.category_breakdown():
        lines.append(f"  {cat}: {total:.2f}")

    recent = db.list_transactions(limit=25)
    lines.append("")
    lines.append(f"Most recent transactions ({len(recent)}):")
    for t in recent:
        lines.append(
            f"  {t.date} | {t.category} | {t.description} | {t.payment_method} | {t.amount:.2f} | {t.transaction_type}"
        )

    return "\n".join(lines)


def generate_insights(db: Database, provider: AIProvider) -> str:
    """Return Markdown insights for the user's finances."""
    report = build_report(db)
    return provider.complete(
        SYSTEM_PROMPT,
        "Here is my transaction summary. Please analyze it:\n\n" + report,
    )
