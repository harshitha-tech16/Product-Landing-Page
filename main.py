from __future__ import annotations

import csv
import json
import math
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

try:
    import matplotlib.pyplot as plt

    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False


DATA_DIR = Path("data")
JSON_FILE = DATA_DIR / "goals.json"
CSV_FILE = DATA_DIR / "goals.csv"
REPORT_MD_FILE = DATA_DIR / "summary_report.md"
AUDIT_LOG_FILE = DATA_DIR / "audit_log.txt"
CHART_FILE = DATA_DIR / "savings_progress.png"
MAX_AMOUNT = 100_000_000.0  # 10 Crore INR sanity cap


@dataclass
class DepositEntry:
    amount: float
    date: str  # YYYY-MM-DD
    note: str = ""


@dataclass
class SavingsGoal:
    goal_id: str
    title: str
    category: str
    target_amount: float
    target_date: str  # YYYY-MM-DD
    created_at: str = field(default_factory=lambda: date.today().isoformat())
    deposits: list[DepositEntry] = field(default_factory=list)

    @property
    def saved_amount(self) -> float:
        return round(sum(d.amount for d in self.deposits), 2)

    @property
    def remaining_amount(self) -> float:
        return round(max(0.0, self.target_amount - self.saved_amount), 2)

    @property
    def progress_pct(self) -> float:
        if self.target_amount <= 0:
            return 0.0
        return round(min(100.0, (self.saved_amount / self.target_amount) * 100), 2)

    @property
    def days_left(self) -> int:
        due = date.fromisoformat(self.target_date)
        return (due - date.today()).days

    @property
    def status(self) -> str:
        if self.saved_amount >= self.target_amount:
            return "COMPLETED"
        if self.days_left < 0:
            return "OVERDUE"
        if self.days_left <= 15 and self.progress_pct < 80.0:
            return "AT RISK"
        return "ON TRACK"

    def to_dict(self) -> dict[str, Any]:
        return {
            "goal_id": self.goal_id,
            "title": self.title,
            "category": self.category,
            "target_amount": self.target_amount,
            "target_date": self.target_date,
            "created_at": self.created_at,
            "deposits": [asdict(d) for d in self.deposits],
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> SavingsGoal:
        deposits_raw = raw.get("deposits", [])
        deposits: list[DepositEntry] = []
        if isinstance(deposits_raw, list):
            for item in deposits_raw:
                if isinstance(item, dict):
                    amt = float(item.get("amount", 0.0))
                    dt_str = str(item.get("date", date.today().isoformat()))
                    date.fromisoformat(dt_str)
                    if math.isfinite(amt) and amt > 0:
                        deposits.append(
                            DepositEntry(
                                amount=round(amt, 2),
                                date=dt_str,
                                note=str(item.get("note", "")).strip(),
                            )
                        )
        target_str = str(raw["target_date"])
        date.fromisoformat(target_str)
        target_amt = float(raw["target_amount"])
        if not math.isfinite(target_amt) or target_amt <= 0:
            raise ValueError("Invalid target amount")

        return cls(
            goal_id=str(raw["goal_id"]),
            title=str(raw["title"]).strip(),
            category=str(raw.get("category", "General")).strip() or "General",
            target_amount=round(target_amt, 2),
            target_date=target_str,
            created_at=str(raw.get("created_at", date.today().isoformat())),
            deposits=deposits,
        )


# ---------------------------------------------------------------------------
# Defensive Input Helpers
# ---------------------------------------------------------------------------

def prompt_non_empty(label: str, max_len: int = 80) -> str:
    while True:
        val = input(f"{label}: ").strip()
        if not val:
            print("  [!] Input cannot be blank. Please try again.")
            continue
        if len(val) > max_len:
            print(f"  [!] Keep it within {max_len} characters.")
            continue
        return val


def prompt_positive_amount(label: str, allow_anomaly_warn: bool = False) -> float:
    while True:
        raw = input(f"{label} (INR): ").replace(",", "").strip()
        try:
            amount = float(raw)
        except ValueError:
            print("  [!] Please enter a valid number (e.g., 5000 or 2500.50).")
            continue

        if not math.isfinite(amount) or amount <= 0:
            print("  [!] Amount must be greater than 0.")
            continue
        if amount > MAX_AMOUNT:
            print(f"  [!] Amount exceeds maximum allowed limit (INR {MAX_AMOUNT:,.2f}).")
            continue
        if allow_anomaly_warn and amount >= 500_000:
            confirm = input(
                f"  [WARNING] INR {amount:,.2f} looks unusually large. Confirm entry? (y/n): "
            ).strip().lower()
            if confirm != "y":
                continue
        return round(amount, 2)


def prompt_date(label: str, must_be_future: bool = False) -> str:
    while True:
        raw = input(f"{label} (YYYY-MM-DD): ").strip()
        try:
            parsed = date.fromisoformat(raw)
        except ValueError:
            print("  [!] Invalid date format. Use YYYY-MM-DD (e.g., 2027-06-30).")
            continue

        if must_be_future and parsed < date.today():
            print("  [!] Target date cannot be in the past.")
            continue
        return parsed.isoformat()


def prompt_choice(label: str, valid_options: set[str]) -> str:
    while True:
        choice = input(f"{label}: ").strip()
        if choice in valid_options:
            return choice
        print(f"  [!] Invalid option. Choose from: {', '.join(sorted(valid_options))}")


# ---------------------------------------------------------------------------
# Persistence & Audit Logging
# ---------------------------------------------------------------------------

def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def log_audit(action: str, detail: str) -> None:
    ensure_data_dir()
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with AUDIT_LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(f"[{ts}] {action}: {detail}\n")


def save_goals(goals: list[SavingsGoal]) -> None:
    ensure_data_dir()
    payload = {
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "goals": [g.to_dict() for g in goals],
    }
    with JSON_FILE.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    fieldnames = [
        "goal_id",
        "title",
        "category",
        "target_amount",
        "saved_amount",
        "remaining_amount",
        "progress_pct",
        "target_date",
        "days_left",
        "status",
        "deposit_count",
    ]
    with CSV_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for g in goals:
            writer.writerow(
                {
                    "goal_id": g.goal_id,
                    "title": g.title,
                    "category": g.category,
                    "target_amount": f"{g.target_amount:.2f}",
                    "saved_amount": f"{g.saved_amount:.2f}",
                    "remaining_amount": f"{g.remaining_amount:.2f}",
                    "progress_pct": f"{g.progress_pct:.2f}",
                    "target_date": g.target_date,
                    "days_left": g.days_left,
                    "status": g.status,
                    "deposit_count": len(g.deposits),
                }
            )


def load_goals() -> list[SavingsGoal]:
    ensure_data_dir()
    if not JSON_FILE.exists():
        goals = seed_sample_goals()
        save_goals(goals)
        log_audit("INIT", "Seeded initial sample savings goals dataset.")
        return goals

    try:
        with JSON_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
        raw_goals = data.get("goals", []) if isinstance(data, dict) else []
        goals: list[SavingsGoal] = []
        for item in raw_goals:
            try:
                goals.append(SavingsGoal.from_dict(item))
            except (KeyError, TypeError, ValueError) as exc:
                print(f"  [!] Skipping malformed goal record: {exc}")
        return goals
    except (json.JSONDecodeError, OSError) as exc:
        print(f"  [!] Corrupted or unreadable storage ({exc}). Resetting clean dataset.")
        goals = seed_sample_goals()
        save_goals(goals)
        log_audit("RECOVERY", f"Recovered from corrupted file: {exc}")
        return goals


def seed_sample_goals() -> list[SavingsGoal]:
    return [
        SavingsGoal(
            goal_id="G-101",
            title="Emergency Fund (6 Months)",
            category="Emergency",
            target_amount=180000.0,
            target_date="2027-08-31",
            deposits=[
                DepositEntry(25000.0, "2026-09-05", "Initial transfer"),
                DepositEntry(20000.0, "2026-10-05", "Monthly SIP"),
                DepositEntry(20000.0, "2026-11-05", "Monthly SIP"),
            ],
        ),
        SavingsGoal(
            goal_id="G-102",
            title="Laptop Upgrade",
            category="Tech",
            target_amount=95000.0,
            target_date="2027-03-15",
            deposits=[
                DepositEntry(15000.0, "2026-09-15", "Freelance payout"),
                DepositEntry(12000.0, "2026-11-01", "Part-time bonus"),
            ],
        ),
        SavingsGoal(
            goal_id="G-103",
            title="Spiti Valley Road Trip",
            category="Travel",
            target_amount=45000.0,
            target_date="2026-10-20",
            deposits=[
                DepositEntry(10000.0, "2026-08-10", "Trip pool"),
                DepositEntry(8000.0, "2026-09-12", "Extra shift"),
            ],
        ),
        SavingsGoal(
            goal_id="G-104",
            title="Certification Exam Fee",
            category="Education",
            target_amount=22000.0,
            target_date="2026-12-20",
            deposits=[
                DepositEntry(11000.0, "2026-10-01", "First half"),
                DepositEntry(11000.0, "2026-11-10", "Final half"),
            ],
        ),
    ]


# ---------------------------------------------------------------------------
# Display Helpers & Core Operations
# ---------------------------------------------------------------------------

def render_progress_bar(pct: float, width: int = 16) -> str:
    filled = int(round((pct / 100.0) * width))
    filled = max(0, min(width, filled))
    return f"[{'#' * filled}{'-' * (width - filled)}] {pct:5.1f}%"


def print_goals_table(goals: list[SavingsGoal]) -> None:
    if not goals:
        print("
  No matching savings goals found.")
        return

    header = (
        f"{'ID':<6} | {'Title':<25} | {'Category':<11} | "
        f"{'Saved / Target (INR)':<25} | {'Progress':<24} | {'Due Date':<10} | {'Status':<9}"
    )
    print("
" + "-" * len(header))
    print(header)
    print("-" * len(header))
    for g in goals:
        amounts = f"{g.saved_amount:,.0f} / {g.target_amount:,.0f}"
        bar = render_progress_bar(g.progress_pct)
        print(
            f"{g.goal_id:<6} | {g.title[:25]:<25} | {g.category[:11]:<11} | "
            f"{amounts:<25} | {bar:<24} | {g.target_date:<10} | {g.status:<9}"
        )
    print("-" * len(header))


def next_goal_id(goals: list[SavingsGoal]) -> str:
    nums = [
        int(g.goal_id[2:])
        for g in goals
        if g.goal_id.startswith("G-") and g.goal_id[2:].isdigit()
    ]
    return f"G-{(max(nums) + 1) if nums else 101}"


def create_goal(goals: list[SavingsGoal]) -> None:
    print("
--- Create New Savings Goal ---")
    title = prompt_non_empty("Goal title", max_len=60)
    category = prompt_non_empty("Category (e.g., Emergency, Travel, Tech, Education)", max_len=30)
    target_amount = prompt_positive_amount("Target amount")
    target_date = prompt_date("Target date", must_be_future=True)

    goal = SavingsGoal(
        goal_id=next_goal_id(goals),
        title=title,
        category=category.title(),
        target_amount=target_amount,
        target_date=target_date,
    )
    goals.append(goal)
    save_goals(goals)
    log_audit("CREATE_GOAL", f"{goal.goal_id} '{goal.title}' target={goal.target_amount:.2f}")
    print(f"
  [OK] Created goal {goal.goal_id}: '{goal.title}' (Target: INR {goal.target_amount:,.2f})")


def add_deposit(goals: list[SavingsGoal]) -> None:
    if not goals:
        print("
  [!] No goals available. Create a goal first.")
        return

    print("
--- Record a Deposit ---")
    print_goals_table(goals)
    goal_id = prompt_non_empty("Enter Goal ID (e.g., G-101)").upper()
    goal = next((g for g in goals if g.goal_id.upper() == goal_id), None)
    if not goal:
        print(f"  [!] Goal '{goal_id}' not found.")
        return

    amount = prompt_positive_amount("Deposit amount", allow_anomaly_warn=True)
    dep_date = prompt_date("Deposit date", must_be_future=False)
    note = input("Note (optional): ").strip()[:100]

    goal.deposits.append(DepositEntry(amount=amount, date=dep_date, note=note))
    save_goals(goals)
    log_audit("ADD_DEPOSIT", f"{goal.goal_id} +{amount:.2f} on {dep_date}")
    print(
        f"
  [OK] Added INR {amount:,.2f} to '{goal.title}'. "
        f"Progress: {goal.progress_pct:.1f}% ({goal.status})"
    )


def search_goals(goals: list[SavingsGoal]) -> None:
    print("
--- Search & Filter Goals ---")
    print("  1. Search by keyword (title/ID)")
    print("  2. Filter by category")
    print("  3. Filter by status (ON TRACK / AT RISK / OVERDUE / COMPLETED)")
    mode = prompt_choice("Select filter option", {"1", "2", "3"})

    if mode == "1":
        kw = prompt_non_empty("Enter keyword").lower()
        results = [
            g for g in goals
            if kw in g.title.lower() or kw in g.goal_id.lower()
        ]
    elif mode == "2":
        cat = prompt_non_empty("Enter category").lower()
        results = [g for g in goals if cat in g.category.lower()]
    else:
        st = prompt_non_empty("Enter status").upper()
        results = [g for g in goals if st == g.status]

    print_goals_table(results)


def view_goal_history(goals: list[SavingsGoal]) -> None:
    if not goals:
        print("
  [!] No goals available.")
        return
    print_goals_table(goals)
    goal_id = prompt_non_empty("Enter Goal ID to inspect deposits").upper()
    goal = next((g for g in goals if g.goal_id.upper() == goal_id), None)
    if not goal:
        print(f"  [!] Goal '{goal_id}' not found.")
        return

    print(f"
=== {goal.goal_id}: {goal.title} ({goal.category}) ===")
    print(
        f"Target: INR {goal.target_amount:,.2f} | Saved: INR {goal.saved_amount:,.2f} | "
        f"Remaining: INR {goal.remaining_amount:,.2f} | Status: {goal.status}"
    )
    if not goal.deposits:
        print("  No deposits recorded yet.")
        return

    for idx, dep in enumerate(goal.deposits, start=1):
        note_str = f" - {dep.note}" if dep.note else ""
        print(f"  {idx:>2}. {dep.date} | INR {dep.amount:>10,.2f}{note_str}")


def bulk_import_csv(goals: list[SavingsGoal]) -> None:
    print("
--- Bulk Import Goals from CSV ---")
    print("Expected columns: title,category,target_amount,target_date[,initial_deposit]")
    path_str = prompt_non_empty("Enter path to CSV file")
    csv_path = Path(path_str)
    if not csv_path.exists() or not csv_path.is_file():
        print("  [!] File not found.")
        return

    imported = 0
    errors: list[str] = []
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row_num, row in enumerate(reader, start=2):
            try:
                title = (row.get("title") or "").strip()
                category = (row.get("category") or "General").strip() or "General"
                target_amt = float((row.get("target_amount") or "").replace(",", "").strip())
                target_dt = (row.get("target_date") or "").strip()
                date.fromisoformat(target_dt)
                if not title or not math.isfinite(target_amt) or target_amt <= 0 or target_amt > MAX_AMOUNT:
                    raise ValueError("Invalid title or target_amount")

                deposits: list[DepositEntry] = []
                init_raw = (row.get("initial_deposit") or "").replace(",", "").strip()
                if init_raw:
                    init_amt = float(init_raw)
                    if init_amt > 0:
                        deposits.append(DepositEntry(round(init_amt, 2), date.today().isoformat(), "Bulk import"))

                goal = SavingsGoal(
                    goal_id=next_goal_id(goals),
                    title=title[:60],
                    category=category.title()[:30],
                    target_amount=round(target_amt, 2),
                    target_date=target_dt,
                    deposits=deposits,
                )
                goals.append(goal)
                imported += 1
            except Exception as exc:
                errors.append(f"Row {row_num}: {exc}")

    if imported:
        save_goals(goals)
        log_audit("BULK_IMPORT", f"Imported {imported} goals from {csv_path}")
    print(f"
  [OK] Imported {imported} goal(s). Errors: {len(errors)}")
    for err in errors[:10]:
        print(f"    - {err}")


def show_executive_summary(goals: list[SavingsGoal]) -> dict[str, Any]:
    total_target = round(sum(g.target_amount for g in goals), 2)
    total_saved = round(sum(g.saved_amount for g in goals), 2)
    total_remaining = round(sum(g.remaining_amount for g in goals), 2)
    overall_pct = round((total_saved / total_target * 100), 2) if total_target > 0 else 0.0
    avg_progress = round(sum(g.progress_pct for g in goals) / len(goals), 2) if goals else 0.0

    status_counts: dict[str, int] = {"COMPLETED": 0, "ON TRACK": 0, "AT RISK": 0, "OVERDUE": 0}
    category_totals: dict[str, float] = {}
    for g in goals:
        status_counts[g.status] = status_counts.get(g.status, 0) + 1
        category_totals[g.category] = round(category_totals.get(g.category, 0.0) + g.saved_amount, 2)

    print("
================ EXECUTIVE SUMMARY ================")
    print(f"Total Goals Tracked   : {len(goals)}")
    print(f"Total Target Amount   : INR {total_target:,.2f}")
    print(f"Total Saved Amount    : INR {total_saved:,.2f} ({overall_pct:.1f}%)")
    print(f"Total Remaining       : INR {total_remaining:,.2f}")
    print(f"Average Goal Progress : {avg_progress:.1f}%")
    print(
        "Status Breakdown      : "
        + ", ".join(f"{k}: {v}" for k, v in status_counts.items())
    )

    warnings = [g for g in goals if g.status in {"OVERDUE", "AT RISK"}]
    if warnings:
        print("
[!] Threshold Warnings:")
        for w in warnings:
            print(
                f"  - {w.goal_id} '{w.title}' is {w.status} "
                f"(Due: {w.target_date}, Days left: {w.days_left}, Progress: {w.progress_pct:.1f}%)"
            )
    print("===================================================")

    return {
        "total_goals": len(goals),
        "total_target": total_target,
        "total_saved": total_saved,
        "total_remaining": total_remaining,
        "overall_pct": overall_pct,
        "avg_progress": avg_progress,
        "status_counts": status_counts,
        "category_totals": category_totals,
    }


def export_reports_and_charts(goals: list[SavingsGoal]) -> None:
    if not goals:
        print("
  [!] No goals available to export.")
        return

    metrics = show_executive_summary(goals)
    ensure_data_dir()

    # 1. Markdown Executive Report
    lines = [
        "# Savings Goal Tracker - Executive Report",
        f"_Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}_",
        "",
        "## Portfolio Metrics",
        f"- **Total Goals:** {metrics['total_goals']}",
        f"- **Total Target:** INR {metrics['total_target']:,.2f}",
        f"- **Total Saved:** INR {metrics['total_saved']:,.2f} ({metrics['overall_pct']:.1f}%)",
        f"- **Total Remaining:** INR {metrics['total_remaining']:,.2f}",
        f"- **Average Goal Progress:** {metrics['avg_progress']:.1f}%",
        "",
        "## Goal Breakdown",
        "| ID | Title | Category | Saved (INR) | Target (INR) | Progress | Due Date | Status |",
        "|---|---|---|---:|---:|---:|---|---|",
    ]
    for g in goals:
        lines.append(
            f"| {g.goal_id} | {g.title} | {g.category} | "
            f"{g.saved_amount:,.2f} | {g.target_amount:,.2f} | "
            f"{g.progress_pct:.1f}% | {g.target_date} | {g.status} |"
        )

    REPORT_MD_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    save_goals(goals)
    log_audit("EXPORT_REPORT", f"Exported Markdown report to {REPORT_MD_FILE}")
    print(f"
  [OK] Markdown report saved to: {REPORT_MD_FILE}")
    print(f"  [OK] CSV & JSON synced to: {CSV_FILE} and {JSON_FILE}")

    # 2. Matplotlib Charts
    if not MATPLOTLIB_AVAILABLE:
        print("  [!] Matplotlib not installed. Skipping chart generation (pip install matplotlib).")
        return

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    titles = [g.title[:18] for g in goals]
    saved_vals = [g.saved_amount for g in goals]
    rem_vals = [g.remaining_amount for g in goals]

    ax1.barh(titles, saved_vals, label="Saved (INR)", color="#2e7d32")
    ax1.barh(titles, rem_vals, left=saved_vals, label="Remaining (INR)", color="#cfd8dc")
    ax1.set_title("Savings Progress by Goal")
    ax1.set_xlabel("Amount (INR)")
    ax1.legend()
    ax1.invert_yaxis()

    cat_totals = metrics["category_totals"]
    if sum(cat_totals.values()) > 0:
        ax2.pie(
            list(cat_totals.values()),
            labels=list(cat_totals.keys()),
            autopct="%1.1f%%",
            startangle=140,
        )
        ax2.set_title("Saved Funds Distribution by Category")
    else:
        ax2.text(0.5, 0.5, "No deposits recorded yet", ha="center", va="center")
        ax2.set_title("Saved Funds Distribution by Category")

    plt.tight_layout()
    plt.savefig(CHART_FILE, dpi=150)
    plt.close(fig)
    log_audit("EXPORT_CHART", f"Exported Matplotlib chart to {CHART_FILE}")
    print(f"  [OK] Visual chart saved to: {CHART_FILE}")


# ---------------------------------------------------------------------------
# Main Menu Loop
# ---------------------------------------------------------------------------

def main() -> None:
    goals = load_goals()
    print("====================================================")
    print("       GREENFUTURE HACK | SAVINGS GOAL TRACKER      ")
    print("====================================================")

    while True:
        print("
Main Menu:")
        print("  1. View All Savings Goals")
        print("  2. Create a New Savings Goal")
        print("  3. Record a Deposit")
        print("  4. Search & Filter Goals")
        print("  5. Inspect Goal Deposit History")
        print("  6. View Executive Summary & Warnings")
        print("  7. Export Reports (Markdown/CSV) & Matplotlib Charts")
        print("  8. Bulk Import Goals from CSV")
        print("  9. Exit")

        choice = prompt_choice("Choose an option (1-9)", {str(i) for i in range(1, 10)})

        if choice == "1":
            print_goals_table(goals)
        elif choice == "2":
            create_goal(goals)
        elif choice == "3":
            add_deposit(goals)
        elif choice == "4":
            search_goals(goals)
        elif choice == "5":
            view_goal_history(goals)
        elif choice == "6":
            show_executive_summary(goals)
        elif choice == "7":
            export_reports_and_charts(goals)
        elif choice == "8":
            bulk_import_csv(goals)
        elif choice == "9":
            save_goals(goals)
            print("
Data saved. Goodbye!")
            break


if __name__ == "__main__":
    main()
