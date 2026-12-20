# Cleaning and validation log

Run `python prepare.py` to recreate [the check counts and affected IDs](results/checks.json), [the row-level decisions](results/actions.json) and [the five quarantined orders](results/quarantine.json). The raw files remain separate from the clean versions. Checks run before and after the transformations using the same audit function.

## Findings

Counts refer to affected parent documents per check, except duplicate counts which measure excess rows. A document can fail several checks. Only parseable dates are tested for the month, only present links are tested for orphans and only integer inputs are used in the arithmetic comparison.

| Check | Before | After | Action or finding |
|---|---:|---:|---|
| Extra rows by business ID | 1 | 0 | Row 361 exactly matched O0001. Keep the first row. Conflicting duplicates stop processing. |
| ID format | 0 | 0 | All primary keys matched their entity prefix and digit width. |
| Missing or null required values | 2 | 0 | Quarantine O0007 with no buyer. Recover the null total on O0012 from complete lines. |
| Incorrect field type | 1 | 0 | Convert the digit string on O0002 to an integer quantity of 2. |
| Invalid customer segment | 0 | 0 | All segments recognised. |
| Invalid catalogue name or list price | 0 | 0 | Every name and price pair matched the catalogue. |
| Status outside allowed spelling | 2 | 0 | Trim and capitalise O0003 to Collected. Map Canceled on O0004 to Cancelled. |
| Nonstandard or impossible day | 2 | 0 | Parse 01/04/2026 on O0005 as 1 April using the export convention. Quarantine O0006 because 31 April is impossible. |
| Parseable day outside April | 0 | 0 | None outside the reporting period. |
| Unknown customer | 1 | 0 | Quarantine O0008 because C999 has no account. |
| Unknown product | 1 | 0 | Quarantine all of O0009 because P99 has no match. Removing just one line would change the basket. |
| Basket outside 1–4 lines | 0 | 0 | Every basket had a permitted size. |
| Duplicate SKU inside one order | 0 | 0 | No repeated SKU. |
| Quantity outside 1–50 | 1 | 0 | Quarantine O0010. A zero quantity gives no reliable evidence of how many units were requested. |
| Unit price outside ₹1–500 | 0 | 0 | No invalid numeric price. |
| Numeric total outside ₹1–100,000 | 0 | 0 | All supplied numeric totals were in range. |
| Total disagrees with lines | 2 | 0 | O0010 also failed quantity validation. For O0011 the lines are valid, so replace ₹127 with ₹112. |
| Arithmetic could not be checked | 2 | 0 | Recheck O0002 after conversion. Fill O0012 with ₹508 from its lines and recheck. |
| Line over 10 units, review only | 1 | 1 | O0120 is the specified club order on 10 April. C060 and P01 exist, and 40 × ₹65 = ₹2,600. The quantity is within 50. Keep it. |

## Reconciliation

| Record type | Raw | Clean | Explanation |
|---|---:|---:|---|
| Customers | 60 | 60 | Unchanged |
| Products | 8 | 8 | Unchanged |
| Orders | 361 | 355 | Remove one duplicate and quarantine five distinct orders |
| Embedded lines | 908 | 898 | One duplicate line and nine quarantined lines |

Six orders were repaired in place. The 355 retained orders comprise 349 without field changes and six repaired orders. The reviewed club order is one of the 349.

The raw numeric total is ₹113,163 across 360 non-null totals. Subtract ₹190 for the repeated order and ₹1,975 for quarantined orders. Subtract the ₹15 overstatement and add the recovered ₹508. The result is **₹111,491** for all 355 orders. The missing amount was excluded from the initial sum and explicitly restored.

## Database checks

The import compares each collection to the converted source in ID order. MongoDB then checks for unmatched accounts and products using left joins, verifies BSON dates and recomputes order totals after expanding the lines. All four failure lists in [the captured run](results/mongodb.json) are empty. The independent collected-order and product totals agree. The checks cover this export at import time. Future writes require the checks to be run again.
