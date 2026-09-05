# 💰 Budget Tracker

A lightweight, AI-powered personal finance application built in **Python** with **SQLite**. This project helps users manually track income and expenses while providing intelligent spending insights and an AI assistant capable of answering financial questions and creating transactions through natural language.

Unlike traditional budgeting apps that rely on bank integrations, this application gives users complete control over their financial data through manual entry, making it simple, private, and fully local.

---

## ✨ Features

### 📊 Transaction Management

- Add income and expense transactions
- Edit or delete existing entries
- Organize transactions by:
  - Date
  - Category
  - Description
  - Payment Method
- Search and filter transactions
- View complete transaction history

### 💵 Budget Tracking

- Monitor income vs. expenses
- Track spending by category
- Calculate current balance
- Track total credit card balance separately from cash
- View monthly spending summaries
- Identify highest spending categories
- Review historical spending trends

### 🤖 AI Financial Insights

Receive intelligent analysis based on your spending habits, including:

- Spending trends over time
- Category spending breakdowns
- Overspending alerts
- Personalized budgeting recommendations
- Savings opportunities
- Financial habit observations
- Monthly spending summaries

### 💬 AI Budget Assistant

Use natural language to interact with your finances.

Example prompts:

```text
How much did I spend on groceries this month?

What was my biggest purchase last week?

Create a $42.15 grocery purchase from Walmart using my debit card.

How much have I spent on eating out this year?

Show all Amazon purchases.

Which category do I spend the most money on?

How much did I save compared to last month?

What's my average monthly spending?
```

The AI assistant can:

- Answer questions about your spending
- Search transaction history
- Summarize financial activity
- Create new transactions
- **Import transactions from a spreadsheet** — click 📎 in the AI Assistant
  tab and pick a CSV or Excel file. The assistant reads the columns, figures
  out how they map to date / amount / type / category (even for messy bank
  exports with separate debit/credit columns), and bulk-imports every row.
- Explain spending trends
- Recommend budgeting improvements

---

## 🛠️ Tech Stack

| Technology | Purpose |
|------------|---------|
| Python | Core application logic |
| PySide6 (Qt) | Desktop GUI, charts, and dashboard |
| SQLite | Local database |
| SQL | Database queries |
| Anthropic Claude or OpenAI API | AI chatbot & financial insights (configurable) |

---

## 📁 Project Structure

```text
budget-tracker/
│
├── app.py                     # Application entry point (python app.py)
├── seed_demo_data.py          # Optional: populate the DB with demo data
├── requirements.txt
├── budget.db                  # SQLite database (created on first run)
│
├── settings.json              # User preferences (created on first change)
│
├── src/                       # Source code, organized by component
│   ├── data/                  #   Storage component
│   │   ├── models.py          #     Transaction model and constants
│   │   ├── settings.py        #     User preferences (theme, fonts)
│   │   └── database.py        #     SQLite connection and queries
│   ├── ai/                    #   AI component
│   │   ├── provider.py        #     LLM provider abstraction (Anthropic / OpenAI)
│   │   ├── chatbot.py         #     AI budget assistant (tool calling)
│   │   └── insights.py        #     AI-generated financial insights
│   └── ui/                    #   Desktop UI component (PySide6)
│       ├── theme.py           #     Palettes, typography, and stylesheet
│       ├── widgets.py         #     Shared helpers, stat cards, header bar
│       ├── dialogs.py         #     Add/edit transaction dialog
│       ├── workers.py         #     Background threads for AI calls
│       ├── transactions_tab.py
│       ├── dashboard_tab.py
│       ├── insights_tab.py
│       ├── assistant_tab.py
│       ├── settings_tab.py
│       └── main_window.py
│
├── assets/                    # App icon and other static assets
│
├── data/                      # Sample/importable CSV data
│   ├── sample_transactions.csv    # clean columns matching the schema
│   └── bank_export_sample.csv     # messy export (debit/credit) for AI import
│
├── tests/
│   ├── test_database.py
│   ├── test_importer.py
│   ├── test_settings.py
│   └── test_theme.py          # palette contrast + CVD guarantees
│
└── README.md
```

---

## 🗄️ Database Schema

Each transaction includes:

| Field | Type |
|------|------|
| id | INTEGER |
| date | TEXT |
| category | TEXT |
| description | TEXT |
| payment_method | TEXT |
| amount | REAL |
| transaction_type | TEXT |

Example transaction:

| Date | Category | Description | Payment Method | Amount |
|------|----------|-------------|----------------|--------|
| 2026-07-08 | Groceries | Walmart | Debit Card | -52.31 |

---

## 💳 Credit Card Tracking

Cash and credit are tracked as two separate balances, both shown in the header
bar and on the dashboard:

- **Current Balance** — cash on hand.
- **Credit Balance** — the total currently owed on your credit cards. A
  positive number means money owed.

Two rules drive them:

| Transaction | Current Balance | Credit Balance |
|-------------|-----------------|----------------|
| Expense with the **Credit Card** payment method | unchanged | **increases** (you owe more) |
| Expense in the **Credit Payment** category | **decreases** | **decreases** (you owe less) |
| Any other expense | decreases | unchanged |
| Income | increases | unchanged |

So a $200 Amazon purchase on a credit card leaves your cash untouched and adds
$200 to the credit balance. Later, paying $120 toward the card — logged as an
expense in the **Credit Payment** category — takes $120 out of cash and drops
the credit balance to $80.

