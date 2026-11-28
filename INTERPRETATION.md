# Findings and Interpretation

**Course/NetID:** 425, agchin

This file is entirely yours — `bot.py` never reads or writes it. `FACTS.md`, the CSVs, and the charts are the computed half of this lab; this file is the judgment half. Replace every bracketed placeholder below with your actual answer. A few sentences per item is normally enough.

> **Answer-key note:** written to match the `bot.py` / `FACTS.md` build in this repository. Every figure below comes from `FACTS.md`. Where a part calls for judgment, the stated threshold is one defensible choice, not the only acceptable one: credit reasoning that states its expectation, checks for an innocent explanation, and stays within what the data can show.
>
> The "Agent's answer" entries are model answers to the exact Chat prompts in the handout (Parts 4, 5 and 6). Students paste their own agent's wording, which will differ. Grade on whether the pasted answer responds to the prompt, and whether the student's agree/disagree is a separate, reasoned judgment rather than a restatement.

## Part 2 — Logins by day of week

Yes, the pattern makes sense for a company that works Monday to Friday. Each weekday averages about 7,600–8,100 attempts per date (Monday 7,597, Tuesday 8,133, Wednesday 8,055, Thursday 7,743, Friday 8,012). Saturday drops to 1,998 and Sunday to 717. Weekdays are flat, with no Monday "forgot my password" spike, and the weekend drop is consistent with a small number of people working weekends.

The chart makes the five-to-two split obvious at a glance in a way the table doesn't: five roughly equal bars, then a cliff. The table is still needed for one subtlety the chart hides. The log runs from Sunday 5/1 to Wednesday 11/30, so Sunday through Wednesday each occur 31 times and Thursday through Saturday 30 times. Raw weekday totals are therefore slightly uneven, and an average per date is the fairer comparison.

## Part 3 — The failure-rate list

The top two entries are clearly abnormal, and both turn out to be attacks:

- **`Admin` fails 100% of the time** (1,277 of 1,277). It isn't in the employee file, so it can't be a legitimate user, and it never succeeds. That fits someone guessing passwords against a generic account name.
- **EJeanneau51 fails 82% of the time** (8,630 of 10,526). The overall rate is 19.85%, and the next user is at 57%. A real employee failing four times out of five is far outside normal, which suggests someone other than the employee was trying the account. Part 5 later confirms it: 8,444 of those failures are one automated burst from North Korea on July 4.

Below them, rates slope gradually from 57% (ABragger43) to 37% at rank 15, with no further jump. The top two stand apart from everyone else, which the chart makes obvious.

*(For the three items below, the handout asks for a plain description only. Recommendations aren't expected and shouldn't be required.)*

**Post-termination logins:** 4,595 logins (3,413 successful, 1,182 failed) came from 5 terminated employees, one day or more after their EndDate. Four were terminated between September and November 2022 and kept logging in until the end of the log. The fifth, KMathwen54 (Kameko Mathwen), was terminated in 2013 but logged in 3,255 times (2,289 successful) between May and November 2022.

**Inactive accounts (30+ days, not terminated):** two active employees haven't logged in successfully for 30 or more days as of 12/1/2022: AFilon70 (last login 2022-08-16, 107 days) and EJeanneau51 (last login 2022-10-17, 45 days). Counting any attempt instead of only successful ones gives the same two.

