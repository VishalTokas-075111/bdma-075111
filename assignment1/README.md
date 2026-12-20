# Assignment 1 · MongoDB Basics & Data Preparation

**Individual work · 15 marks · Campus stationery shop · April 2026**

A campus shop needs a list of orders waiting for pickup and a breakdown of what customers actually collected. An order can contain several products. Counting each line as an order would inflate the number of purchases, so the two summaries use different levels of detail.

The synthetic shop has **355 valid orders**. Customers collected **2,359 units worth ₹98,044** in 319 orders. Three orders await pickup. The remaining 33 were cancelled.

## Reproduce the submission

Use Python 3.12, pip and a running MongoDB Community server. Tested with MongoDB 7.0.14 and PyMongo 4.20.3. Start in the repository root. A local instance listening on the default port 27017 needs no configuration. If the server is installed without a running service, run the following in a separate terminal and leave it open.

```sh
mkdir shop-db
mongod --dbpath shop-db --bind_ip 127.0.0.1
```

Run the following commands in order. On Windows use `py -3.12` for the first Python command and `.venv\Scripts\Activate.ps1` for activation in PowerShell.

```sh
cd assignment1
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python prepare.py
python mongo.py
```

For a remote instance, set the variable `MONGODB_URI` privately in `assignment1/.env` before running the last command. Keep credentials out of Git. The root ignore file covers local settings, dependencies and local database files.

1. [prepare.py](prepare.py) generates the [raw export](raw/), checks it, repairs or quarantines rows and repeats the same checks. It writes [clean JSON arrays](clean/) only after all blocking checks pass. It replaces the generated files on each run. The supplied clean files also allow a direct start with the database step.
2. [mongo.py](mongo.py) contains the runnable MongoDB commands in Python. It converts dates, creates the three collections in `bdma_stationery_april26` with `create_collection`, calls `insert_many` on empty collections and checks every stored document against the input. Use a dedicated database with read, write, collection and index creation privileges. Identical data can be reused. Conflicting data stops the run without dropping collections.
3. The script creates indexes for status with order date and for customer ID. It validates references, BSON dates and totals on the server, then runs Q1 through Q6, prints the results and saves [mongodb.json](results/mongodb.json). Empty validation arrays mean no failures. The final checks compare both aggregations with Python sums from the clean file.

## Source and preparation

All records are synthetic. The dataset was created for this exercise and can be shared and reused for coursework. There are no external records, customer names, restricted sources or real transactions. All dates describe the shop's local calendar day. The snapshot is taken at the end of 30 April 2026.

- The generator uses Python's Random with seed 209. It assigns 42 student, 12 staff and 6 club accounts in ID order and defines eight fixed products. Each order chooses one account uniformly.
- It creates 12 numbered orders per day for 30 days. Each basket contains one to four distinct products sampled without replacement. Quantities are one to five per line. The first seven days have a ₹2 discount per unit. Later orders use the list price. The total is the sum of quantity times recorded unit price, without additional fees or taxes.
- Through 28 April, the status weights for Collected, Ready and Cancelled are 9, 0 and 1. On the last two days they are 8, 1 and 1. A specified bulk order replaces O0120 with a collected purchase of 40 notebooks by club C060.
- The generator deliberately simulates export problems in O0002 through O0012 and appends a second copy of O0001. The [cleaning log](CLEANING.md) reports measured check results and identifies rows with no safe repair. The cleaner uses the exported fields and does not reconstruct lost values from the random seed.

See the [document model, sample documents and data dictionary](MODEL.md) for the meaning of each field and the relationship design.

## Queries and observed output

| ID | Question and MongoDB operation | Result and interpretation |
|---|---|---|
| Q1 | How many documents and orders by status? Use count_documents with empty and status filters. | 60 customers, 8 products, 355 orders. The 319 collected, 3 ready and 33 cancelled orders account for every order. |
| Q2 | Which orders await pickup? Filter Ready, project ID, customer, date and total, then sort by oldest date and ID. | O0337 for C057 on 29 April (₹480), then O0351 for C060 (₹340) and O0357 for C005 (₹380) on 30 April. The ₹1,200 is pending. |
| Q3 | Which five collected orders of at least ₹500 had the highest totals during 1–7 April? Use a half-open date range ending before 8 April, descending total and ascending ID for ties. | O0055 ₹837, O0079 ₹816, O0005 ₹695, O0021 ₹644 and O0078 ₹626. This is a ranked subset of the promotional week. |
| Q4 | How many collected orders contain at least three notebooks? Use $elemMatch so SKU and quantity apply to the same line. | 60 orders qualify. A single notebook alongside five pens would fail this condition. |
| Q5 | How much collected value came from each customer segment? Use $lookup on customer, unwind the single match and group once per order. | Students contributed ₹70,131 across 234 orders, staff ₹18,401 across 59 and clubs ₹9,512 across 26. |
| Q6 | Which products sold the most units? Unwind items, join products by SKU, group by SKU and sort by quantity. | Notebooks led with 339 units. Sketchbooks had the highest sales value at ₹33,016 despite selling 276 units. The full eight-product result is in the output file. |

Q5 adds each order total once. Q6 adds the value of each line because the parent total repeats after unwinding. Both methods give **₹98,044**. Adding ₹1,200 ready and ₹12,247 cancelled gives ₹111,491 across all statuses. Only collected orders count as sales in this exercise.

## Fitness and limitations

All 60 accounts and all eight products occur in the clean data. The records support pickup lists, order counts, segment comparisons and product summaries. The 40-unit club purchase changes the ranking. Without it, notebooks fall to 299 units and pencils lead with 318. The published results retain the valid sale. For routine restocking, review bulk requests separately before assuming the notebook lead will continue.

The five quarantined orders all came from the first day's batch. The promotional week therefore has less coverage. Fixed daily volume, synthetic status weights and one month of observations cannot establish real demand, seasonal trends or the effect of the discount. There are no payment, return, cost or inventory records, so collected value is a sales proxy and cannot establish profit or cash received.
