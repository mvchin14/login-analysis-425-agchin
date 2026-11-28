COURSE = "425"
NETID = "agchin"

# Login Analysis audit bot.
#
# Applies rule-based tests to the login log and employee list, then rewrites
# FACTS.md from scratch with everything it computed. Run from anywhere:
#
#     python bot.py
#
# The bot never modifies the files in data/ or INTERPRETATION.md.
#
# Requires: pandas, matplotlib  (pip install pandas matplotlib)

from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Render charts to files; no display needed.
import matplotlib.pyplot as plt
import pandas as pd

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

TODAY = pd.Timestamp("2022-12-01")  # The case's "today"; every date rule uses this.

REPO_DIR = Path(__file__).resolve().parent
DATA_DIR = REPO_DIR / "data"
LOGIN_FILE = DATA_DIR / "login_log.csv.gz"
EMPLOYEE_FILE = DATA_DIR / "employee_data.csv"
FACTS_FILE = REPO_DIR / "FACTS.md"
CHARTS_DIR = REPO_DIR / "charts"  # Chart images, linked from FACTS.md by relative path.

# Chart styling
BAR_COLOR = "#257de0"
TEXT_COLOR = "#191919"
MUTED_COLOR = "#666666"
GRID_COLOR = "#e5e5e5"

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_data():
    """Read both files and parse their dates.

    Returns (logins, employees) as DataFrames. Columns are kept as given;
    parsed date/time columns are added alongside them.
    """
    logins = pd.read_csv(LOGIN_FILE, dtype=str, keep_default_na=False)
    logins["LogEntry"] = logins["LogEntry"].astype(int)
    logins["Latitude"] = logins["Latitude"].astype(float)
    logins["Longitude"] = logins["Longitude"].astype(float)
    # Log dates are ISO (YYYY-MM-DD) and times are 24-hour HH:MM:SS.
    logins["Timestamp"] = pd.to_datetime(
        logins["Date"] + " " + logins["LoginTime"], format="%Y-%m-%d %H:%M:%S"
    )
    logins["Date"] = pd.to_datetime(logins["Date"], format="%Y-%m-%d")

    employees = pd.read_csv(EMPLOYEE_FILE, dtype=str, keep_default_na=False)
    # Employee dates are M/D/YYYY; blanks become NaT (EndDate blank = still employed).
    for col in ("StartDate", "EndDate"):
        employees[col] = pd.to_datetime(
            employees[col].replace("", None), format="%m/%d/%Y"
        )

    return logins, employees


# ---------------------------------------------------------------------------
# Analyses — each returns a list of Markdown lines for its FACTS.md section
# ---------------------------------------------------------------------------

def part2a_total_login_attempts(logins):
    """Part 2a: total login attempts — every row in the log, nothing filtered out."""
    return [
        "### a. Total login attempts",
        "",
        f"- Total login attempts: {len(logins):,}",
    ]


def part2b_failure_percentage(logins):
    """Part 2b: share of all login attempts that failed, as a percentage (2 dp)."""
    total = len(logins)
    failures = int((logins["LoginSuccess"] == "Failure").sum())
    pct = round(failures / total * 100, 2)
    return [
        "### b. Percentage of all logins that failed",
        "",
        f"- Failed attempts: {failures:,} of {total:,}",
        f"- Failure rate: {pct:.2f}%",
    ]


def part2c_attempts_by_day_of_week(logins):
    """Part 2c: login attempts per weekday (Monday-Sunday), with a bar chart."""
    weekday = logins["Date"].dt.day_name()
    attempts = weekday.value_counts().reindex(WEEKDAYS, fill_value=0)
    dates = (
        logins["Date"].drop_duplicates().dt.day_name()
        .value_counts().reindex(WEEKDAYS, fill_value=0)
    )

    lines = [
        "### c. Total login attempts by day of week",
        "",
        "| Day | Login attempts | Dates in log | Avg per date |",
        "|---|---:|---:|---:|",
    ]
    for day in WEEKDAYS:
        avg = f"{attempts[day] / dates[day]:,.0f}" if dates[day] else "—"
        lines.append(f"| {day} | {attempts[day]:,} | {dates[day]} | {avg} |")
    lines.append(f"| **Total** | **{attempts.sum():,}** | **{dates.sum()}** | |")

    chart = bar_chart(
        labels=WEEKDAYS,
        values=attempts.tolist(),
        title="Login attempts by day of week",
        ylabel="Login attempts",
        filename="part2c_day_of_week.png",
    )
    lines += ["", f"![Login attempts by day of week]({chart})"]
    return lines