**Non-employee logins:** 1,277 attempts don't match any username in the employee file, all from the username `Admin`. None succeeded and all 1,277 failed. The failures came from 42 countries and none from the US, led by China (220), Canada (168), Germany (159) and the United Kingdom (96).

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
- Agent's answer (to: *"Write a two-sentence justification a reasonably skeptical audit manager would accept, and one additional test you'd run before concluding anything"*): "All 439 missing log entries fall on 13 dates when DSketch54, who otherwise logs in on about 80% of weekdays, has no surviving records at all, and the gaps match his normal volume (34.5 attempts per active day against 33.8 missing per gap date) and his normal 11:48–23:59 login hours, so the deleted records are almost certainly his. That points to him as the most likely person to have removed them, though the log itself shows whose records are missing, not who deleted them. Additional test: pull the database audit trail, or the list of accounts with delete rights on the login table, and confirm whether DSketch54's credentials performed the deletions."
- Do you agree? Yes. The absence test is the decisive evidence: the chance of an 80%-active user missing all 11 gap weekdays at random is roughly 1 in 50 million, and the volume and hour matches show the missing records look like his. I also agree with the agent's caution: the log can't show who pressed delete, so the audit-trail test is the right next step before naming anyone in a finding.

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
- Agent's answer (to: *"Which holiday doesn't match that expectation, and what would you investigate to find out why?"*, with `holiday_summary.csv` attached): "Independence Day doesn't match: it had 8,533 attempts, 105% of a normal Monday, while the other three holidays were about 2% of normal. The summary already points to why: 8,444 of those attempts came from outside the US, 8,458 failed, and only 88 remain once one user's burst is removed. I would investigate which account was targeted and whether any attempt succeeded, the source countries and IP addresses, the time window and speed of the attempts, whether the targeted account shows anything unusual afterwards, and why that day's records are out of time order (88 out-of-order timestamps)." *(Follow-up, per the handout: the per-user and per-country breakdown is already in `FACTS.md` Part 5. It identifies EJeanneau51, 8,444 failed attempts from 100 North Korean IPs between 04:11 and 06:31, and no successes.)*
- Do you agree? Yes. July 4 is the only holiday that breaks the pattern, and the breakdown confirms it was an automated password-guessing attack on one account, not employees working. Without it, July 4 looks like the other holidays. I'd add two points. The same-weekday baseline matters, because three of the holidays are Mondays. And no other day in the log looks like a holiday: every other weekday is between 91% and 111% of normal, so the four listed holidays are the only closures.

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
- Agent's answer (to: *"What pattern would make a flagged pair worth investigating versus explainable (e.g., travel, VPN, imprecise location data)? Pick three flagged pairs and make a call on each"*, with `distance_flags.csv` attached): "A pair is worth investigating when the time between logins is too short for door-to-door travel, when the move comes with other warning signs (a new IP address, failures, an unusual hour), or when the same long move keeps repeating far more often than real travel would. It's explainable when there was ample time for a trip, when the move is a one-off, or when the locations are near enough that imprecise IP-based location could explain them. Every flagged pair here belongs to one user, MPiddlesden66, alternating between the same Illinois and California locations, so the real question is the pattern, not any single trip.
  1. **LogEntry 5,324,631 → 5,324,938** (Illinois 2022-06-16 23:46 → California 06-17 07:53; 1,782 mi in 8.12 h against a 7.56 h minimum): **investigate.** Barely feasible, only with a red-eye straight from a late-night login to a morning login at the other end, and it's the tightest pair in the file.
  2. **LogEntry 6,065,132 → 6,067,111** (Illinois 2022-10-17 16:13 → California 10-18 08:00; 15.8 h): **explainable on its own** as an evening flight, but it's one of 46 switches made within 24 hours. As part of that pattern, it's worth asking about.
  3. **LogEntry 5,913,796 → 5,939,274** (California 2022-09-22 09:55 → Illinois 09-27 07:58; 118 h): **explainable.** Five days is plenty of time for a trip, and nothing about this pair alone stands out.

  Overall: one person really flying coast to coast dozens of times in seven months, while logging in through full working days at both ends, is unlikely. A shared account (one user in each state) or a remote-access or VPN arrangement fits better. Ask about the employee's role and work arrangement before treating it as misuse."
- Do you agree? Yes. Each trip on its own is feasible once airport time is counted, which is why our pair rule flagged nothing; the anomaly is the repetition. That's also why a simple distance ÷ time cutoff (e.g. over 80 mph) would flag many of the same pairs for the wrong reason. I'd add one caveat: the result depends on treating times as one company clock. If times were local, the California-to-Illinois switches would be 2 hours shorter, and about 4 would become infeasible.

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

### Grading guide — other acceptable Part 7 findings

Part 7 has no single right answer. **Any finding earns full credit if it meets all of these:**

