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
# Requires: pandas, matplotlib  (pip install -r requirements.txt)

from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Render charts to files; no display needed.
import matplotlib.dates
import matplotlib.patches
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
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
EMPLOYEE_LOGINS_FILE = REPO_DIR / "employee_logins.csv"  # Part 3a full list.
POST_TERMINATION_FILE = REPO_DIR / "post_termination_logins.csv"  # Part 3c full list.
MISSING_ENTRIES_FILE = REPO_DIR / "missing_log_entries.csv"  # Part 4a full list.
HOLIDAY_FILE = REPO_DIR / "holiday_summary.csv"  # Part 5 results.

# Days the company is closed (Part 5).
HOLIDAYS = {
    "Memorial Day": "2022-05-30",
    "Independence Day": "2022-07-04",
    "Labor Day": "2022-09-05",
    "Thanksgiving": "2022-11-24",
}
BURST_THRESHOLD = 1000  # One user with more attempts than this on one day = a burst.

DISTANCE_FLAGS_FILE = REPO_DIR / "distance_flags.csv"  # Part 6 flagged pairs.
# Part 6 travel assumptions (all times treated as one company clock).
EARTH_RADIUS_MILES = 3958.8
MIN_DISTANCE_MILES = 100   # Ignore smaller moves: IP-based locations are approximate.
ROAD_FACTOR = 1.2          # Roads are ~20% longer than a straight line.
DRIVE_MPH = 60
AIRPORT_OVERHEAD_HOURS = 4  # Office -> airport, security, boarding, taxi, deplane, airport -> destination.
FLIGHT_MPH = 500
LONG_DISTANCE_MILES = 1000  # Pattern rule: a "long-distance switch".
PATTERN_MIN_SWITCHES = 5    # Pattern rule: this many long-distance switches flags the user.

# Part 7: fixed-time ("shift-change") logins.
SHIFT_TIMES = ["06:00", "14:00", "22:00"]  # Changeovers of a three-shift, 8-hour schedule.
SHIFT_WINDOW_MINUTES = 30   # A login this close to a shift time counts as "at" it.
SHIFT_NEAR_MINUTES = 10     # Tighter measure reported alongside.
FIXED_TIME_SHARE = 0.5      # Users with at least this share of logins at shift times are highlighted.
WINDOW_USE_SHARE = 0.15     # A shift time "belongs" to a user if this share of their logins fall in its window.
SECOND_COLOR = "#00b894"    # Third series color.
NOT_IN_EMPLOYEE_FILE = "(not in employee file)"  # EmployeeName for usernames like Admin.

# Chart styling
BAR_COLOR = "#257de0"
HIGHLIGHT_COLOR = "#f47230"  # Second series color, e.g. usernames not in the employee file.
TEXT_COLOR = "#191919"
MUTED_COLOR = "#666666"
GRID_COLOR = "#e5e5e5"
BASELINE_COLOR = "#a3a3a3"  # Comparison / expected values.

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


def part2d_avg_attempts_per_active_day(logins, employees):
    """Part 2d: average login attempts per user per active day (2 dp).

    Main answer: every username in the log counts, including Admin. A user's
    active days are the dates on which they made at least one attempt
    (success or failure); days with no attempts are not counted. Pooled
    average = total attempts / total user-days.

    Alternative: per employed day. See the FACTS.md text below for the
    exact definition.
    """
    # --- Main answer: per active day (days with at least one attempt) ---
    attempts = len(logins)
    user_days = len(logins[["UserName", "Date"]].drop_duplicates())
    avg = round(attempts / user_days, 2)

    # --- Alternative: per employed day ---
    window_start, window_end = logins["Date"].min(), logins["Date"].max()
    window_days = (window_end - window_start).days + 1

    known_start = employees[employees["StartDate"].notna()].copy()
    blank_start = employees[employees["StartDate"].isna()]
    # Employment clipped to the log window; blank EndDate = employed through the window's end.
    emp_from = known_start["StartDate"].clip(lower=window_start)
    emp_to = known_start["EndDate"].fillna(window_end).clip(upper=window_end)
    known_start["EmployedDays"] = ((emp_to - emp_from).dt.days + 1).clip(lower=0)
    in_window = known_start[known_start["EmployedDays"] > 0]
    employed_days = int(in_window["EmployedDays"].sum())

    joined = logins.merge(
        in_window[["UserName", "StartDate", "EndDate"]], on="UserName", how="inner"
    )
    on_employed_day = (joined["Date"] >= joined["StartDate"]) & (
        joined["EndDate"].isna() | (joined["Date"] <= joined["EndDate"])
    )
    emp_attempts = int(on_employed_day.sum())

    employee_names = set(employees["UserName"])
    employee_logins = logins[logins["UserName"].isin(employee_names)]
    excluded_attempts = len(employee_logins) - emp_attempts
    admin_attempts = int((logins["UserName"] == "Admin").sum())

    emp_avg = round(emp_attempts / employed_days, 2)
    admin_avg = round(admin_attempts / window_days, 2)
    combined_avg = round(
        (emp_attempts + admin_attempts) / (employed_days + window_days), 2
    )

    return [
        "### d. Average login attempts per employee per active day",
        "",
        "**Main answer — per active day**",
        "",
        "- Who: every username in the log, including Admin.",
        "- Active day: a date on which that user made at least one login attempt"
        " (success or failure). Days with no attempts are not counted.",
        "- Calculation: pooled average = total attempts / total user-days"
        " (one user-day = one user on one active date).",
        f"- Attempts: {attempts:,} over {user_days:,} user-days",
        f"- **Average: {avg:.2f}**",
        "",
        "**Alternative — per employed day** (for comparison; not the main answer)",
        "",
        f"- Period: the log's date range, {window_start:%Y-%m-%d} to {window_end:%Y-%m-%d}"
        f" ({window_days} days).",
        f"- Employees: everyone in employee_data.csv whose employment overlaps that"
        f" period ({len(in_window):,} employees). Employees with a blank StartDate"
        f" ({len(blank_start)}) are left out because their employed days can't be measured.",
        "- Employed day: every day from StartDate through EndDate, both included,"
        " limited to the period above. A blank EndDate means employed through the"
        " end of the period. Days with no login attempts are counted.",
        "- Attempts counted: only attempts an employee made on one of their own"
        f" employed days. {excluded_attempts:,} employee attempts made on days outside"
        " employment (before StartDate or after EndDate) are left out.",
        "- Admin: not an employee, so it is reported separately, with every day in"
        f" the period as its denominator ({window_days} days).",
        "- Calculation: pooled average = attempts / days.",
        "",
        "| Group | Attempts | Days | Average |",
        "|---|---:|---:|---:|",
        f"| Employees (per employed day) | {emp_attempts:,} | {employed_days:,} | {emp_avg:.2f} |",
        f"| Admin (per day in period) | {admin_attempts:,} | {window_days:,} | {admin_avg:.2f} |",
        f"| Employees + Admin combined | {emp_attempts + admin_attempts:,}"
        f" | {employed_days + window_days:,} | {combined_avg:.2f} |",
    ]


def login_counts_by_user(logins):
    """Successful, failed and total attempts for every username in the log."""
    counts = (
        logins.groupby(["UserName", "LoginSuccess"]).size()
        .unstack(fill_value=0)
        .reindex(columns=["Success", "Failure"], fill_value=0)
        .rename(columns={"Success": "SuccessfulLogins", "Failure": "FailedLogins"})
    )
    counts["TotalAttempts"] = counts["SuccessfulLogins"] + counts["FailedLogins"]
    return counts


def employee_names(employees):
    """UserName -> "FirstName LastName" from the employee file."""
    return (employees["FirstName"] + " " + employees["LastName"]).set_axis(
        employees["UserName"]
    )


