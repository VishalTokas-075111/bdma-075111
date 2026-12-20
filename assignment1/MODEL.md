# Document model and data dictionary

The pickup desk reads an entire basket by order ID. The shop also needs to compare sales by product and customer segment. These access patterns determine which fields belong together.

| Entity | One document represents | Key and relationship | Design reason |
|---|---|---|---|
| customers | One purchasing account | customers._id ← orders.customer, one account to zero or many orders | A shared account stores its segment once. Each order must match one account. |
| orders | One placed basket, including cancelled baskets | orders._id owns 1–4 items | A small bounded array can be read with the order. Each line belongs only to this order. |
| products | One catalogue entry | products._id ← orders.items.sku, one product to zero or many lines | Shared names and list prices can be retrieved from one place. Each line must match one product. |
| items | One embedded product line | Order ID and SKU together identify a line | A repeated product increases quantity. The sale price stays with the line so a catalogue change cannot alter the historical amount. |

Orders and products have a many-to-many relationship through the embedded lines. MongoDB enforces uniqueness of each collection's _id. The scripts separately check SKU uniqueness inside a basket and both cross-collection links. Segment and name reflect the current master records. Tracking later changes to these attributes would require history.

## Linked example from the clean files

The following three JSON objects belong to customers, products and orders respectively.

```json
{"_id":"C019","segment":"Student"}
```

```json
{"_id":"P03","name":"Graph pad","listPrice":40}
```

```json
{
  "_id":"O0001",
  "customer":"C019",
  "ordered":"2026-04-01",
  "status":"Collected",
  "items":[{"sku":"P03","qty":5,"price":38}],
  "total":190
}
```

The student collected five graph pads. The promotional price was ₹38 per pad, giving 5 × ₹38 = ₹190. Using the list price would overstate the sale by ₹10.

## Field definitions

Types below describe MongoDB storage. Every field is required. A missing or null field means unknown information in the export and never means zero. Monetary amounts are whole Indian rupees (INR). IDs use uppercase letters followed by fixed-width decimal digits.

| Collection and field | Meaning | BSON type | Unit or allowed values | Missing or null valid? |
|---|---|---|---|---|
| customers._id | Account identifier | string | C + 3 digits, C001–C060 generated | No |
| customers.segment | Purchasing group | string | Student, Staff, Club | No |
| products._id | Stock keeping unit (SKU) | string | P + 2 digits, P01–P08 generated | No |
| products.name | Product description | string | Notebook, Gel pen, Graph pad, Folder, Pencil, Marker, Sketchbook, Glue stick | No |
| products.listPrice | Regular unit price | int32 | INR per unit, respectively 65, 15, 40, 30, 8, 35, 120 for the names above | No |
| orders._id | Order number assigned at placement | string | O + 4 digits, O0001–O0360 generated, gaps after quarantine | No |
| orders.customer | Buyer link | string | Existing customers._id | No |
| orders.ordered | Day of placement | date | 1–30 April 2026 inclusive, ISO YYYY-MM-DD in JSON, stored at UTC midnight as a calendar label | No |
| orders.status | State at month end | string | Collected means picked up, Ready means awaiting collection, Cancelled means withdrawn | No |
| orders.items | Basket contents | array of documents | 1–4 lines, distinct SKUs | No |
| orders.items[].sku | Product link | string | Existing products._id | No |
| orders.items[].qty | Number ordered | int32 | 1–50 units per line, review above 10 | No |
| orders.items[].price | Agreed unit price after discount | int32 | 1–500 INR per unit | No |
| orders.total | Basket value even when cancelled | int32 | 1–100,000 INR, must equal sum of qty × price | No |

The standard generator uses a narrower range than the shop's acceptance limits. The upper total bound follows from four lines of 50 units at ₹500 each. The date label does not record a time of purchase.
