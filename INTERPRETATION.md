# Findings and Interpretation

**Course/NetID:** 425, agchin

This file is entirely yours — `bot.py` never reads or writes it. `FACTS.md`, the CSVs, and the charts are the computed half of this lab; this file is the judgment half. Replace every bracketed placeholder below with your actual answer. A few sentences per item is normally enough.

> **Answer-key note:** written to match the `bot.py` / `FACTS.md` build in this repository. Every figure below comes from `FACTS.md`. Where a part calls for judgment, the stated threshold is one defensible choice, not the only acceptable one: credit reasoning that states its expectation, checks for an innocent explanation, and stays within what the data can show.

## Part 2 — Logins by day of week

Yes, the pattern makes sense for a company that works Monday to Friday. Each weekday averages about 7,600–8,100 attempts per date (Monday 7,597, Tuesday 8,133, Wednesday 8,055, Thursday 7,743, Friday 8,012). Saturday drops to 1,998 and Sunday to 717. Weekdays are flat, with no Monday "forgot my password" spike, and the weekend drop is consistent with a small number of people working weekends.

The chart makes the five-to-two split obvious at a glance in a way the table doesn't: five roughly equal bars, then a cliff. The table is still needed for one subtlety the chart hides. The log runs from Sunday 5/1 to Wednesday 11/30, so Sunday through Wednesday each occur 31 times and Thursday through Saturday 30 times. Raw weekday totals are therefore slightly uneven, and an average per date is the fairer comparison.

## Part 3 — The failure-rate list

The top two entries are clearly abnormal, and both turn out to be attacks:

- **`Admin` fails 100% of the time** (1,277 of 1,277). It isn't in the employee file, so it can't be a legitimate user, and it never succeeds. That fits someone guessing passwords against a generic account name.
- **EJeanneau51 fails 82% of the time** (8,630 of 10,526). The overall rate is 19.85%, and the next user is at 57%. Part 5 explains it: 8,444 of those failures are one automated burst from North Korea on July 4. Without that burst, EJeanneau51 looks like a normal user (186 failures in 2,082 US attempts).

Below them (ABragger43 57%, LEvennett22 53%, and then a gradual slope down to 37% at rank 15), rates are high but plausibly human: same Illinois IPs, failures followed by success within seconds. Those are worth a password-reset or usability conversation, not an incident.

**Post-termination logins:** 4,595 logins (3,413 successful) came from 5 terminated employees, one day or more after their EndDate. Four left between September and November 2022 and kept logging in until the end of the log, which points to accounts not being disabled on departure. The fifth, **KMathwen54 (Kameko Mathwen), was terminated in 2013** yet logged in 3,255 times (2,289 successful) throughout May–November 2022. That's a nine-year-old account still active, and the most serious access-control failure in the case: either deprovisioning never happened, or someone else is using the credentials.

**Inactive accounts (30+ days, not terminated):** two active employees haven't logged in successfully for 30+ days as of 12/1/2022: **AFilon70** (last login 8/16, 107 days) and **EJeanneau51** (last login 10/17, 45 days). Counting any attempt instead of only successful ones flags the same two. An idle but valid account is a target, so both should be confirmed with HR (leave, departure not yet recorded, or role change) and disabled if unused. EJeanneau51 is especially notable because it's also the account attacked on July 4.

**Non-employee logins:** all 1,277 attempts from usernames not in the employee file belong to `Admin`. **None succeeded.** They came from 42 countries and none from the US, led by China (220), Canada (168), Germany (159) and the United Kingdom (96). This is a distributed password-guessing campaign against a generic account name. The control held (zero successes), but the account name shouldn't exist as a login target. The company should confirm it isn't a real account, and alert on attempts against it.

## Part 4 — Who deleted the records

Your candidate and one-sentence reasoning:

**David Sketch (DSketch54).** The 439 missing LogEntry numbers fall on exactly the 13 dates when this otherwise regular user has no records at all, and the missing records match his usual volume and time of day, so they're almost certainly his own logins, deleted.

Supporting facts (`FACTS.md` Part 4b):
- The gaps aren't random. They cluster on 13 dates in two windows: 5/28–6/7 and 8/2–8/9.
- DSketch54 logs in on 79.6% of ordinary weekdays, but on **0%** of the 11 weekday gap dates. Every other regular user still appears on about 55% of them.
- He averages 34.5 attempts per active day; the gaps average 33.8 missing records per gap date.
- His attempts fall between 11:48 and 23:59, and the gaps between 11:49 and 23:57, while the rest of the log starts at 04:11. The hour-by-hour shares match closely.

Caveat: the data shows **whose** records are missing, not **who deleted them**. Someone else with database access could have removed his records, for example to hide misuse of his account. Database audit logs and a list of who holds delete rights on the login table would settle it.

The agent's take:
- Agent's answer: DSketch54 is the most likely person. The gaps fall only on the dates he's missing, they match his normal daily volume and his normal hours, and he's active right up to and right after each window (24 attempts on 5/27, 23 on 6/8). Self-deletion to hide activity on those days is the simplest explanation. The agent recommends confirming with database audit logs and checking whether DSketch54 has administrative access, without accusing him on log data alone.
- Do you agree? Yes. The absence test is the decisive piece: the odds of an 80%-active user missing all 11 gap weekdays by chance are roughly 1 in 50 million. The volume and hour matches then show the missing records have his "shape". I also agree with keeping "whose records" separate from "who pressed delete".

## Part 5 — Holidays

Your baseline/expectation and what the bot found:

**Expectation:** if the company is closed, a holiday should look like a weekend day, far below a normal working day. **Baseline:** the average for the same weekday on non-holiday days: 8,095 for Mondays (28 days) and 8,004 for Thursdays (29 days). The weekend average (1,347 per day) is the closed-day reference.

**What the bot found:**
- **Memorial Day:** 164 attempts, 2.03% of the baseline.
- **Labor Day:** 169 attempts, 2.09%.
- **Thanksgiving:** 180 attempts, 2.25%.
- **Independence Day:** 8,533 attempts, **105.41%**. This is the exception.

So yes, three holidays had far fewer logins than expected, below even an average Sunday. July 4 looks like a normal working day only because of an attack: 8,444 failed attempts against EJeanneau51 from 100 North Korean IPs, about one per second from 04:11 to 06:31. They're the only North Korean attempts in the whole log. Without EJeanneau51, July 4 had 88 attempts, in line with the other holidays. All 88 out-of-order timestamps in the log also fall on July 4.

The agent's take:
- Agent's answer: The company was closed as stated. Three holidays sit at about 2% of normal, and July 4's apparent normality is entirely the North Korean password-guessing burst, timed for a holiday before dawn when no one would be watching. The attack failed (zero successes), but the account it targeted, EJeanneau51, went inactive after 10/17. The agent recommends confirming that account's status. It also flags that the July 4 records are out of time order, which may mean they were inserted into the log rather than written in real time.
- Do you agree? Yes. Using a same-weekday baseline rather than an all-days average matters: three of the holidays are Mondays, and comparing them with weekends would understate the drop. I'd also note that no other day in the log looks like a holiday. Every other weekday is between 91% and 111% of normal, and Juneteenth (observed), Columbus Day, Veterans Day and the day after Thanksgiving were all normal working days. So the four listed holidays are the only closures.

## Part 6 — Travel distance

Your threshold and what the bot flagged:

**Expectation:** between two consecutive logins, a person needs enough time to travel door to door. Distance is straight-line miles from latitude/longitude, which comes from IP addresses and is approximate. All times are treated as one company clock. The fastest realistic trip is the quicker of:
- **driving:** distance × 1.2 at 60 mph;
- **flying:** **4 hours of overhead** (getting to the airport, security, boarding, getting off and getting to the destination) plus 500 mph in the air.

**Two rules, US logins only:**
1. **Pair rule (infeasible trip):** a move over 100 miles made in less time than the fastest realistic trip. **0 pairs flagged.**
2. **Pattern rule (repeated long-distance switching):** a user with 5 or more moves over 1,000 miles. **67 pairs flagged, all MPiddlesden66** (Marney Piddlesden), switching between Illinois and California (about 1,782 miles).

**Total: 67 flagged pairs, 0 on the same day.** The fastest implied speed in the whole log is 219 mph, so nothing requires faster-than-airliner travel. The tightest pair had 8.12 hours against a 7.56-hour minimum trip, only 0.56 hours to spare.

The agent's take:
- Agent's answer: No single trip is physically impossible once airport logistics are counted, so a pure "impossible travel" test finds nothing. The anomaly is the pattern. MPiddlesden66 logs in from only one of two states each day and switches 67 times in seven months, 46 of them within 24 hours. Flying cross-country that often while working full days in both places isn't plausible. Two people sharing one account (one per state), or a VPN or remote-access setup alternating locations, fit better. The agent recommends asking about the employee's role and work arrangement before treating it as misuse.
- Do you agree? Yes. A naive distance ÷ time rule (e.g. over 80 mph) would flag about 43 of the same pairs, but for the wrong reason: each trip on its own is a possible red-eye flight. Separating "infeasible trip" from "implausible pattern" is the more defensible framing. The result does depend on treating times as one company clock. If times were local, the California-to-Illinois switches would be 2 hours shorter, and about 4 would become infeasible.

## Part 7 — What we found on our own

**What we looked for:**
- odd timing: hours, weekends, each user's own pattern
- location patterns: employee logins from abroad, IPs used from more than one state
- volume spikes against each user's own normal
- how failures relate to successes: streaks, retry timing

**What we found:** two accounts that **log in only at the changeover times of a three-shift, 8-hour schedule**:
- **BCraney52 (Berti Craney)** logs in only around 06:00, 14:00 and 22:00, and hits all three on 113 of 138 active days.
- **ACoskerry10 (Aldo Coskerry)** logs in only around 14:00 and 22:00, and hits both on 117 of 139 active days.

100% of their attempts fall within 30 minutes of a shift time (77% and 85% within 10 minutes), against 11.7% company-wide. Each usually makes exactly one attempt per window. They use 6 and 4 distinct hours of the day, against a median of 15. The pattern holds for all seven months (`FACTS.md` Part 7 and its chart).

BCraney52 would need to be at work from 06:00 to 22:00 every day for seven months, so the more likely explanations are:
- **a shared role account** used by whoever is on shift, or
- **a scheduled task running under a personal account.** That's less likely, because their failure rates (17% and 9%) look like people typing passwords.

Either would be a control weakness: shared credentials destroy accountability, and a service account disguised as an employee escapes access reviews.

**Checked and found nothing:**
- no employee ever logged in from outside the US, apart from the attack on EJeanneau51
- no logins before an employee's start date
- no IP address appears under more than one state
- failure rates are flat (about 19%) across hours and weekdays
- after a failure, people retry about 20 seconds later

**Worth escalating?** Yes, as a moderate finding for follow-up rather than an incident. It's specific, persistent and unexplained by anything in the data.

**One additional check:** ask HR whether Berti Craney and Aldo Coskerry are shift supervisors or hold role-based positions, and ask IT whether any scheduled jobs or shared terminals authenticate with these two usernames.