def part3a_employee_login_counts(logins, employees):
    """Part 3a: successful and failed logins for every employee, plus any
    username in the log that isn't in the employee file (Admin). Saves the
    full list to employee_logins.csv."""
    counts = login_counts_by_user(logins)
    names = employee_names(employees)

    # Every employee (0 if no attempts), then log usernames with no employee record.
    usernames = list(employees["UserName"]) + [
        u for u in counts.index if u not in set(names.index)
    ]
    table = pd.DataFrame({"UserName": usernames})
    table["EmployeeName"] = table["UserName"].map(names).fillna(NOT_IN_EMPLOYEE_FILE)
    for col in ("SuccessfulLogins", "FailedLogins"):
        table[col] = table["UserName"].map(counts[col]).fillna(0).astype(int)
    table = table.sort_values(
        ["SuccessfulLogins", "FailedLogins", "UserName"],
        ascending=[False, False, True],
    ).reset_index(drop=True)
    table.to_csv(EMPLOYEE_LOGINS_FILE, index=False)

    is_employee = table["EmployeeName"] != NOT_IN_EMPLOYEE_FILE
    emp = table[is_employee]
    active = emp[(emp["SuccessfulLogins"] + emp["FailedLogins"]) > 0]
    others = table[~is_employee]
    total_success = int(table["SuccessfulLogins"].sum())
    total_failed = int(table["FailedLogins"].sum())

    lines = [
        "### a. Successful and failed logins per employee",
        "",
        "- Join: every employee in employee_data.csv, matched to the log on UserName"
        " (0 if no attempts), plus every username in the log that has no employee"
        f" record, shown with EmployeeName \"{NOT_IN_EMPLOYEE_FILE}\".",
        "- Counts include all of a user's attempts in the log, including any made"
        " outside their employment dates.",
        "- Sorted by SuccessfulLogins (highest first); ties by FailedLogins (highest"
        " first), then UserName (A-Z).",
        f"- Full list ({len(table):,} rows):"
        f" [{EMPLOYEE_LOGINS_FILE.name}]({EMPLOYEE_LOGINS_FILE.name})",
        f"- Employees: {len(emp):,} ({len(active):,} with at least one attempt,"
        f" {len(emp) - len(active):,} with none)",
        f"- Usernames not in the employee file: {len(others)}"
        + "".join(
            f"\n  - {r.UserName}: {r.SuccessfulLogins:,} successful,"
            f" {r.FailedLogins:,} failed"
            for r in others.itertuples()
        ),
        f"- Totals: {total_success:,} successful + {total_failed:,} failed ="
        f" {total_success + total_failed:,} (matches Part 2a: {len(logins):,})",
        "",
        "Top 10 by successful logins:",
        "",
    ]
    lines += markdown_table(table.head(10))
    return lines


def part3b_failure_rate_ranking(logins, employees, top_n=15):
    """Part 3b: failure rate (failed / total attempts) for every username that
    appears in the log, employee or not. Shows the top 15."""
    counts = login_counts_by_user(logins)
    names = employee_names(employees)
    ranking = counts.reset_index()
    ranking["EmployeeName"] = ranking["UserName"].map(names).fillna(NOT_IN_EMPLOYEE_FILE)
    ranking["FailureRate"] = ranking["FailedLogins"] / ranking["TotalAttempts"]
    ranking = ranking.sort_values(
        ["FailureRate", "TotalAttempts", "UserName"], ascending=[False, False, True]
    ).reset_index(drop=True)
    ranking.insert(0, "Rank", ranking.index + 1)

    overall_rate = (logins["LoginSuccess"] == "Failure").mean()
    top_rows = ranking.head(top_n)
    chart = horizontal_bar_chart(
        labels=top_rows["UserName"].tolist(),
        values=(top_rows["FailureRate"] * 100).tolist(),
        highlight=(top_rows["EmployeeName"] == NOT_IN_EMPLOYEE_FILE).tolist(),
        base_label="Employee",
        highlight_label="Not in employee file",
        reference=overall_rate * 100,
        reference_label=f"All attempts: {overall_rate * 100:.2f}%",
        title=f"Top {top_n} usernames by failure rate",
        xlabel="Failure rate (failed ÷ total attempts)",
        filename="part3b_failure_rate_top15.png",
    )

    top = ranking.head(top_n)[
        ["Rank", "UserName", "EmployeeName", "FailedLogins", "TotalAttempts", "FailureRate"]
    ].copy()
    top["FailureRate"] = (top["FailureRate"] * 100).map(lambda v: f"{v:.2f}%")

    lines = [
        "### b. Failure rate by username",
        "",
        "- Who: every username that appears at least once in the log, whether or not"
        f" it matches an employee ({len(ranking):,} usernames).",
        "- Failure rate = failed attempts / total attempts for that username.",
        "- Sorted by failure rate (highest first); ties by total attempts (highest"
        " first), then UserName (A-Z).",
        "",
        f"Top {top_n}:",
        "",
    ]
    lines += markdown_table(top)
    lines += ["", f"![Top {top_n} usernames by failure rate]({chart})"]
    return lines


def part3c_post_termination_logins(logins, employees):
    """Part 3c: every login dated one day or more after the employee's EndDate.
    Saves the full list to post_termination_logins.csv."""
    names = employee_names(employees)
    terminated = employees[employees["EndDate"].notna()][["UserName", "EndDate"]]
    joined = logins.merge(terminated, on="UserName", how="inner")
    after = joined[(joined["Date"] - joined["EndDate"]).dt.days >= 1].copy()
    after["EmployeeName"] = after["UserName"].map(names)
    after = after.sort_values("LogEntry")

    out = pd.DataFrame({
        "LogEntry": after["LogEntry"],
        "EmployeeName": after["EmployeeName"],
        "EndDate": after["EndDate"].dt.strftime("%Y-%m-%d"),
        "LoginDate": after["Date"].dt.strftime("%Y-%m-%d"),
        "LoginSuccess": after["LoginSuccess"],
    })
    out.to_csv(POST_TERMINATION_FILE, index=False)

    summary = (
        after.groupby(["UserName", "EmployeeName", "EndDate"])
        .agg(
            Logins=("LogEntry", "size"),
            Successful=("LoginSuccess", lambda s: int((s == "Success").sum())),
            First=("Date", "min"),
            Last=("Date", "max"),
        )
        .reset_index()
        .sort_values(["Logins", "UserName"], ascending=[False, True])
    )
    summary_table = pd.DataFrame({
        "EmployeeName": summary["EmployeeName"],
        "UserName": summary["UserName"],
        "EndDate": summary["EndDate"].dt.strftime("%Y-%m-%d"),
        "Logins after EndDate": summary["Logins"].astype(int),
        "Successful": summary["Successful"].astype(int),
        "First login after EndDate": summary["First"].dt.strftime("%Y-%m-%d"),
        "Last login after EndDate": summary["Last"].dt.strftime("%Y-%m-%d"),
    })

    successes = int((out["LoginSuccess"] == "Success").sum())
    lines = [
        "### c. Logins after termination",
        "",
        "- Rule: logins by an employee whose EndDate is set and is one day or more"
        " before the login's Date. A login on the termination day itself is not"
        " included. Successful and failed attempts are both included.",
        "- Join: login log to employee_data.csv on UserName (employees with a blank"
        " EndDate can't qualify).",
        f"- Logins found: {len(out):,} ({successes:,} successful,"
        f" {len(out) - successes:,} failed) from {len(summary)} employee(s)",
        f"- Full list, sorted by LogEntry:"
        f" [{POST_TERMINATION_FILE.name}]({POST_TERMINATION_FILE.name})"
        " (columns: LogEntry, EmployeeName, EndDate, LoginDate, LoginSuccess)",
        "",
        "Per-employee summary (most logins first):",
        "",
    ]
    lines += markdown_table(summary_table)
    return lines


