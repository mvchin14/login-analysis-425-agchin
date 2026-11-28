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
import matplotlib.patches
import matplotlib.pyplot as plt
import matplotlib.ticker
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
NOT_IN_EMPLOYEE_FILE = "(not in employee file)"  # EmployeeName for usernames like Admin.

# Chart styling
BAR_COLOR = "#257de0"
HIGHLIGHT_COLOR = "#f47230"  # Second series color, e.g. usernames not in the employee file.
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


def markdown_table(df):
    """Render a DataFrame as Markdown table lines (numbers right-aligned,
    integers with thousands separators)."""
    header = "| " + " | ".join(df.columns) + " |"
    align = "|" + "|".join(
        "---:" if pd.api.types.is_numeric_dtype(df[c])
        or df[c].astype(str).str.endswith("%").all() else "---"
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
        data_checks(logins, employees),
    ]
    write_facts(sections)
    print(f"Wrote {FACTS_FILE.name} ({len(sections)} section(s)).")


if __name__ == "__main__":
    main()
