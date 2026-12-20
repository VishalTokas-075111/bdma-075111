"""Generate, audit, repair and recheck the synthetic shop export."""
from pathlib import Path
from datetime import date, timedelta
from random import Random
from copy import deepcopy
from collections import Counter
import json
import re

ROOT = Path(__file__).resolve().parent
START = date(2026, 4, 1)
GROUPS = ['Student', 'Staff', 'Club']
STATES = ['Collected', 'Ready', 'Cancelled']
CATALOGUE = [('Notebook', 65), ('Gel pen', 15), ('Graph pad', 40),
             ('Folder', 30), ('Pencil', 8), ('Marker', 35),
             ('Sketchbook', 120), ('Glue stick', 25)]

def save(path, obj):
    target = ROOT / path
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(obj, indent=2) + '\n', encoding='utf8')

def amount(o):
    return sum(i['qty'] * i['price'] for i in o['items'])

def generate():
    rng = Random(209)
    customers = [dict(_id=f'C{i:03}', segment=GROUPS[0 if i<=42 else 1 if i<=54 else 2])
                 for i in range(1, 61)]
    products = [dict(_id=f'P{i:02}', name=n, listPrice=p)
                for i, (n,p) in enumerate(CATALOGUE, 1)]
    orders = []
    for n in range(1,361):
        day = (n-1)//12
        status = rng.choices(STATES, [8,1,1] if day>=28 else [9,0,1])[0]
        basket = rng.sample(products, rng.randint(1,4))
        items = [dict(sku=p['_id'], qty=rng.randint(1,5),
                      price=p['listPrice'] - (2 if day<7 else 0)) for p in basket]
        o = dict(_id=f'O{n:04}', customer=rng.choice(customers)['_id'],
                 ordered=(START+timedelta(days=day)).isoformat(), status=status, items=items)
        if n == 120:
            o.update(customer='C060',status='Collected',
                     items=[dict(sku='P01',qty=40,price=65)])
        o['total'] = amount(o)
        orders.append(o)
    # Explicit export faults. No errors are assumed in the audit.
    orders[1]['items'][0]['qty'] = str(orders[1]['items'][0]['qty'])
    orders[2]['status'] = ' collected '
    orders[3]['status'] = 'Canceled'
    orders[4]['ordered'] = '01/04/2026'
    orders[5]['ordered'] = '2026-04-31'
    orders[6].pop('customer')
    orders[7]['customer'] = 'C999'
    orders[8]['items'][0]['sku'] = 'P99'
    orders[9]['items'][0]['qty'] = 0
    orders[10]['total'] += 15
    orders[11]['total'] = None
    orders.append(deepcopy(orders[0]))
    return dict(customers=customers, products=products, orders=orders)

CHECKS = ['duplicate ID (extra rows)', 'invalid ID format', 'missing or null',
          'wrong scalar type', 'invalid segment', 'invalid name or list price',
          'invalid status', 'non-ISO or invalid day', 'outside April',
          'unknown customer', 'unknown SKU', 'invalid basket size', 'repeated SKU',
          'quantity outside 1-50', 'price outside 1-500', 'total outside 1-100000',
          'total mismatch', 'total untestable', 'large line above 10 (review)']