def part3d_inactive_employees(logins, employees, min_days=30):
    """Part 3d: non-terminated employees with at least one login whose last
    successful login was 30 or more days before TODAY."""
    active_names = set(employees.loc[employees["EndDate"].isna(), "UserName"])
    active_logins = logins[logins["UserName"].isin(active_names)]
    in_scope = active_logins["UserName"].nunique()

    def last_login_gaps(rows):
        last = rows.groupby("UserName")["Date"].max()
        return last, (TODAY - last).dt.days

    last_success, days = last_login_gaps(
        active_logins[active_logins["LoginSuccess"] == "Success"]
    )
    flagged = pd.DataFrame({
        "UserName": last_success.index,
        "LastLoginDate": last_success.dt.strftime("%Y-%m-%d").values,
        "TimeToLogin": days.values.astype(int),
    })
    flagged = flagged[flagged["TimeToLogin"] >= min_days].sort_values(
        ["TimeToLogin", "UserName"], ascending=[False, True]
    )
    # Employees in scope with attempts but no successful login at all.
    never_succeeded = sorted(set(active_logins["UserName"]) - set(last_success.index))

    # Cross-check: same rule using the last attempt of any kind.
    _, any_days = last_login_gaps(active_logins)
    any_flagged = set(any_days[any_days >= min_days].index)
    same = any_flagged == set(flagged["UserName"])

    lines = [
        "### d. Inactive accounts (not terminated, no login for 30+ days)",
        "",
        "- Who: employees with a blank EndDate (not terminated) who have at least one"
        f" login attempt in the log ({in_scope:,} employees). Admin is not an employee"
        " and is not included.",
        "- LastLoginDate: the date of the employee's last **successful** login.",
        f"- TimeToLogin: days from LastLoginDate to {TODAY:%Y-%m-%d} (always positive).",
        f"- Flagged if TimeToLogin is {min_days} days or more. Sorted by TimeToLogin"
        " (highest first); ties by UserName (A-Z).",
        "- Cross-check: using the last attempt of any kind (success or failure)"
        + (" flags the same employees." if same else
           f" flags a different set: {', '.join(sorted(any_flagged)) or 'none'}."),
    ]
    if never_succeeded:
        lines.append(
            "- In scope but with no successful login at all (not in the table):"
            f" {', '.join(never_succeeded)}"
        )
    lines += ["", f"Employees flagged: {len(flagged)}", ""]
    lines += markdown_table(flagged)
    return lines


def part3e_non_employee_attempts(logins, employees):
    """Part 3e: login attempts whose username isn't in the employee file —
    totals, successes vs. failures, and failures by country."""
    employee_set = set(employees["UserName"])
    unmatched = logins[~logins["UserName"].isin(employee_set)]
    successes = int((unmatched["LoginSuccess"] == "Success").sum())
    failures = unmatched[unmatched["LoginSuccess"] == "Failure"]
    per_user = unmatched["UserName"].value_counts()

    by_country = (
        failures["Country"].value_counts().rename_axis("Country")
        .reset_index(name="FailedAttempts")
        .sort_values(["FailedAttempts", "Country"], ascending=[False, True])
    )
    by_country["FailedAttempts"] = by_country["FailedAttempts"].astype(int)
    by_country["Share of failures"] = (
        by_country["FailedAttempts"] / max(len(failures), 1) * 100
    ).map(lambda v: f"{v:.2f}%")

    lines = [
        "### e. Login attempts from usernames not in the employee file",
        "",
        "- Rule: attempts whose UserName does not match any UserName in"
        " employee_data.csv (exact match).",
        f"- Attempts: {len(unmatched):,}",
        f"- Succeeded: {successes:,}",
        f"- Failed: {len(failures):,}",
        f"- Usernames involved: {len(per_user)}"
        + "".join(f"\n  - {u}: {n:,} attempts" for u, n in per_user.items()),
        f"- Countries the failures came from: {len(by_country)}",
        "",
        "Failed attempts by country (most first; ties A-Z):",
        "",
    ]
    lines += markdown_table(by_country)
    lines.append(f"| **Total** | **{len(failures):,}** | **100.00%** |")
    return lines


def log_entry_gaps(logins):
    """One row per gap in LogEntry: the records on either side and how many
    numbers are missing. A gap's date is the Date of the record just before it."""
    ordered = logins.sort_values("LogEntry").reset_index(drop=True)
    step = ordered["LogEntry"].diff()
    after = step[step > 1].index
    return pd.DataFrame({
        "BeforeEntry": ordered.loc[after - 1, "LogEntry"].values,
        "AfterEntry": ordered.loc[after, "LogEntry"].values,
        "Missing": (step[after] - 1).astype(int).values,
        "GapDate": ordered.loc[after - 1, "Date"].values,
        "BeforeTime": ordered.loc[after - 1, "Timestamp"].values,
        "AfterTime": ordered.loc[after, "Timestamp"].values,
    })


def part4a_missing_log_entries(logins):
    """Part 4a: every LogEntry number missing between the lowest and highest
    LogEntry. Saves the full list to missing_log_entries.csv."""
    lo, hi = int(logins["LogEntry"].min()), int(logins["LogEntry"].max())
    present = set(logins["LogEntry"])
    missing = [n for n in range(lo, hi + 1) if n not in present]
    pd.DataFrame({"MissingLogEntry": missing}).to_csv(MISSING_ENTRIES_FILE, index=False)

    gaps = log_entry_gaps(logins)
    run_sizes = gaps["Missing"].value_counts().sort_index()
    duplicates = int(logins["LogEntry"].duplicated().sum())
    lines = [
        "## Part 4 — Missing login records",
        "",
        "### a. Missing LogEntry numbers",
        "",
        "- Rule: LogEntry should increase by exactly 1 for every attempt, with no gaps."
        f" Every whole number from the lowest ({lo:,}) to the highest ({hi:,})"
        " LogEntry that does not appear in the log is counted as missing.",
        f"- Expected entries in that range: {hi - lo + 1:,}; present: {len(present):,};"
        f" duplicate LogEntry values: {duplicates}",
        f"- **Missing LogEntry numbers: {len(missing):,}**",
        f"- Gaps (places where the sequence skips): {len(gaps):,}",
    ]
    for size, count in run_sizes.items():
        lines.append(f"  - {count:,} gap(s) of {size} missing number(s)")
    lines.append(
        f"- Full list, sorted ascending: [{MISSING_ENTRIES_FILE.name}]"
        f"({MISSING_ENTRIES_FILE.name}) (column: MissingLogEntry)"
    )
    return lines


def part4b_deletion_evidence(logins, min_activity=0.5, top_n=10):
    """Part 4b: computed evidence about whose records are missing. Reports
    facts only; the judgment about who deleted them is made elsewhere."""
    gaps = log_entry_gaps(logins)
    gap_dates = set(pd.to_datetime(gaps["GapDate"]))
    per_date = gaps.groupby("GapDate")["Missing"].sum()

    # Absence test on weekdays: how often do regular users appear on gap dates?
    weekday_logins = logins[logins["Date"].dt.dayofweek < 5]
    is_gap = weekday_logins["Date"].isin(gap_dates)
    gap_weekdays = weekday_logins.loc[is_gap, "Date"].nunique()
    other_weekdays = weekday_logins.loc[~is_gap, "Date"].nunique()
    user_days = weekday_logins[["UserName", "Date"]].drop_duplicates()
    user_days["Gap"] = user_days["Date"].isin(gap_dates)
    presence = user_days.groupby("UserName")["Gap"].agg(
        GapWeekdays="sum", OtherWeekdays=lambda g: int((~g).sum())
    )
    presence["Share of other weekdays"] = presence["OtherWeekdays"] / other_weekdays
    presence["Share of gap weekdays"] = presence["GapWeekdays"] / gap_weekdays
    regular = presence[presence["Share of other weekdays"] >= min_activity].copy()
    regular["Ratio"] = regular["Share of gap weekdays"] / regular["Share of other weekdays"]
    regular = regular.sort_values(["Ratio", "UserName"]).reset_index()

    absence_table = pd.DataFrame({
        "UserName": regular["UserName"],
        "Active on other weekdays": regular["Share of other weekdays"].map(lambda v: f"{v * 100:.1f}%"),
        "Active on gap weekdays": regular["Share of gap weekdays"].map(lambda v: f"{v * 100:.1f}%"),
        "Gap weekdays present": regular["GapWeekdays"].astype(int),
    }).head(top_n)

    lines = [
        "### b. Evidence about the missing records",
        "",
        "Computed facts only — the judgment about who deleted the records belongs"
        " in INTERPRETATION.md.",
        "",
        f"- Gap dates (date of the record just before each gap): {len(per_date)}"
        f" distinct dates, {gap_weekdays} of them weekdays.",
        "",
        "Missing records per gap date:",
        "",
    ]
    date_table = pd.DataFrame({
        "GapDate": [d.strftime("%Y-%m-%d") for d in per_date.index],
        "Day": [d.day_name() for d in per_date.index],
        "Missing": per_date.values.astype(int),
    })
    lines += markdown_table(date_table)
    lines += [
        "",
        f"Absence test: users active on at least {min_activity * 100:.0f}% of the"
        f" {other_weekdays} non-gap weekdays ({len(regular)} users), ranked by how"
        f" often they appear on the {gap_weekdays} gap weekdays relative to other"
        f" weekdays (lowest first). Top {top_n}:",
        "",
    ]
    lines += markdown_table(absence_table)

    # Profile of the user who appears least on gap dates, compared with the gaps.
    candidate = regular.loc[0, "UserName"]
    rows = logins[logins["UserName"] == candidate]
    per_active_day = len(rows) / rows["Date"].nunique()
    per_gap_date = gaps["Missing"].sum() / len(per_date)
    cand_hours = rows["Timestamp"].dt.hour.value_counts(normalize=True)
    gap_hours = pd.to_datetime(gaps["BeforeTime"]).dt.hour.value_counts(normalize=True)
    hours = sorted(set(cand_hours.index) | set(gap_hours.index))
    hour_table = pd.DataFrame({
        "Hour": [f"{h:02d}:00" for h in hours],
        f"{candidate} attempts": [f"{cand_hours.get(h, 0) * 100:.1f}%" for h in hours],
        "Gaps": [f"{gap_hours.get(h, 0) * 100:.1f}%" for h in hours],
    })
    lines += [
        "",
        f"Profile of the user least present on gap dates ({candidate}) compared with the gaps:",
        "",
        f"- {candidate}: {len(rows):,} attempts over {rows['Date'].nunique()} active"
        f" days = {per_active_day:.1f} attempts per active day.",
        f"- Gaps: {int(gaps['Missing'].sum()):,} missing records over {len(per_date)}"
        f" gap dates = {per_gap_date:.1f} missing records per gap date.",
        f"- Time of day: {candidate}'s attempts fall between"
        f" {rows['LoginTime'].min()} and {rows['LoginTime'].max()}; the record just"
        f" before each gap falls between {gaps['BeforeTime'].dt.strftime('%H:%M:%S').min()}"
        f" and {gaps['BeforeTime'].dt.strftime('%H:%M:%S').max()}; the whole log spans"
        f" {logins['LoginTime'].min()} to {logins['LoginTime'].max()}.",
        "",
        "Share by hour of day:",
        "",
    ]
    lines += markdown_table(hour_table)
    return lines


