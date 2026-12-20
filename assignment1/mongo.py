"""Load a dedicated database, check it and execute Q1-Q6 in order."""
from datetime import datetime
import json
import os
from dotenv import load_dotenv
from pymongo import MongoClient
from prepare import ROOT, audit, CHECKS, save, amount

load_dotenv(ROOT / '.env')
source = {k: json.loads((ROOT/'clean'/f'{k}.json').read_text())
          for k in ('customers','products','orders')}
checks = audit(source)
if any(checks[k] for k in CHECKS[:-1]):
    raise ValueError('Clean data failed validation. Run prepare.py again.')
for order in source['orders']:
    order['ordered'] = datetime.fromisoformat(order['ordered'])

client = MongoClient(os.getenv('MONGODB_URI') or None, serverSelectionTimeoutMS=10000)
db = client['bdma_stationery_april26']
existing = db.list_collection_names()
for name, rows in source.items():
    if name not in existing:
        db.create_collection(name)
    collection = db[name]
    if collection.count_documents({}) == 0:
        collection.insert_many(rows)
    # Reuse an identical import. Never overwrite conflicting data.
    if list(collection.find().sort('_id',1)) != rows:
        raise RuntimeError(f'{name} differs from the ordered export. Use a fresh database.')
orders = db.orders
orders.create_index([('status',1),('ordered',1)])
orders.create_index('customer')

def join(name, field):
    return {'$lookup': {'from':name, 'localField':field,
                        'foreignField':'_id', 'as':'matched'}}

def failed(stages):
    return [d['_id'] for d in orders.aggregate(stages + [{'$project':{'_id':1}}])]

line_value = {'$multiply':['$items.qty','$items.price']}
bad = {
    'customerOrphans':failed([join('customers','customer'),{'$match':{'matched':[]}}]),
    'skuOrphans':failed([{'$unwind':'$items'},join('products','items.sku'),
                         {'$match':{'matched':[]}}]),
    'wrongDateType':failed([{'$match':{'ordered':{'$not':{'$type':'date'}}}}]),
    'wrongTotals':failed([{'$unwind':'$items'},
        {'$group':{'_id':'$_id','stored':{'$first':'$total'},'calc':{'$sum':line_value}}},
        {'$match':{'$expr':{'$ne':['$stored','$calc']}}}])
}
if any(bad.values()):
    raise ValueError(bad)
out = {'validation':bad}
# Q1. Collection counts and order status counts.
out['Q1'] = {k:db[k].count_documents({}) for k in source}
for status in ['Collected','Ready','Cancelled']:
    out['Q1'][status] = orders.count_documents({'status':status})

# Q2. Pending pickup list with only the fields needed at the counter.
out['Q2'] = list(orders.find({'status':'Ready'}, {'customer':1,'ordered':1,'total':1})
                 .sort([('ordered',1),('_id',1)]))
for row in out['Q2']:
    row['ordered'] = row['ordered'].date().isoformat()

# Q3. Top five collected orders worth at least INR 500 in the first week.
week = {'status':'Collected','total':{'$gte':500},
        'ordered':{'$gte':datetime(2026,4,1),'$lt':datetime(2026,4,8)}}
out['Q3'] = list(orders.find(week,{'total':1}).sort([('total',-1),('_id',1)]).limit(5))

# Q4. Count baskets containing at least three notebooks on the same line.
sold = {'$match':{'status':'Collected'}}
out['Q4'] = orders.count_documents({'status':'Collected',
            'items':{'$elemMatch':{'sku':'P01','qty':{'$gte':3}}}})

# Q5. One order contributes once to its buyer segment.
out['Q5'] = list(orders.aggregate([sold, join('customers','customer'),{'$unwind':'$matched'},
    {'$group':{'_id':'$matched.segment','orders':{'$sum':1},'INR':{'$sum':'$total'}}},
    {'$sort':{'INR':-1,'_id':1}}]))

# Q6. Expand the basket and use the historical price of each line.
out['Q6'] = list(orders.aggregate([sold,{'$unwind':'$items'},join('products','items.sku'),
    {'$unwind':'$matched'},
    {'$group':{'_id':'$items.sku','name':{'$first':'$matched.name'},
               'units':{'$sum':'$items.qty'},'INR':{'$sum':line_value}}},
    {'$sort':{'units':-1,'_id':1}}]))

# Independent reconciliation with the input files.
sales = [o for o in source['orders'] if o['status']=='Collected']
revenue = sum(amount(o) for o in sales)
units = sum(i['qty'] for o in sales for i in o['items'])
assert len(sales)==sum(r['orders'] for r in out['Q5'])
assert revenue==sum(r['INR'] for r in out['Q5'])==sum(r['INR'] for r in out['Q6'])
assert units==sum(r['units'] for r in out['Q6'])
assert out['Q4']==sum(any(i['sku']=='P01' and i['qty']>=3 for i in o['items']) for o in sales)
out['reconciled'] = dict(collectedINR=revenue,units=units,
                         allStatusINR=sum(o['total'] for o in source['orders']))
save('results/mongodb.json',out)
print(json.dumps(out,indent=2))
client.close()
