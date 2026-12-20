# Assignment 2 | IT support desk decisions

Individual submission · MongoDB · 15 marks · Deadline to be confirmed

**Student** Vishal Tokas   **Roll number** 075111

In this simulated quarter, Network is the first queue to review for slow replies. Middle receives the most work on an average day, while Early has the largest single-day peak. These findings support two different trials, a queue review and a scheduling test.

## Reproduce the submission

Place this folder beside `assignment1/` in the individual repository. The source is an original simulation of all tickets opened from 1 April through 30 June 2026. [Data and quality notes](DATA.md) explain generation, permission, field meanings and cleaning. Both raw and cleaned JSON arrays are included. No download or Uber data is required.

Use Python 3.12 and a running MongoDB server. Tested with MongoDB 7.0.14 and PyMongo 4.20.3. From the repository root run the following in a terminal.

```sh
cd assignment2
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# On macOS/Linux use this instead of the PowerShell line
# source .venv/bin/activate
python -m pip install -r requirements.txt
python prepare.py
python analyse.py
```

1. [prepare.py](prepare.py) regenerates the raw exports, reads them back, audits, cleans and rechecks them. It replaces the bundled data and [audit log](results/audit.json) deterministically. Skip this step to analyse the supplied clean files directly.
2. [analyse.py](analyse.py) connects locally on the default port, imports the two clean arrays with insert_many, runs counts, P1, P2 and independent checks, then prints and replaces [MongoDB results](results/mongodb.json) on success. It uses unique temporary collection names in `bdma_assignment2` and removes only those collections on exit. The account needs read, create, write and drop access there.
3. For a different local port set MONGO_PORT. For Atlas keep MONGODB_URI in a private .env file and set it in the process environment. With Python 3.12 an alternative is to install python-dotenv and run the two commands below in place of the last analysis command. Never commit credentials. The supplied .gitignore excludes environment files, the virtual environment and node_modules. Keep those exclusions at repository root too.

```sh
python -m pip install python-dotenv
python -c "from dotenv import load_dotenv; load_dotenv('.env'); import runpy; runpy.run_path('analyse.py')"
```

Expected output is 3,979 source rows, 3,976 clean tickets, 731 late replies, 71,997 work minutes and a reconciliation status of PASS. The report rounds only for display.

## P1 · Which queue should the service manager review first?

The service manager can pilot one change to first-response handling. For all tickets opened in the quarter, which sufficiently busy queue most often exceeded the desk's assumed 30-minute first-response target?

The day field selects the opening cohort. The queue code links to the queue name. responseMin measures elapsed time to the first human reply. The numerator is the number above 30 minutes. The denominator is all tickets in that queue, including replies at exactly 30 minutes. All tickets have measured responses. The threshold is a scenario target, not an industry standard.

| Queue | Tickets | Above 30 min | Late rate | Rank |
|---|---:|---:|---:|---:|
| Network | 851 | 283 | 33.25% | 1 |
| Devices | 1,132 | 233 | 20.58% | 2 |
| Access | 1,893 | 166 | 8.77% | 3 |
| Video | 100 | 49 | 49.00% | Monitor only |
| **All** | **3,976** | **731** | **18.39%** | |

**Query logic.** The first $match restricts opening dates to April 1 inclusive through July 1 exclusive. $group counts every ticket and conditionally sums breaches. Filtering out on-time tickets before grouping would destroy the denominator. $lookup and $unwind attach one validated name per grouped code. $project computes 100 × late / n. $facet separates eligible queues from smaller ones before sorting eligible rates in descending order, breaking ties by name.

**Volume rule.** At 200 tickets, changing one response classification moves the rate by at most 0.5 percentage points. This is the chosen tolerance for a pilot shortlist. At 100 tickets the change is one point. The rule limits sensitivity to individual records and gives no guarantee of statistical significance. Lowering the floor to 100 would put Video first. Raising it to 300 leaves Network first.

**Decision.** Network accounts for 283 of 731 breaches (38.7%) and exceeds Devices by 12.67 percentage points using unrounded rates. Access has more than twice Network's ticket volume but fewer breaches. Review Network handoffs and pilot a reminder for unanswered tickets at minute 20, allowing ten minutes to reply. Compare the next period's breach rate and volume with this baseline, monitoring other queues for displaced delays. Review Video's 49 breaches separately while accumulating more cases.

**Limits.** The generator varies response ranges by queue. Severity, agent availability and handoffs are unobserved. The figures cannot establish why replies were late or whether reminders will help.

## P2 · When should the workforce planner trial flexible cover?

The planner has one flexible support block. Which of three equal intake windows generated the most handling work per calendar day during the same quarter? All tickets count, regardless of response performance. The fields are day, shift and workMin. Work follows the opening window even if an agent finishes it later.

| Opening window (IST) | Tickets | Work minutes | Days | Mean min/day | Peak min/day |
|---|---:|---:|---:|---:|---:|
| Middle, 12–16 | 1,706 | 30,529 | 91 | 335.48 | 584 |
| Early, 08–12 | 1,504 | 27,291 | 91 | 299.90 | 716 |
| Late, 16–20 | 766 | 14,177 | 91 | 155.79 | 345 |

**Query logic.** After the date filter, the first $group combines tickets by day and shift and sums active minutes. The second $group counts those days, adds tickets and minutes and takes the maximum daily load. $project divides total work minutes by covered days. $sort ranks daily averages descending. A ticket-level average would measure effort per ticket and lose the effect of demand volume. All 273 day-window combinations have records. A future export with empty days would require a calendar and explicit zeroes for confirmed zero demand.

**Decision.** Middle generated 42.40% of all effort and about 35.6 more minutes per day than Early. Trial the flexible block during Middle and keep an overflow option for Early, whose busiest day generated 716 minutes. Track open work at each handover and overtime before committing to a permanent rota.

**Limits.** These are person-minutes associated with arrivals. They do not show concurrent demand or when work actually happened. The data lack staff schedules, backlog and completion timestamps. The largest peak alone cannot establish recurring pressure. One simulated quarter cannot establish seasonal demand or a headcount requirement.

## Cross-checks

| Measure | Independent count or sum from clean JSON | MongoDB check |
|---|---:|---|
| Tickets | 3,976 | Direct count, four queue counts and three shift counts each total 3,976 |
| Late replies | 731 | Filtered count equals 283 + 233 + 166 + 49 |
| Handling minutes | 71,997 | 30,529 + 27,291 + 14,177 |
| Coverage | 91 dates × 3 windows | 91 daily groups in each window |

The script also recalculates each queue's numerator, denominator, eligibility and percentage and each window's count, total, mean and peak from the clean file. A mismatch raises an error. All findings describe the simulation only.