def part5_holidays(logins):
    """Part 5: logins on company holidays compared with what a normal day of
    the same weekday looks like (and with weekends). Saves holiday_summary.csv
    and a grouped bar chart."""
    holiday_dates = {name: pd.Timestamp(d) for name, d in HOLIDAYS.items()}
    all_days = pd.date_range(logins["Date"].min(), logins["Date"].max())
    daily = logins.groupby("Date").size().reindex(all_days, fill_value=0)
    normal = daily[~daily.index.isin(list(holiday_dates.values()))]
    weekday_name = normal.index.day_name()
    weekend_avg = normal[weekday_name.isin(["Saturday", "Sunday"])].mean()
    saturday_avg = normal[weekday_name == "Saturday"].mean()
    sunday_avg = normal[weekday_name == "Sunday"].mean()

    # Out-of-order timestamps: a record whose time is earlier than the record before it.
    ordered = logins.sort_values("LogEntry")
    backwards = ordered[ordered["Timestamp"].diff().dt.total_seconds() < 0]
    total_backwards = len(backwards)

    rows, notes = [], []
    for name, day in holiday_dates.items():
        on_day = logins[logins["Date"] == day]
        weekday = day.day_name()
        same_weekday = normal[weekday_name == weekday]
        same_avg = same_weekday.mean()
        per_user = on_day["UserName"].value_counts()
        burst_users = per_user[per_user > BURST_THRESHOLD]
        burst = on_day[on_day["UserName"].isin(burst_users.index)]
        rows.append({
            "Holiday": name,
            "Date": day.strftime("%Y-%m-%d"),
            "Weekday": weekday,
            "LoginAttempts": len(on_day),
            "Successful": int((on_day["LoginSuccess"] == "Success").sum()),
            "Failed": int((on_day["LoginSuccess"] == "Failure").sum()),
            "DistinctUsers": on_day["UserName"].nunique(),
            "SameWeekdayAvg": round(same_avg, 2),
            "SameWeekdayDays": len(same_weekday),
            "PctOfSameWeekdayAvg": round(len(on_day) / same_avg * 100, 2),
            "WeekendDayAvg": round(weekend_avg, 2),
            "AttemptsFromOutsideUS": int((on_day["Country"] != "United States").sum()),
            "AttemptsExcludingTopUserBurst": len(on_day) - len(burst),
            "OutOfOrderTimestamps": int((backwards["Date"] == day).sum()),
        })
        for user, count in burst_users.items():
            b = on_day[on_day["UserName"] == user]
            countries = b["Country"].value_counts()
            notes.append(
                f"- **{name}: burst of {count:,} attempts on one account ({user}).**"
                f" {int((b['LoginSuccess'] == 'Failure').sum()):,} failed,"
                f" {int((b['LoginSuccess'] == 'Success').sum()):,} succeeded;"
                f" from {b['IPAddress'].nunique():,} IP addresses in"
                f" {', '.join(f'{c} ({n:,})' for c, n in countries.items())};"
                f" between {b['LoginTime'].min()} and {b['LoginTime'].max()}."
                f" Without it, {name} had {len(on_day) - count:,} attempts"
                f" from {on_day.loc[on_day['UserName'] != user, 'UserName'].nunique():,} users."
            )
            for country in countries.index:
                if country == "United States":
                    continue
                elsewhere = logins[(logins["Country"] == country) & (logins["Date"] != day)]
                if elsewhere.empty:
                    notes.append(
                        f"  - These are the only attempts from {country} anywhere in the log."
                    )

    table = pd.DataFrame(rows)
    table.to_csv(HOLIDAY_FILE, index=False)

    chart = holiday_chart(table)

    display = pd.DataFrame({
        "Holiday": table["Holiday"],
        "Date": table["Date"],
        "Weekday": table["Weekday"],
        "Attempts": table["LoginAttempts"],
        "Same-weekday avg (expected if open)": table["SameWeekdayAvg"].map(lambda v: f"{v:,.0f}"),
        "% of same-weekday avg": table["PctOfSameWeekdayAvg"].map(lambda v: f"{v:.2f}%"),
        "Distinct users": table["DistinctUsers"],
        "Failed": table["Failed"],
        "Outside US": table["AttemptsFromOutsideUS"],
        "Excl. burst": table["AttemptsExcludingTopUserBurst"],
    })

    lines = [
        "## Part 5 — Holidays",
        "",
        "- Holidays (company closed): "
        + ", ".join(f"{n} ({d})" for n, d in HOLIDAYS.items()) + ".",
        "- Expectation: if the company is closed, a holiday should look like a weekend"
        " day — far fewer attempts than a normal working day of the same weekday.",
        "- Baseline (what an open day looks like): the average daily attempts on the"
        " same weekday, excluding the holidays themselves, across the log period"
        f" ({logins['Date'].min():%Y-%m-%d} to {logins['Date'].max():%Y-%m-%d}).",
        f"- Closed-day reference: weekend average {weekend_avg:,.0f} attempts per day"
        f" (Saturday {saturday_avg:,.0f}, Sunday {sunday_avg:,.0f}).",
        f"- Burst: one user with more than {BURST_THRESHOLD:,} attempts on the holiday;"
        " \"Excl. burst\" removes those attempts.",
        f"- Full results with every comparison column: [{HOLIDAY_FILE.name}]({HOLIDAY_FILE.name})",
        "",
    ]
    lines += markdown_table(display)
    lines += [""]
    lines += notes if notes else ["- No holiday had a single-user burst."]
    on_holidays = int(table["OutOfOrderTimestamps"].sum())
    lines.append(
        f"- Out-of-order timestamps (a record timed earlier than the LogEntry before it):"
        f" {total_backwards} in the whole log, {on_holidays} of them on holidays"
        + "".join(
            f"; {r.Holiday}: {r.OutOfOrderTimestamps}"
            for r in table.itertuples() if r.OutOfOrderTimestamps
        ) + "."
    )
    lines += ["", f"![Holiday login attempts vs. same-weekday average]({chart})"]
    return lines