def part2d_avg_attempts_per_active_day(logins):
    """Part 2d: average login attempts per user per active day (2 dp).

    Every username in the log counts, including Admin. A user's active days
    are the dates on which they made at least one attempt (success or
    failure); days with no attempts are not counted. Pooled average: total
    attempts / total user-days.
    """
    attempts = len(logins)
    user_days = len(logins[["UserName", "Date"]].drop_duplicates())
    avg = round(attempts / user_days, 2)
    return [
        "### d. Average login attempts per employee per active day",
        "",
        "- Definition: every username in the log, including Admin; an active day is"
        " a date with at least one attempt by that user (days with no attempts are"
        " not counted); pooled average = total attempts / total user-days",
        f"- Attempts: {attempts:,} over {user_days:,} user-days",
        f"- Average: {avg:.2f}",
    ]


def data_checks(logins, employees):
    """Basic facts about the two files and known data-quality issues."""
    outcome = logins["LoginSuccess"].value_counts()
    employee_names = set(employees["UserName"])
    unmatched = logins.loc[~logins["UserName"].isin(employee_names), "UserName"]
    unmatched_counts = unmatched.value_counts()
    blank_start = employees[employees["StartDate"].isna()]
    end_before_start = employees[employees["EndDate"] < employees["StartDate"]]

    lines = [
        "## Data checks",
        "",
        "### Login log",
        "",
        f"- Date range: {logins['Date'].min():%Y-%m-%d} to {logins['Date'].max():%Y-%m-%d}"
        f" ({logins['Date'].nunique()} distinct dates)",
        f"- Successes: {outcome.get('Success', 0):,}",
        f"- Failures: {outcome.get('Failure', 0):,}",
        f"- Distinct usernames: {logins['UserName'].nunique():,}",
        "",
        "### Employee list",
        "",
        f"- Employees: {len(employees):,}",
        f"- Still employed (blank EndDate): {employees['EndDate'].isna().sum():,}",
        f"- Terminated (EndDate set): {employees['EndDate'].notna().sum():,}",
        "",
        "### Cross-file and data-quality checks",
        "",
        f"- Usernames in the log with no employee record: {len(unmatched_counts)}"
        f" ({len(unmatched):,} attempts)",
    ]
    for name, count in unmatched_counts.items():
        lines.append(f"  - {name}: {count:,} attempts")

    lines.append(f"- Employees with a blank StartDate: {len(blank_start)}")
    for name in blank_start["UserName"]:
        lines.append(f"  - {name}")

    lines.append(f"- Employees whose EndDate is before their StartDate: {len(end_before_start)}")
    for _, row in end_before_start.iterrows():
        lines.append(
            f"  - {row['UserName']}: start {row['StartDate']:%Y-%m-%d},"
            f" end {row['EndDate']:%Y-%m-%d}"
        )

    return lines


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def bar_chart(labels, values, title, ylabel, filename):
    """Save a single-series vertical bar chart to charts/ and return its
    path relative to FACTS.md, for use in a Markdown image link."""
    CHARTS_DIR.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    ax.bar(labels, values, color=BAR_COLOR, width=0.7, zorder=2)
    ax.set_title(title, color=TEXT_COLOR, fontsize=13, loc="left", pad=12)
    ax.set_ylabel(ylabel, color=MUTED_COLOR)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(MUTED_COLOR)
    ax.tick_params(colors=MUTED_COLOR, length=0)
    fig.tight_layout()
    path = CHARTS_DIR / filename
    fig.savefig(path)
    plt.close(fig)
    return path.relative_to(REPO_DIR).as_posix()


def write_facts(sections):
    """Rewrite FACTS.md from scratch with every section's lines."""
    header = [
        "# FACTS",
        "",
        "> Generated by `bot.py` — do not edit by hand. Rerun `python bot.py` to regenerate.",
        "",
        f"- Course: {COURSE}",
        f"- NetID: {NETID}",
        f"- Case \"today\": {TODAY:%Y-%m-%d}",
        f"- Generated: {datetime.now():%Y-%m-%d %H:%M:%S}",
        "",
    ]
    body = []
    for section in sections:
        body.extend(section)
        body.append("")
    FACTS_FILE.write_text("\n".join(header + body), encoding="utf-8")


def main():
    logins, employees = load_data()
    sections = [
        ["## Part 2 — Basic questions", ""]
        + part2a_total_login_attempts(logins)
        + [""]
        + part2b_failure_percentage(logins)
        + [""]
        + part2c_attempts_by_day_of_week(logins)
        + [""]
        + part2d_avg_attempts_per_active_day(logins),
        data_checks(logins, employees),
    ]
    write_facts(sections)
    print(f"Wrote {FACTS_FILE.name} ({len(sections)} section(s)).")


if __name__ == "__main__":
    main()
