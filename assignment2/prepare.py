"""Regenerate the synthetic exports, audit twice and retain row-level evidence."""
import json
import random
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

def save(path, data):
    Path(path).write_text(json.dumps(data, indent=2) + '\n', encoding='utf8')

queues = dict(A='Access', D='Devices', N='Network', V='Video')
days = [(date(2026,4,1)+timedelta(days=i)).isoformat() for i in range(91)]
shifts = ['Early','Middle','Late']
rng = random.Random(427)
rows = []
for day in days:
    weekday = date.fromisoformat(day).weekday()
    for shift, base in zip(shifts, [16,22,10]):
        count = base + rng.randint(-4,4)
        if weekday >= 5:
            count //= 2
        elif weekday == 0 and shift == 'Early':
            count += 16
        for _ in range(count):
            q = rng.choices(list(queues), weights=[46,30,22,2])[0]
            delay = rng.randint(1, {"A":33,"D":37,"N":45,"V":55}[q])
            effort = rng.randint(5, {"A":20,"D":45,"N":35,"V":30}[q])
            if rng.randrange(200) == 0:
                effort += 90
            rows.append(dict(_id=f'T{len(rows)+1:05}', day=day, shift=shift,
                             queue=q, responseMin=delay, workMin=effort))
# Controlled export faults, with no changes to the underlying measures.
for row in rows[::113]:
    row['shift'] = ' '+row['shift'].lower()+' '
for row in rows[1::151]:
    row['workMin'] = str(row['workMin'])
rows.extend(rows[i].copy() for i in (7,127,400))
save('raw/tickets.json', rows)
master = [dict(_id=k, name=v) for k,v in queues.items()]
save('raw/queues.json', master)
master = json.loads(Path('raw/queues.json').read_text())
rows = json.loads(Path('raw/tickets.json').read_text())
keys = set('_id day shift queue responseMin workMin'.split())

def audit(records):
    counts = Counter(r.get('_id') for r in records)
    out = dict(rows=len(records), duplicateExtra=sum(n-1 for n in counts.values()),
               missingOrNull=0, extraFields=0, invalidID=0, invalidDay=0,
               invalidShift=0, orphanQueue=0, wrongType=0, rangeError=0,
               longWork=0, masterMismatch=int(master != [dict(_id=k,name=v) for k,v in queues.items()]))
    for r in records:
        out['missingOrNull'] += sum(r.get(k) in (None,'') for k in keys)
        out['extraFields'] += len(r.keys()-keys)
        out['invalidID'] += not bool(re.fullmatch('T[0-9]{5}',str(r.get('_id'))))
        out['invalidDay'] += r.get('day') not in days
        out['invalidShift'] += r.get('shift') not in shifts
        out['orphanQueue'] += r.get('queue') not in [m['_id'] for m in master]
        for k in keys:
            numeric = k in ('workMin','responseMin')
            v = r.get(k)
            out['wrongType'] += type(v) is not (int if numeric else str)
            if numeric and str(v).isdigit():
                n = int(v)
                limits = {'A':(33,20),'D':(37,45),'N':(45,35),'V':(55,30)}
                reply, work = limits.get(r.get('queue'), (0,0))
                valid = (1 <= n <= reply if k=='responseMin' else
                         (5 <= n <= work or 95 <= n <= work+90))
                out['rangeError'] += not valid
                out['longWork'] += k=='workMin' and n>90
            elif numeric:
                out['rangeError'] += 1
    return out

before = audit(rows)
seen, changes = {}, []
for pos, src in enumerate(rows,1):
    r = src.copy()
    key = r['_id']
    if key in seen:
        if seen[key] != r:
            raise ValueError('Conflicting duplicate '+key)
        changes.append([pos,key,'remove identical copy'])
        continue
    r['shift'] = r['shift'].strip().title()
    r['workMin'] = int(r['workMin'])
    for k in ['shift','workMin']:
        if src[k] != r[k]:
            changes.append([pos,key,k,src[k],r[k]])
    seen[key] = r
clean = list(seen.values())
after = audit(clean)
save('results/audit.json',dict(before=before, after=after, edits=changes,
    reviewed=[r for r in clean if r['workMin']>90]))
if any(v for k,v in after.items() if k not in ('rows','longWork')):
    raise ValueError(after)
save('clean/queues.json',master)
save('clean/tickets.json',clean)
print(before,after)