def haversine_miles(lat1, lon1, lat2, lon2):
    """Great-circle (straight-line) distance in miles between two points."""
    lat1, lon1, lat2, lon2 = (np.radians(np.asarray(v, dtype=float)) for v in (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_MILES * np.arcsin(np.sqrt(a))


def min_travel_hours(miles):
    """Fastest realistic door-to-door time: the quicker of driving and flying."""
    drive = miles * ROAD_FACTOR / DRIVE_MPH
    fly = AIRPORT_OVERHEAD_HOURS + miles / FLIGHT_MPH
    return np.minimum(drive, fly)


def part6_travel_distance(logins, employees, closest_n=10):
    """Part 6: are the location and time between each username's consecutive
    U.S. logins reasonable? Applies a pair rule (infeasible trip) and a
    pattern rule (repeated long-distance switching). Saves distance_flags.csv."""
    us = logins[logins["Country"] == "United States"].sort_values(
        ["UserName", "Timestamp", "LogEntry"]
    )
    prev = us.groupby("UserName").shift()
    pairs = pd.DataFrame({
        "UserName": us["UserName"],
        "LogEntry1": prev["LogEntry"], "Timestamp1": prev["Timestamp"],
        "State1": prev["State"], "IPAddress1": prev["IPAddress"],
        "Latitude1": prev["Latitude"], "Longitude1": prev["Longitude"],
        "LogEntry2": us["LogEntry"], "Timestamp2": us["Timestamp"],
        "State2": us["State"], "IPAddress2": us["IPAddress"],
        "Latitude2": us["Latitude"], "Longitude2": us["Longitude"],
    }).dropna(subset=["LogEntry1"])
    pairs["LogEntry1"] = pairs["LogEntry1"].astype(int)
    pairs["DistanceMiles"] = haversine_miles(
        pairs["Latitude1"], pairs["Longitude1"], pairs["Latitude2"], pairs["Longitude2"]
    )
    pairs["HoursBetween"] = (pairs["Timestamp2"] - pairs["Timestamp1"]).dt.total_seconds() / 3600
    pairs["MinTravelHours"] = min_travel_hours(pairs["DistanceMiles"])
    pairs["ImpliedMPH"] = pairs["DistanceMiles"] / pairs["HoursBetween"].where(pairs["HoursBetween"] > 0)
    pairs["SameDay"] = pairs["Timestamp1"].dt.date == pairs["Timestamp2"].dt.date
    pairs["EmployeeName"] = pairs["UserName"].map(employee_names(employees)).fillna(NOT_IN_EMPLOYEE_FILE)

    moved = pairs[pairs["DistanceMiles"] > MIN_DISTANCE_MILES].copy()
    moved["SlackHours"] = moved["HoursBetween"] - moved["MinTravelHours"]
    moved["TimeVsNeeded"] = moved["HoursBetween"] / moved["MinTravelHours"]

    # Pair rule: not enough time to make the trip door to door.
    infeasible = moved[moved["HoursBetween"] < moved["MinTravelHours"]].copy()
    infeasible["FlagType"] = "Infeasible trip"
    infeasible["Reason"] = infeasible.apply(
        lambda r: f"{r.DistanceMiles:,.0f} mi in {r.HoursBetween:.1f} h; fastest realistic"
                  f" trip needs {r.MinTravelHours:.1f} h", axis=1)

    # Pattern rule: many long-distance switches by the same user.
    long_moves = pairs[pairs["DistanceMiles"] > LONG_DISTANCE_MILES]
    switch_counts = long_moves["UserName"].value_counts()
    pattern_users = switch_counts[switch_counts >= PATTERN_MIN_SWITCHES]
    pattern = long_moves[long_moves["UserName"].isin(pattern_users.index)].copy()
    pattern["SlackHours"] = pattern["HoursBetween"] - pattern["MinTravelHours"]
    pattern["TimeVsNeeded"] = pattern["HoursBetween"] / pattern["MinTravelHours"]
    pattern["FlagType"] = "Repeated long-distance switching"
    pattern["Reason"] = pattern.apply(
        lambda r: f"{r.DistanceMiles:,.0f} mi switch ({r.State1} to {r.State2});"
                  f" user has {switch_counts[r.UserName]} switches over"
                  f" {LONG_DISTANCE_MILES:,} mi", axis=1)

    flags = pd.concat([infeasible, pattern])
    if not flags.empty:
        flags = (
            flags.groupby(["UserName", "LogEntry1", "LogEntry2"], as_index=False)
            .agg({**{c: "first" for c in flags.columns
                     if c not in ("UserName", "LogEntry1", "LogEntry2", "FlagType", "Reason")},
                  "FlagType": "; ".join, "Reason": "; ".join})
        )
    columns = [
        "FlagType", "UserName", "EmployeeName",
        "LogEntry1", "Timestamp1", "State1", "IPAddress1", "Latitude1", "Longitude1",
        "LogEntry2", "Timestamp2", "State2", "IPAddress2", "Latitude2", "Longitude2",
        "DistanceMiles", "HoursBetween", "MinTravelHours", "SlackHours", "ImpliedMPH",
        "SameDay", "Reason",
    ]
    flags = flags.reindex(columns=columns).sort_values(["UserName", "Timestamp1"])
    out = flags.copy()
    for col in ("Timestamp1", "Timestamp2"):
        out[col] = pd.to_datetime(out[col]).dt.strftime("%Y-%m-%d %H:%M:%S")
    for col in ("DistanceMiles", "HoursBetween", "MinTravelHours", "SlackHours", "ImpliedMPH"):
        out[col] = out[col].astype(float).round(2)
    out.to_csv(DISTANCE_FLAGS_FILE, index=False)

    n_infeasible, n_pattern = len(infeasible), len(pattern)
    same_day = int(flags["SameDay"].astype(bool).sum()) if len(flags) else 0
    fastest = pairs.loc[pairs["ImpliedMPH"].idxmax()]

    lines = [
        "## Part 6 — Travel distance between consecutive logins",
        "",
        "**Method**",
        "",
        "- Scope: U.S. logins only (Country = United States), all attempts (success and"
        " failure). For each username, logins are put in time order and every"
        " consecutive pair is compared.",
        "- Distance: straight-line (great-circle) miles between the two logins'"
        f" latitude/longitude (haversine formula, Earth radius {EARTH_RADIUS_MILES:,} mi)."
        " Locations come from IP addresses and are approximate.",
        "- Time: all LoginTimes are treated as one company clock (no time-zone adjustment).",
        "- Expectation: a person needs enough time to travel door to door between two"
        " logins. The fastest realistic trip is the quicker of:",
        f"  - driving: distance x {ROAD_FACTOR} (roads are longer than a straight line)"
        f" at {DRIVE_MPH} mph;",
        f"  - flying: {AIRPORT_OVERHEAD_HOURS} hours of fixed overhead (getting from the"
        " office to the airport, security, boarding, taxiing, deplaning, getting to the"
        f" destination) plus flight time at {FLIGHT_MPH} mph.",
        "",
        "**Rules**",
        "",
        f"- Pair rule (infeasible trip): distance over {MIN_DISTANCE_MILES} miles **and**"
        " time between the logins shorter than the fastest realistic trip.",
        f"- Pattern rule (repeated long-distance switching): a user with"
        f" {PATTERN_MIN_SWITCHES} or more consecutive-login moves over"
        f" {LONG_DISTANCE_MILES:,} miles; every such move by that user is flagged."
        " Each trip may be feasible on its own, but repeated cross-country travel"
        " while logging in daily is not a routine work pattern.",
        "- Same day: both logins on the same calendar date.",
        "",
        "**Results**",
        "",
        f"- Consecutive U.S. login pairs checked: {len(pairs):,}"
        f" ({len(moved):,} with a move over {MIN_DISTANCE_MILES} miles)",
        f"- Fastest implied speed in the whole log: {fastest.ImpliedMPH:,.1f} mph"
        f" ({fastest.UserName}, {fastest.DistanceMiles:,.0f} mi in"
        f" {fastest.HoursBetween:.1f} h).",
        f"- Pair rule (infeasible trip): **{n_infeasible:,} pairs flagged**",
        f"- Pattern rule: **{n_pattern:,} pairs flagged** from {len(pattern_users)} user(s)",
        f"- **Total flagged pairs: {len(flags):,}** (a pair flagged by both rules counts"
        f" once); **on the same day: {same_day:,}**",
        f"- Full list: [{DISTANCE_FLAGS_FILE.name}]({DISTANCE_FLAGS_FILE.name})",
    ]

    if len(pattern_users):
        summary = []
        for user, n in pattern_users.items():
            rows = pattern[pattern["UserName"] == user]
            states = sorted(set(rows["State1"]) | set(rows["State2"]))
            summary.append({
                "UserName": user,
                "EmployeeName": rows["EmployeeName"].iloc[0],
                "Long-distance switches": int(n),
                "States": ", ".join(states),
                "Median miles": f"{rows['DistanceMiles'].median():,.0f}",
                "Fastest switch (h)": f"{rows['HoursBetween'].min():.1f}",
                "Switches within 24 h": int((rows["HoursBetween"] < 24).sum()),
                "Same-day switches": int(rows["SameDay"].sum()),
            })
        lines += ["", "Pattern rule — users flagged:", ""]
        lines += markdown_table(pd.DataFrame(summary))

    scatter = travel_scatter_chart(moved, flags)
    ratio = travel_ratio_chart(moved, flags)
    lines += [
        "",
        "Distance vs. time between logins — every pair with a move over"
        f" {MIN_DISTANCE_MILES} miles. The line is the fastest realistic door-to-door"
        " trip; points in the shaded area left of it would be infeasible. Flagged"
        " pairs are in color.",
        "",
        f"![Distance vs. time between consecutive logins]({scatter})",
        "",
        "Time to spare — the same pairs, as time available ÷ time needed for the"
        " fastest realistic trip. 1.0 means just enough time; anything in the shaded"
        " area below it would be infeasible. The closer a point is to the line, the"
        " tighter the trip.",
        "",
        f"![Time available vs. time needed]({ratio})",
    ]

    closest = moved.sort_values(["TimeVsNeeded", "UserName"]).head(closest_n)
    closest_table = pd.DataFrame({
        "UserName": closest["UserName"],
        "LogEntry1": closest["LogEntry1"],
        "LogEntry2": closest["LogEntry2"],
        "From": closest["State1"],
        "To": closest["State2"],
        "Miles": closest["DistanceMiles"].map(lambda v: f"{v:,.0f}"),
        "Hours between": closest["HoursBetween"].map(lambda v: f"{v:.2f}"),
        "Min travel (h)": closest["MinTravelHours"].map(lambda v: f"{v:.2f}"),
        "Spare (h)": closest["SlackHours"].map(lambda v: f"{v:.2f}"),
        "Same day": closest["SameDay"].map({True: "Yes", False: "No"}),
    })
    lines += [
        "",
        f"Closest to infeasible — the {closest_n} pairs (moves over {MIN_DISTANCE_MILES}"
        " miles) with the least spare time compared with the fastest realistic trip:",
        "",
    ]
    lines += markdown_table(closest_table)
    return lines


def part7_fixed_time_logins(logins, employees, top_n=10):
    """Part 7: users whose logins cluster tightly at fixed times of day that
    match 8-hour shift changes (06:00, 14:00, 22:00). Reports facts only."""
    emp = logins[logins["UserName"].isin(set(employees["UserName"]))].copy()
    minute = emp["Timestamp"].dt.hour * 60 + emp["Timestamp"].dt.minute + emp["Timestamp"].dt.second / 60
    targets = np.array([int(t[:2]) * 60 + int(t[3:]) for t in SHIFT_TIMES])
    dist = np.abs(minute.to_numpy()[:, None] - targets[None, :])
    emp["MinutesFromShift"] = dist.min(axis=1)
    emp["NearestShift"] = np.array(SHIFT_TIMES)[dist.argmin(axis=1)]
    emp["AtShift"] = emp["MinutesFromShift"] <= SHIFT_WINDOW_MINUTES
    emp["MinuteOfDay"] = minute

    per_user = emp.groupby("UserName").agg(
        Attempts=("LogEntry", "size"),
        ActiveDays=("Date", "nunique"),
        DistinctHours=("Timestamp", lambda t: t.dt.hour.nunique()),
        ShareAtShift=("AtShift", "mean"),
        ShareNear=("MinutesFromShift", lambda m: (m <= SHIFT_NEAR_MINUTES).mean()),
        MaxMinutesFromShift=("MinutesFromShift", "max"),
        FailureRate=("LoginSuccess", lambda s: (s == "Failure").mean()),
    )
    company_near = (emp["MinutesFromShift"] <= SHIFT_NEAR_MINUTES).mean()
    company_at = emp["AtShift"].mean()
    median_hours = per_user["DistinctHours"].median()
    ranked = per_user.sort_values(["ShareAtShift", "Attempts"], ascending=[False, False])
    highlighted = ranked[ranked["ShareAtShift"] >= FIXED_TIME_SHARE].index.tolist()

    # For highlighted users: which shift windows they use, and how many days hit all of them.
    detail = []
    for user in highlighted:
        rows = emp[emp["UserName"] == user]
        at = rows[rows["AtShift"]]
        windows = [t for t in SHIFT_TIMES
                   if (at["NearestShift"] == t).sum() / len(rows) >= WINDOW_USE_SHARE]
        per_day = at[at["NearestShift"].isin(windows)].groupby("Date")["NearestShift"].nunique()
        visits = at.groupby(["Date", "NearestShift"]).size()
        detail.append({
            "UserName": user,
            "EmployeeName": employee_names(employees).get(user, ""),
            "Shift times used": ", ".join(windows),
            "Active days": int(rows["Date"].nunique()),
            "Days hitting all of them": int((per_day == len(windows)).sum()),
            "Typical attempts per visit": f"{visits.median():.0f}",
            "First login (time of day)": rows["LoginTime"].min(),
            "Last login (time of day)": rows["LoginTime"].max(),
        })

    top = ranked.head(top_n).reset_index()
    top_table = pd.DataFrame({
        "UserName": top["UserName"],
        "Attempts": top["Attempts"].astype(int),
        f"Within {SHIFT_WINDOW_MINUTES} min of a shift time": top["ShareAtShift"].map(lambda v: f"{v * 100:.1f}%"),
        f"Within {SHIFT_NEAR_MINUTES} min": top["ShareNear"].map(lambda v: f"{v * 100:.1f}%"),
        "Distinct hours used": top["DistinctHours"].astype(int),
        "Furthest from a shift time (min)": top["MaxMinutesFromShift"].map(lambda v: f"{v:.0f}"),
        "Failure rate": top["FailureRate"].map(lambda v: f"{v * 100:.1f}%"),
    })

    chart = fixed_time_chart(emp, highlighted)

    lines = [
        "## Part 7 — Open-ended: logins at fixed shift-change times",
        "",
        "Computed facts only — interpretation belongs in INTERPRETATION.md.",
        "",
        "- Question: does anyone log in only at fixed times of day, rather than"
        " spread through the working day like everyone else?",
        f"- Reference times: {', '.join(SHIFT_TIMES)} — the changeovers of a"
        " three-shift, 8-hour schedule.",
        f"- Measure: share of each employee's login attempts within {SHIFT_WINDOW_MINUTES}"
        f" minutes of one of those times (and within {SHIFT_NEAR_MINUTES} minutes, a"
        " tighter version). Scope: all attempts by usernames in employee_data.csv"
        " (Admin excluded).",
        f"- Company-wide: {company_at * 100:.1f}% of employee attempts fall within"
        f" {SHIFT_WINDOW_MINUTES} min of a shift time ({company_near * 100:.1f}% within"
        f" {SHIFT_NEAR_MINUTES} min). The median employee logs in during"
        f" {median_hours:.0f} different hours of the day.",
        f"- Employees with at least {FIXED_TIME_SHARE * 100:.0f}% of attempts at shift"
        f" times: **{len(highlighted)}**"
        + (f" ({', '.join(highlighted)})" if highlighted else ""),
        "",
        f"Top {top_n} employees by share of attempts at shift times:",
        "",
    ]
    lines += markdown_table(top_table)
    if detail:
        lines += [
            "",
            f"Highlighted employees — which shift times they use (a time counts if at"
            f" least {WINDOW_USE_SHARE * 100:.0f}% of their attempts fall in its window)"
            " and how consistently:",
            "",
        ]
        lines += markdown_table(pd.DataFrame(detail))
    lines += [
        "",
        "Top: share of attempts in each 10-minute slot of the day, highlighted employees"
        " vs. all other employees. Bottom: every login by the highlighted employees,"
        " by date and time of day.",
        "",
        f"![Login times of day: fixed-time accounts vs. everyone else]({chart})",
    ]
    return lines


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


def horizontal_bar_chart(labels, values, highlight, base_label, highlight_label,
                         reference, reference_label, title, xlabel, filename):
    """Save a ranked horizontal bar chart of percentages (first label at the
    top) to charts/ and return its path relative to FACTS.md.

    Bars where `highlight` is True use HIGHLIGHT_COLOR; a dashed vertical line
    marks `reference`. Each bar is labelled with its value.
    """
    CHARTS_DIR.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 0.38 * len(labels) + 1.6), dpi=150)
    y = range(len(labels))
    colors = [HIGHLIGHT_COLOR if h else BAR_COLOR for h in highlight]
    ax.barh(y, values, color=colors, height=0.7, zorder=2)
    ax.set_yticks(list(y), labels)
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    for yi, v in zip(y, values):
        ax.text(min(v, 100) + 1, yi, f"{v:.2f}%", va="center", fontsize=8,
                color=TEXT_COLOR, clip_on=False)

    ax.axvline(reference, color=MUTED_COLOR, linestyle="--", linewidth=1, zorder=3)
    ax.set_ylim(len(labels) - 0.5, -1.2)  # Room above rank 1 for the reference label.
    ax.text(reference + 1, -0.75, reference_label, fontsize=8,
            color=MUTED_COLOR, va="center")

    handles = [matplotlib.patches.Patch(color=BAR_COLOR, label=base_label)]
    if any(highlight):
        handles.append(matplotlib.patches.Patch(color=HIGHLIGHT_COLOR, label=highlight_label))
    ax.legend(handles=handles, loc="lower right", frameon=False, fontsize=8,
              labelcolor=TEXT_COLOR)

    ax.set_title(title, color=TEXT_COLOR, fontsize=13, loc="left", pad=12)
    ax.set_xlabel(xlabel, color=MUTED_COLOR)
    ax.grid(axis="x", color=GRID_COLOR, linewidth=0.8, zorder=0)
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_color(MUTED_COLOR)
    ax.tick_params(colors=MUTED_COLOR, length=0)
    ax.tick_params(axis="y", labelcolor=TEXT_COLOR)
    fig.tight_layout()
    path = CHARTS_DIR / filename
    fig.savefig(path)
    plt.close(fig)
    return path.relative_to(REPO_DIR).as_posix()


