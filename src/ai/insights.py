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


def _period_line(label: str, totals: dict) -> str:
    return (
        f"{label}: income {totals['income']:.2f}, total expenses {totals['expenses']:.2f} "
        f"(cash outflow {totals['cash_outflow']:.2f}, credit charges "
        f"{totals['credit_charges']:.2f}), net {totals['net']:.2f}"
    )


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
        "Expenses are counted three ways: total expenses is everything spent; "
        "cash outflow is the money that actually left the account (non-card "
        "spending plus credit card payments); credit charges is new spending put "
        "on the card, which raises the balance owed instead. Net is income minus "
        "cash outflow.",
        "",
        _period_line("All time", overall),
        _period_line(f"This month ({this_month_start.strftime('%B %Y')})", this_month),
        _period_line(f"Last month ({prev_start.strftime('%B %Y')})", prev_month),
        "",
        "Monthly history (last 6 months):",
    ]
    for month, income, cash_outflow, credit_charges in db.monthly_summary(months=6):
        lines.append(
            f"  {month}: income {income:.2f}, cash outflow {cash_outflow:.2f}, "
            f"credit charges {credit_charges:.2f}, net cash {income - cash_outflow:.2f}"
        )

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
