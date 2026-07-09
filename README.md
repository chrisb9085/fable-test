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
- Explain spending trends
- Recommend budgeting improvements

---

## 🛠️ Tech Stack

| Technology | Purpose |
|------------|---------|
| Python | Core application logic |
| SQLite | Local database |
| SQL | Database queries |
| OpenAI API *(or other LLM)* | AI chatbot & financial insights |

---

## 📁 Project Structure

```text
budget-tracker/
│
├── app.py                 # Main application
├── database.py            # Database connection and queries
├── models.py              # Transaction models
├── chatbot.py             # AI chatbot functionality
├── insights.py            # AI-generated financial insights
├── requirements.txt
├── budget.db              # SQLite database
│
├── assets/
│
├── data/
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

### Run the application

```bash
python app.py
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