def holiday_chart(table):
    """Grouped bars per holiday: actual attempts vs. the same-weekday average.
    Any single-user burst is drawn as a hatched segment inside the actual bar."""
    CHARTS_DIR.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=150)
    x = list(range(len(table)))
    width = 0.36
    actual_x = [i - width / 2 - 0.01 for i in x]
    base_x = [i + width / 2 + 0.01 for i in x]
    normal_part = table["AttemptsExcludingTopUserBurst"]
    burst_part = table["LoginAttempts"] - normal_part

    ax.bar(actual_x, normal_part, width, color=BAR_COLOR, zorder=2, label="Actual attempts")
    if burst_part.any():
        ax.bar(actual_x, burst_part, width, bottom=normal_part, color="white",
               edgecolor=BAR_COLOR, hatch="///", linewidth=1, zorder=2,
               label="of which: single-user burst")
    ax.bar(base_x, table["SameWeekdayAvg"], width, color=BASELINE_COLOR, zorder=2,
           label="Same-weekday average (expected if open)")

    for xi, v in zip(actual_x, table["LoginAttempts"]):
        ax.text(xi, v + 120, f"{v:,}", ha="center", va="bottom", fontsize=8, color=TEXT_COLOR)
    for xi, n, b in zip(actual_x, normal_part, burst_part):
        if b:
            ax.text(xi, n + 300, f"{n:,} excl.\nburst", ha="center", va="bottom",
                    fontsize=7, color=TEXT_COLOR, zorder=3,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1))
    for xi, v in zip(base_x, table["SameWeekdayAvg"]):
        ax.text(xi, v + 120, f"{v:,.0f}", ha="center", va="bottom", fontsize=8, color=TEXT_COLOR)

    ax.set_xticks(x, [f"{h}\n{d} ({w[:3]})" for h, d, w in
                      zip(table["Holiday"], table["Date"], table["Weekday"])])
    ax.set_ylim(0, max(table["LoginAttempts"].max(), table["SameWeekdayAvg"].max()) * 1.25)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_ylabel("Login attempts", color=MUTED_COLOR)
    ax.set_title("Holiday login attempts vs. a normal day of the same weekday",
                 color=TEXT_COLOR, fontsize=13, loc="left", pad=12)
    ax.legend(loc="upper left", frameon=False, fontsize=8, labelcolor=TEXT_COLOR, ncol=3)
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(MUTED_COLOR)
    ax.tick_params(colors=MUTED_COLOR, length=0)
    ax.tick_params(axis="x", labelcolor=TEXT_COLOR)
    fig.tight_layout()
    path = CHARTS_DIR / "part5_holidays.png"
    fig.savefig(path)
    plt.close(fig)
    return path.relative_to(REPO_DIR).as_posix()


