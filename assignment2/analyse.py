"""Run from assignment2/. Each run uses fresh collections and removes them on exit."""
from datetime import datetime
from pathlib import Path
from uuid import uuid4
import os, json
from pymongo import MongoClient

def read(name):
    return json.loads(Path('clean/'+name+'.json').read_text())

source, master = read('tickets'), read('queues')
client = (MongoClient(os.environ['MONGODB_URI']) if os.getenv('MONGODB_URI')
          else MongoClient(port=int(os.getenv('MONGO_PORT','27017'))))
db = client.bdma_assignment2
tag = uuid4().hex
tickets, queues = db['tickets_'+tag], db['queues_'+tag]
scope = {'day':{'$gte':datetime(2026,4,1),'$lt':datetime(2026,7,1)}}
floor = 200
p1 = [
    {'$match':scope},
    {'$group':{'_id':'$queue','n':{'$sum':1},
               'late':{'$sum':{'$cond':[{'$gt':['$responseMin',30]},1,0]}}}},
    {'$lookup':{'from':queues.name,'localField':'_id','foreignField':'_id','as':'q'}},
    {'$unwind':'$q'},
    {'$project':{'_id':0,'queue':'$q.name','n':1,'late':1,
                 'pct':{'$multiply':[100,{'$divide':['$late','$n']}]}}},
    {'$facet':{
        'ranked':[{'$match':{'n':{'$gte':floor}}},{'$sort':{'pct':-1,'queue':1}}],
        'small':[{'$match':{'n':{'$lt':floor}}},{'$sort':{'queue':1}}]}}
]
p2 = [
    {'$match':scope},
    {'$group':{'_id':{'day':'$day','shift':'$shift'},'n':{'$sum':1},
               'minutes':{'$sum':'$workMin'}}},
    {'$group':{'_id':'$_id.shift','days':{'$sum':1},'n':{'$sum':'$n'},
               'minutes':{'$sum':'$minutes'},'peak':{'$max':'$minutes'}}},
    {'$project':{'_id':0,'shift':'$_id','days':1,'n':1,'minutes':1,'peak':1,
                 'dailyMin':{'$divide':['$minutes','$days']}}},
    {'$sort':{'dailyMin':-1,'shift':1}}
]

def check(condition, message):
    if not condition:
        raise ValueError(message)

def run():
    queues.insert_many([dict(q) for q in master])
    tickets.insert_many([dict(r,day=datetime.fromisoformat(r['day'])) for r in source])
    total = tickets.count_documents(scope)
    late = tickets.count_documents({**scope,'responseMin':{'$gt':30}})
    minutes = sum(r['workMin'] for r in source)
    a, = tickets.aggregate(p1)
    b = list(tickets.aggregate(p2))
    # Recompute directly from the cleaned JSON without MongoDB expressions.
    allq = a['ranked'] + a['small']
    check(total == len(source) == sum(q['n'] for q in allq) == sum(s['n'] for s in b),'volume')
    check(late == sum(q['late'] for q in allq) == sum(r['responseMin']>30 for r in source),'late')
    check(minutes == sum(s['minutes'] for s in b),'minutes')
    for m in master:
        subset = [r for r in source if r['queue']==m['_id']]
        n = len(subset)
        k = sum(r['responseMin']>30 for r in subset)
        q, = [x for x in a['ranked' if n>=floor else 'small'] if x['queue']==m['name']]
        check((n,k)==(q['n'],q['late']) and abs(q['pct']-100*k/n)<1e-9,m['name'])
    days = set(r['day'] for r in source)
    check(len(days)==91 and len(b)==3,'coverage')
    for shift in ['Early','Middle','Late']:
        s, = [x for x in b if x['shift']==shift]
        rows = [r for r in source if r['shift']==shift]
        daily = [sum(r['workMin'] for r in rows if r['day']==d) for d in days]
        check(min(daily)>0 and (len(rows),len(days),sum(daily),max(daily),sum(daily)/91)
              == (s['n'],s['days'],s['minutes'],s['peak'],s['dailyMin']),shift)
    result = dict(tickets=total,late=late,workMin=minutes,P1=a,P2=b,reconciliation='PASS')
    output = json.dumps(result,indent=2,sort_keys=True)+'\n'
    Path('results/mongodb.json').write_text(output)
    print(output)

try:
    run()
finally:
    tickets.drop()
    queues.drop()
    client.close()
