# Data source, model and quality evidence

## Scope and permission

The data are synthetic and were generated for this assignment with Python's random.Random(427). No customer records, course examples or third-party datasets were imported. Permission is granted to copy, modify and redistribute the generated data, including the raw and clean exports. No external data licence or account is required.

One ticket represents one request opened at a fictional IT help desk during staffed hours in India. All requests are observed through first reply and completion, including those opened on June 30. The 91 opening dates include weekends. The queue master is fixed throughout the quarter.

## Generation rules

For each date in chronological order, Early, Middle and Late start with 16, 22 and 10 arrivals respectively. Add a uniform integer from −4 through 4 to each base. Halve weekend counts, rounding down. Add 16 to Monday Early. Draw a queue per ticket using the weights below. Draw whole minutes uniformly and independently within the queue's ranges. With probability 1/200 add 90 active minutes to model extended troubleshooting. Assign sequential IDs in generation order.

| Code | Name | Weight | First reply (min) | Base work (min) |
|---|---|---:|---:|---:|
| A | Access | 46% | 1–33 | 5–20 |
| D | Devices | 30% | 1–37 | 5–45 |
| N | Network | 22% | 1–45 | 5–35 |
| V | Video | 2% | 1–55 | 5–30 |

These choices intentionally create differences in volume, case mix and delay. The exercise tests whether queries recover those patterns. It cannot establish actual support performance.

## Model and field dictionary

| Parent | Relationship | Child | Integrity rule |
|---|---|---|---|
| queues._id | One to many | tickets.queue | Every ticket maps to one master row |

The queue master stores reusable names once. The ticket stores its own date, opening window and two measurements together because each belongs to one request and is read with it. No child arrays are embedded. Grouping before joining reduces the name lookup to four codes. A stable queue master makes this appropriate for the quarter. Historical renaming would require dated versions.

| Field | Clean JSON → MongoDB | Meaning and allowed values |
|---|---|---|
| queues._id | string → string | Unique code A, D, N or V |
| queues.name | string → string | Exact corresponding name in the generation table |
| tickets._id | string → string | Unique request number T followed by five digits |
| tickets.day | ISO date string → BSON Date | Opening date from 2026-04-01 to 2026-06-30. UTC midnight encodes the Indian calendar label, not the actual opening instant |
| tickets.shift | string → string | IST opening window Early [08,12), Middle [12,16), Late [16,20) in hours |
| tickets.queue | string → string | Assigned master code at intake |
| tickets.responseMin | integer → int32 | Elapsed minutes from opening to first human reply, 1–55 |
| tickets.workMin | integer → int32 | Total active handling person-minutes, 5–45 or 95–135 under the generator |

Every field is required. Missing, empty or null values are invalid. No currency, monetary totals or status categories occur. Waiting time and active work are different measures and need not be ordered or added together.

Example of linked clean documents, with the date shown before import

```json
{
  "queues": {"_id":"D","name":"Devices"},
  "tickets": {"_id":"T00001","day":"2026-04-01","shift":"Early","queue":"D","responseMin":32,"workMin":28}
}
```

## Cleaning evidence

[Raw tickets](raw/tickets.json) and [master](raw/queues.json) preserve the simulated export. To make preparation reproducible, the generator deliberately pads and lowercases shifts starting at row 1 every 113 rows, serializes work minutes as strings starting at row 2 every 151 rows and appends copies of rows 8, 128 and 401. These are controlled test cases. [Clean tickets](clean/tickets.json) and the [unchanged master](clean/queues.json) are the analysis inputs.

| Check | Raw | Clean | Action or interpretation |
|---|---:|---:|---|
| Ticket rows | 3,979 | 3,976 | Retain one per request |
| Extra rows on ticket ID | 3 | 0 | Compare contents and remove only identical repeats. Conflicts stop processing |
| Noncanonical window labels | 36 | 0 | Strip spaces and restore title case |
| Incorrect field types | 27 | 0 | Convert digit strings to integer minutes |
| Missing, null or empty fields | 0 | 0 | No imputation |
| Unexpected fields | 0 | 0 | No schema changes |
| Malformed ticket ID | 0 | 0 | Check prefix and five digits |
| Invalid dates | 0 | 0 | Check membership in the 91 valid dates |
| Master discrepancies | 0 | 0 | Compare all four unique codes and names with expected pairs |
| Unmatched queue references | 0 | 0 | Keep all linked records |
| Outside queue-specific ranges | 0 | 0 | Check response and effort against generation limits |
| Work above 90 minutes | 17 | 17 | Retain and list individually for review |

The [audit](results/audit.json) gives both passes and one-based source positions for each edit. The 63 conversions preserve all requests. Only three appended copies leave the file. The longest case took 128 minutes. All 17 long cases are consistent with the extended-work rule after subtracting 90 minutes. They represent real effort within the simulation, so removing them would understate workload. The second pass blocks analysis preparation on residual errors. The [analysis](README.md) checks total coverage and each business result against the cleaned source.
