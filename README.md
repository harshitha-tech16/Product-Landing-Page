# Savings Goal Tracker (Project #13 - GreenFuture Hack)

A Python CLI application to create, track, analyze, and export personal savings goals with defensive input validation, JSON/CSV persistence, Markdown/audit exports, and Matplotlib visualizations.

## Setup & Run

```bash
python -m venv .venv
# Activate virtual environment:
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

## Features Included
- **Interactive CLI Menu** with fixed-width tables and ASCII progress bars.
- **Defensive Input Validation** (type checks, boundary caps, date validation, anomaly warnings).
- **Local Persistence** (`data/goals.json` and `data/goals.csv`) with automatic corruption recovery and sample seeding.
- **Search & Filter** by keyword, category, or status (`ON TRACK`, `AT RISK`, `OVERDUE`, `COMPLETED`).
- **Executive Summary & Threshold Warnings** for overdue/at-risk goals.
- **Exports & Charts** (`data/summary_report.md`, `data/audit_log.txt`, and `data/savings_progress.png`).
- **Bulk CSV Import** with row-by-row validation error reporting.