1. **It's new:** not a restatement of Parts 2–6. A new angle on a known event is fine if it adds information, e.g. confirming an attack from timestamps alone.
2. **It's backed by data:** the student says what they computed and gives the numbers, ideally reproducibly (in `bot.py` / `FACTS.md`).
3. **It states what normal looks like:** the finding is compared with a baseline (company-wide, or the user's own history), not just called "high" or "odd".
4. **It considers an innocent explanation** before calling anything suspicious, and doesn't accuse anyone beyond what the log can show.
5. **It reaches a judgment and a next step:** escalate or not, and one additional check that would resolve it.
6. **It's reproducible:** added to `bot.py` as a function, with its numbers in `FACTS.md` and **one chart** supporting the finding. If nothing was found, the chart instead shows what "normal" looks like for whatever was checked, so a reader can see the comparison.

An honest "we looked at X, Y and Z and found nothing unusual" also meets the requirements if the checks are real and described, and it still needs the bot function and the "normal" chart. A finding that turns out to be a false lead also earns credit if the student explains how they resolved it.

Findings verified against this data, any of which would be acceptable (figures checked against `data/` while building this key):

| Finding | Key facts | What a strong answer says |
|---|---|---|
| **Logins at shift-change times** (the answer above) | BCraney52 and ACoskerry10 have 100% of attempts within 30 min of 06:00/14:00/22:00, against 11.7% company-wide | Possible shared role account or scheduled job; check with HR and IT |
| **"Denver" used as a State value** | 143 rows have State = "Denver" instead of "Colorado": PExcell8 98, AFilon70 45 | A data-quality issue, not fraud; an audit should ask whether the log's own fields can be trusted |
| **Timing as a bot signature** | EJeanneau51 has 80.2% of consecutive attempts ≤2 seconds apart; the highest real employee is 0.73% (GWhitelock12); `Admin` is 0% | Confirms both attacks from timestamps alone. One is "fast and loud", the other "slow and low", so automated doesn't always mean fast |
| **Foreign IP footprint** | 430 of the file's 838 distinct IPs are outside the US, all belonging to `Admin` (330 IPs, about 4 attempts each) and EJeanneau51 (100 IPs, about 84 each); no foreign IP is shared between them or ever appears as a US address | A large IP count reflects attackers rotating addresses, not a large business footprint |
| **DElson29 volume spikes** | 8,311 attempts over 150 days (mean 55.4/day), peaking at 215 on 7/13; always Illinois, 17 IPs | Genuinely ambiguous: busy day, scheduled job or delegated use. Names the data that would resolve it (job role) |
| **Blank-start-date employees never log in** | The 3 employees with a blank StartDate (NNemrow20, ALewis1, DLunt07) are exactly the 3 active employees who never appear in the log | Incomplete HR records, not an access red flag |
| **Most failures are quickly corrected typos** | 77% of failure streaks are a single failure; retries come about 20 seconds after a failure, against about 25 minutes between successes | A baseline that shows ordinary failures aren't suspicious; an unresolved streak by an active employee would be |
| **Flat, high failure rate** | 19.85% overall, flat across hours and weekdays once attacks are excluded | Possible password-policy or usability issue; notes the rate is unusually uniform |
| **No successful foreign logins** | Every non-US attempt is a failure by `Admin` or EJeanneau51 | A baseline and a monitoring rule: any successful non-US login should trigger review |
| **Kansas round trips** | Several employees (e.g. DGrose49) repeatedly move about 492 miles while State stays "Kansas" | Only a true distance calculation catches this; probably two offices or IP-location noise |

**Weaker answers** (partial credit unless taken a step further):
- **IPs shared by many users** (up to 274). This looks alarming, but every shared IP is Illinois-only, consistent with office or ISP addressing. Full credit if the student checks geography and resolves it.
- **Weekend-heavy users** (top about 14% against a 6.2% median). The signal is real but small, and is best reported as "noticed, not material".

> **Note on the instructor notes (Finding 7):** the notes say every one of the 430 foreign IPs is "used exactly once". That doesn't match the data: only 24 are used once. The figures in the table above are the corrected version.