FLAG_STYLES = {
    "Repeated long-distance switching": HIGHLIGHT_COLOR,
    "Infeasible trip": "#ec4647",
}


def _flag_masks(moved, flags):
    """For each flag type, a boolean mask over `moved` marking flagged pairs."""
    masks = {}
    keys = moved.set_index(["UserName", "LogEntry1", "LogEntry2"]).index
    for flag_type in FLAG_STYLES:
        hit = flags[flags["FlagType"].fillna("").str.contains(flag_type, regex=False)]
        hit_keys = set(zip(hit["UserName"], hit["LogEntry1"], hit["LogEntry2"]))
        masks[flag_type] = np.array([k in hit_keys for k in keys])
    return masks


def _style_axes(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED_COLOR)
    ax.tick_params(colors=MUTED_COLOR)
    ax.grid(color=GRID_COLOR, linewidth=0.8, zorder=0)


def _plot_pairs(ax, x, y, moved, flags):
    """Gray background dots for ordinary pairs; colored, larger dots for flags."""
    masks = _flag_masks(moved, flags)
    any_flag = np.zeros(len(moved), dtype=bool)
    for m in masks.values():
        any_flag |= m
    ax.scatter(x[~any_flag], y[~any_flag], s=10, color=BASELINE_COLOR, alpha=0.6,
               edgecolors="none", zorder=2,
               label=f"Not flagged ({(~any_flag).sum():,})")
    for flag_type, color in FLAG_STYLES.items():
        m = masks[flag_type]
        if m.any():
            ax.scatter(x[m], y[m], s=26, color=color, edgecolors="white",
                       linewidths=0.6, zorder=3,
                       label=f"Flagged: {flag_type.lower()} ({m.sum():,})")


def travel_scatter_chart(moved, flags):
    """Distance vs. hours since previous login, with the feasibility boundary."""
    CHARTS_DIR.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
    x = moved["HoursBetween"].to_numpy()
    y = moved["DistanceMiles"].to_numpy()
    x_min = max(min(x.min(), 0.5) / 1.5, 0.05)
    x_max = x.max() * 1.5
    y_max = max(y.max() * 1.1, 2000)

    miles = np.linspace(0, y_max, 400)
    boundary = min_travel_hours(miles)
    ax.fill_betweenx(miles, x_min, boundary, color="#ec4647", alpha=0.08, zorder=1,
                     label="Too little time to make the trip")
    ax.plot(boundary, miles, color=TEXT_COLOR, linewidth=1.2, zorder=4,
            label=f"Fastest realistic trip (drive, or fly + {AIRPORT_OVERHEAD_HOURS} h overhead)")
    ax.axhline(MIN_DISTANCE_MILES, color=MUTED_COLOR, linestyle=":", linewidth=1, zorder=1)
    ax.text(x_max / 1.1, MIN_DISTANCE_MILES + 25, f"{MIN_DISTANCE_MILES}-mile minimum",
            ha="right", va="bottom", fontsize=7, color=MUTED_COLOR)

    _plot_pairs(ax, x, y, moved, flags)

    tight = moved.loc[moved["TimeVsNeeded"].idxmin()]
    ax.annotate(
        f"Tightest: {tight.UserName}\n{tight.DistanceMiles:,.0f} mi in"
        f" {tight.HoursBetween:.1f} h ({tight.SlackHours:.2f} h to spare)",
        xy=(tight.HoursBetween, tight.DistanceMiles),
        xytext=(tight.HoursBetween * 0.12, tight.DistanceMiles * 0.62),
        fontsize=7, color=TEXT_COLOR,
        arrowprops=dict(arrowstyle="-", color=MUTED_COLOR, linewidth=0.8),
    )

    ax.set_xscale("log")
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(0, y_max)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
        lambda v, _: f"{v:g} h"))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_xlabel("Hours since the user's previous login (log scale)", color=MUTED_COLOR)
    ax.set_ylabel("Distance from previous login (miles)", color=MUTED_COLOR)
    ax.set_title("Distance vs. time between consecutive U.S. logins",
                 color=TEXT_COLOR, fontsize=13, loc="left", pad=12)
    _style_axes(ax)
    ax.legend(loc="center right", frameon=True, facecolor="white", edgecolor="none",
              fontsize=7, labelcolor=TEXT_COLOR)
    fig.tight_layout()
    path = CHARTS_DIR / "part6_distance_vs_time.png"
    fig.savefig(path)
    plt.close(fig)
    return path.relative_to(REPO_DIR).as_posix()