### Three ways of counting expenses

Because a card splits *when you spend* from *when the money leaves*, the
dashboard reports spending three ways:

| KPI | Meaning |
|-----|---------|
| **Total Expenses** | Everything spent, however it was funded. |
| **Cash Outflow** | Money that actually left the account: non-card spending plus Credit Payments. |
| **Credit Payments** | The portion of cash outflow that went to paying down a card. |
| **Credit Transactions** | New spending charged to the card — not cash yet. |

Total Expenses = Cash Outflow + Credit Transactions. Those two are disjoint, so
no transaction is ever counted twice. **Net** is income minus cash outflow,
which keeps it reconciled with Current Balance.

Credit Payments is a *component* of Cash Outflow, not an addition to it — it
sits beside it so the pair reads as "of the cash that left, this much went to
the card." It reflects what you actually paid, which is why it's reported
separately: a card payment rarely equals what you charged. Buy $200 in July and
pay $120 in August, and July shows $200 of credit transactions with no cash out,
while August shows $120 of cash out with $80 still owed.

### Charts

The **Income vs. cash flow** bar chart is a cash-flow view: card purchases don't
move the cash-out bars, only Credit Payments do. A third amber series shows new
credit charges per month, so committed spending sits beside the cash picture
without being mixed into it.

The **spending by category** pie still includes card purchases. It answers
"where is my spending concentrated?" — a proportional question where how a
purchase was funded is irrelevant. Each slice is labeled with its category,
amount, and share of the period's spending (`Education  $500.00 (20.4%)`).
Shares are computed against all spending in the period, so the categories
folded into the "Other" slice are counted in the denominator too.

Record card payments with the payment method the money actually came from (for
example Bank Transfer). Logging one against `Credit Card` also works: a
Credit Payment is always treated as settling the card, never as a new charge.

---

## 🎨 Themes & Appearance

The **Settings** tab controls appearance. Changes apply live — no restart — and
are saved to `settings.json` next to the database.

| Theme | Notes |
|-------|-------|
| **Light** | The default. Warm off-white ground. |
| **Dark** | Low-light counterpart with series colors lifted for contrast. |
| **High Contrast** | Pure black on white, 2px borders, saturated series. |
| **Colorblind Safe (Light)** | Blue/orange axis, no red-green opposition. |
| **Colorblind Safe (Dark)** | The same palette on a dark ground. |
| **Colorblind Safe (High Contrast)** | The CVD palette at maximum contrast. |

You can also pick a **font family** and **size** (8–16pt), which scale the whole
interface. "Reset to defaults" restores Light at 10pt.

### Accessibility

Every palette is verified by tests in `tests/test_theme.py`:

- All body and caption text meets **WCAG AA** (4.5:1) against its background;
  money values and accents meet AA for large text (3:1).
- The three colorblind themes are built on a **blue/orange** axis rather than
  red/green, so income and expenses stay distinguishable under deuteranopia,
  protanopia, and tritanopia alike. Those two series are also required to
  differ in *luminance*, so they survive grayscale and monochrome vision.

---

## 🚀 Getting Started

### Clone the repository

```bash
git clone https://github.com/yourusername/budget-tracker.git

cd budget-tracker
```

### Create a virtual environment

**Windows**

```bash
python -m venv venv

venv\Scripts\activate
```

**macOS/Linux**

```bash
python3 -m venv venv

source venv/bin/activate
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Configure the AI (optional)

The app works fully without an API key — AI Insights and the AI Assistant are
simply disabled. To enable them, set one of:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."   # Anthropic Claude
# or
export OPENAI_API_KEY="sk-..."          # OpenAI
```

If both are set, choose with `AI_PROVIDER=anthropic` or `AI_PROVIDER=openai`.
Model overrides: `ANTHROPIC_MODEL` (default `claude-opus-4-8`) and
`OPENAI_MODEL` (default `gpt-4o`).

### Run the application

```bash
python app.py
```

### Optional: load demo data

```bash
python seed_demo_data.py          # generate a few months of random demo data
python seed_demo_data.py --csv    # or import data/sample_transactions.csv
```

### Run the tests

```bash
python -m unittest discover tests
```

---

## 📈 Example Workflow

1. Add income and expenses manually.
2. Categorize each transaction.
3. Track your monthly spending.
4. Review AI-generated financial insights.
5. Ask the AI assistant questions about your finances.
6. Let the chatbot create new transaction entries using natural language.

---

## 🔒 Privacy

Your financial data remains **100% local**. All transactions are stored in a local SQLite database, meaning no bank accounts, online services, or third-party integrations are required.

---

## 🚧 Future Improvements

- Interactive dashboard with charts
- Budget goals and spending limits
- Recurring transactions
- CSV import/export
- Receipt OCR
- Investment tracking
- Savings goal tracking
- Multi-user support
- Bank account integrations
- Mobile application
- Automatic transaction categorization
- Predictive spending forecasts
- Expense reminders
- Subscription detection

---

## 🎯 Project Goals

This project was created to:

- Practice Python application development
- Learn relational database design with SQLite
- Build a full CRUD application
- Explore AI-powered financial assistants
- Integrate LLMs into a real-world software project
- Create a portfolio-ready personal finance application

---

## 📄 License

This project is licensed under the MIT License.

---

## 👨‍💻 Author

**Christopher Belizaire**


Interested in:

- Artificial Intelligence
- Software Engineering
- Data Analytics
- Cybersecurity
- Machine Learning