def audit(data):
    hits = {k:[] for k in CHECKS}
    def flag(test, bad):
        if bad and key not in hits[CHECKS[test]]:
            hits[CHECKS[test]].append(key)
    def fields(row, schema):
        for field, kind in schema.items():
            value = row.get(field)
            flag(2, value is None)
            flag(3, value is not None and type(value) is not kind)
    buyers = {c['_id'] for c in data['customers']}
    skus = {p['_id'] for p in data['products']}
    for collection, pattern in [('customers',r'C[0-9]{3}'),('products',r'P[0-9]{2}'),
                                ('orders',r'O[0-9]{4}')]:
        seen = set()
        for pos, row in enumerate(data[collection], 1):
            key = row.get('_id')
            if key in seen:
                hits[CHECKS[0]].append(f'{key} row {pos}')
            seen.add(key)
            fields(row, {'_id':str})
            flag(1, not re.fullmatch(pattern, str(key)))
            if collection == 'customers':
                fields(row, {'segment':str})
                flag(4, row.get('segment') not in GROUPS)
                continue
            if collection == 'products':
                fields(row, {'name':str,'listPrice':int})
                flag(5, (row.get('name'),row.get('listPrice')) not in CATALOGUE)
                continue
            fields(row,dict(customer=str,ordered=str,status=str,items=list,total=int))
            flag(6, row.get('status') not in STATES)
            try:
                d = date.fromisoformat(row['ordered'])
                flag(7, d.isoformat()!=row['ordered'])
                flag(8, not START <= d < date(2026,5,1))
            except (ValueError, KeyError, TypeError):
                flag(7, True)
            flag(9, row.get('customer') is not None and row['customer'] not in buyers)
            lines = row.get('items')
            if not isinstance(lines,list):
                lines = []
            flag(11, not 1<=len(lines)<=4)
            codes = set()
            valid = bool(lines)
            for line in lines:
                fields(line,dict(sku=str,qty=int,price=int))
                s,q,p = map(line.get, ('sku','qty','price'))
                flag(10, s is not None and s not in skus)
                flag(12, s in codes)
                codes.add(s)
                flag(13, type(q)==int and not 1<=q<=50)
                flag(14, type(p)==int and not 1<=p<=500)
                flag(18, type(q)==int and q>10)
                valid &= type(q)==int and type(p)==int
            t = row.get('total')
            flag(15, type(t)==int and not 1<=t<=100000)
            valid &= type(t)==int
            flag(16, valid and t!=amount(row))
            flag(17, not valid)
    return hits

def clean(raw):
    result = deepcopy(raw)
    kept, log, rejected, seen = [], [], [], {}
    for pos, o in enumerate(result['orders'],1):
        key = o['_id']
        def record(reason):
            log.append(dict(row=pos, order=key, action=reason))
        if key in seen:
            if o != seen[key]:
                raise ValueError('Conflicting duplicate')
            record('Remove exact repeat of first export row')
            continue
        seen[key] = deepcopy(o)
        for line in o['items']:
            if isinstance(line['qty'],str) and line['qty'].isdigit():
                line['qty'] = int(line['qty'])
                record('Convert digit string to integer quantity')
        status = {'collected':'Collected','canceled':'Cancelled'}.get(
            o['status'].strip().lower(),o['status'])
        if status != o['status']:
            record(f"Standardise {o['status']!r} to {status}")
            o['status'] = status
        if '/' in o['ordered']:
            day, month, year = map(int, o['ordered'].split('/'))
            o['ordered'] = date(year,month,day).isoformat()
            record('Parse declared DD/MM/YYYY export as ISO')
        checks = audit(dict(result,orders=[o]))
        blocking = [k for idx,k in enumerate(CHECKS) if checks[k] and idx not in (16,17,18)]
        if blocking == ['missing or null'] and o.get('total') is None and o.get('customer'):
            blocking = []
        if blocking:
            record('Quarantine: '+', '.join(blocking))
            rejected.append(o)
            continue
        if o.get('total') != amount(o):
            record(f"Recompute total from complete lines: {o.get('total')} -> {amount(o)}")
            o['total'] = amount(o)
        if checks[CHECKS[18]]:
            record('Retain verified club bulk purchase within limit')
        kept.append(o)
    result['orders'] = kept
    save('results/actions.json',log)
    save('results/quarantine.json',rejected)
    return result

if __name__ == '__main__':
    raw = generate()
    for name, rows in raw.items():
        save(f'raw/{name}.json', rows)
    before = audit(raw)
    final = clean(raw)
    after = audit(final)
    save('results/checks.json',{k:dict(before=len(before[k]),after=len(after[k]),
         rawIDs=before[k],cleanIDs=after[k]) for k in CHECKS})
    if any(after[k] for k in CHECKS[:-1]):
        raise ValueError(after)
    for name, rows in final.items():
        save(f'clean/{name}.json',rows)
        print(name, len(raw[name]), '->', len(rows))
    print(Counter(row['status'] for row in final['orders']))