def travel_ratio_chart(moved, flags):
    """Time available / time needed vs. distance; 1.0 is the feasibility line."""
    CHARTS_DIR.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
    x = moved["DistanceMiles"].to_numpy()
    y = moved["TimeVsNeeded"].to_numpy()
    y_min = min(y.min() / 1.5, 0.5)
    y_max = y.max() * 1.5
    x_max = max(x.max() * 1.05, 2000)

    ax.axhspan(y_min, 1, color="#ec4647", alpha=0.08, zorder=1,
               label="Too little time to make the trip")
    ax.axhline(1, color=TEXT_COLOR, linewidth=1.2, zorder=4,
               label="Just enough time (1.0)")
    _plot_pairs(ax, x, y, moved, flags)

    tight = moved.loc[moved["TimeVsNeeded"].idxmin()]
    ax.annotate(
        f"Tightest: {tight.UserName}\n{tight.TimeVsNeeded:.2f}x the time needed"
        f" ({tight.SlackHours:.2f} h to spare)",
        xy=(tight.DistanceMiles, tight.TimeVsNeeded),
        xytext=(tight.DistanceMiles * 0.55, tight.TimeVsNeeded * 0.62),
        fontsize=7, color=TEXT_COLOR,
        arrowprops=dict(arrowstyle="-", color=MUTED_COLOR, linewidth=0.8),
    )

    ax.set_yscale("log")
    ax.set_ylim(y_min, y_max)
    ax.set_xlim(0, x_max)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}x"))
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_xlabel("Distance from previous login (miles)", color=MUTED_COLOR)
    ax.set_ylabel("Time available ÷ time needed (log scale)", color=MUTED_COLOR)
    ax.set_title("How much time each trip had to spare",
                 color=TEXT_COLOR, fontsize=13, loc="left", pad=12)
    _style_axes(ax)
    ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="none",
              fontsize=7, labelcolor=TEXT_COLOR)
    fig.tight_layout()
    path = CHARTS_DIR / "part6_time_to_spare.png"
    fig.savefig(path)
    plt.close(fig)
    return path.relative_to(REPO_DIR).as_posix()


def fixed_time_chart(emp, highlighted):
    """Two panels: (top) time-of-day distribution, highlighted users vs. all
    other employees; (bottom) each highlighted user's logins by date and time."""
    CHARTS_DIR.mkdir(exist_ok=True)
    colors = [HIGHLIGHT_COLOR, SECOND_COLOR, "#6a4ce2", "#ec4647"]
    fig, (top, bottom) = plt.subplots(
        2, 1, figsize=(8, 8), dpi=150, gridspec_kw={"height_ratios": [1.1, 1]}
    )
    bins = np.arange(4 * 60, 24 * 60 + 10, 10)
    centers = (bins[:-1] + bins[1:]) / 2 / 60
    shift_hours = [int(t[:2]) + int(t[3:]) / 60 for t in SHIFT_TIMES]

    others = emp[~emp["UserName"].isin(highlighted)]
    other_share = np.histogram(others["MinuteOfDay"], bins=bins)[0] / len(others) * 100
    top.fill_between(centers, other_share, step="mid", color=BASELINE_COLOR, alpha=0.5,
                     zorder=2, label=f"All other employees ({others['UserName'].nunique():,})")
    top_max = other_share.max()
    for user, color in zip(highlighted, colors):
        rows = emp[emp["UserName"] == user]
        share = np.histogram(rows["MinuteOfDay"], bins=bins)[0] / len(rows) * 100
        top_max = max(top_max, share.max())
        top.step(centers, share, where="mid", color=color, linewidth=1.6, zorder=3,
                 label=f"{user} ({len(rows):,} attempts)")

    for ax in (top, bottom):
        for h in shift_hours:
            ax.axvline(h, color=MUTED_COLOR, linestyle=":", linewidth=1, zorder=1)
        ax.set_xlim(4, 24)
        ax.set_xticks(range(4, 25, 2), [f"{h:02d}:00" for h in range(4, 25, 2)])
        _style_axes(ax)
    for h, t in zip(shift_hours, SHIFT_TIMES):
        top.text(h, top_max * 1.04, f"{t}", ha="center", va="bottom", fontsize=7,
                 color=MUTED_COLOR)
    top.set_ylim(0, top_max * 1.15)
    top.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    top.set_ylabel("Share of the user's attempts\n(per 10-minute slot)", color=MUTED_COLOR)
    top.set_title("When in the day do people log in?", color=TEXT_COLOR, fontsize=13,
                  loc="left", pad=16)
    top.legend(loc="upper left", bbox_to_anchor=(0.2, 0.98), frameon=True, facecolor="white", edgecolor="none",
               fontsize=7, labelcolor=TEXT_COLOR, title="Dotted lines: 8-hour shift changes",
               title_fontsize=7)

    for user, color in zip(highlighted, colors):
        rows = emp[emp["UserName"] == user]
        bottom.scatter(rows["MinuteOfDay"] / 60, rows["Date"], s=6, color=color,
                       alpha=0.8, edgecolors="none", zorder=3, label=user)
    bottom.invert_yaxis()
    bottom.yaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %Y"))
    bottom.set_xlabel("Time of day", color=MUTED_COLOR)
    bottom.set_ylabel("Date", color=MUTED_COLOR)
    bottom.set_title("Every login by the highlighted employees, May–Nov 2022",
                     color=TEXT_COLOR, fontsize=10, loc="left", pad=8)
    if highlighted:
        bottom.legend(loc="lower left", bbox_to_anchor=(0.2, 0.02), frameon=True, facecolor="white", edgecolor="none",
                      fontsize=7, labelcolor=TEXT_COLOR, markerscale=2)
    fig.tight_layout()
    path = CHARTS_DIR / "part7_fixed_time_logins.png"
    fig.savefig(path)
    plt.close(fig)
    return path.relative_to(REPO_DIR).as_posix()


def markdown_table(df):
    """Render a DataFrame as Markdown table lines (numbers right-aligned,
    integers with thousands separators)."""
    header = "| " + " | ".join(df.columns) + " |"
    align = "|" + "|".join(
        "---:" if pd.api.types.is_numeric_dtype(df[c])
        or df[c].astype(str).str.fullmatch(r"-?[\d,.]+%?").all() else "---"
        for c in df.columns
    ) + "|"
    rows = []
    for _, row in df.iterrows():
        cells = [
            f"{v:,}" if isinstance(v, (int,)) or pd.api.types.is_integer(v) else str(v)
            for v in row
        ]
        rows.append("| " + " | ".join(cells) + " |")
    return [header, align] + rows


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
        + part2d_avg_attempts_per_active_day(logins, employees),
        ["## Part 3 — Employee analysis", ""]
        + part3a_employee_login_counts(logins, employees)
        + [""]
        + part3b_failure_rate_ranking(logins, employees)
        + [""]
        + part3c_post_termination_logins(logins, employees)
        + [""]
        + part3d_inactive_employees(logins, employees)
        + [""]
        + part3e_non_employee_attempts(logins, employees),
        part4a_missing_log_entries(logins)
        + [""]
        + part4b_deletion_evidence(logins),
        part5_holidays(logins),
        part6_travel_distance(logins, employees),
        part7_fixed_time_logins(logins, employees),
        data_checks(logins, employees),
    ]
    write_facts(sections)
    print(f"Wrote {FACTS_FILE.name} ({len(sections)} section(s)).")


if __name__ == "__main__":
    main()
