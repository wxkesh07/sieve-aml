import json, glob, re, collections, sys
d = sys.argv[1]
recs = {}
for f in glob.glob(d + '/entities/*/*.json'):
    for r in json.load(open(f)):
        recs[r['listSource'] + '/' + r['id']] = r
idx = json.load(open(d + '/search-index.json'))['entries']
grp = {e['k']: (e.get('g') or e['k']) for e in idx}
IMO = re.compile(r'\bIMO[^0-9]{0,6}(\d{7})\b', re.I)
def imos(r):
    out = set()
    for i in r.get('identifiers') or []:
        v = re.sub(r'\D', '', i.get('value') or '')
        if i.get('type') == 'IMO_NUMBER' and len(v) == 7:
            out.add(v)
        for m in IMO.finditer(i.get('value') or ''): out.add(m.group(1))
    for t in [r.get('remarks') or ''] + [a.get('fullName') or '' for a in [r['primaryName']] + (r.get('aliases') or [])]:
        for m in IMO.finditer(t): out.add(m.group(1))
    return out
by = collections.defaultdict(list)
types = collections.Counter(); vessel_like = 0
for k, r in recs.items():
    s = imos(r)
    if r['entityType'] == 'VESSEL' or s:
        vessel_like += 1
        types[(r['listSource'], r['entityType'], bool(s))] += 1
    for x in s: by[x].append(k)
print('VESSELREPORT records', len(recs), 'vessel-like', vessel_like)
print('VESSELREPORT types (list,type,hasIMO):')
for (src, t, h), n in sorted(types.items()):
    if t != 'VESSEL' or not h: print('  ', src, t, 'IMO' if h else 'noIMO', n)
vtot = collections.Counter(src for (src, t, h), n in types.items() for _ in range(n) if t == 'VESSEL')
print('VESSELREPORT VESSEL per list', dict(vtot))
multi = {x: ks for x, ks in by.items() if len(set(ks)) > 1}
split = {x: ks for x, ks in multi.items() if len({grp.get(k, k) for k in ks}) > 1}
print('VESSELREPORT imos', len(by), 'on >1 record', len(multi), 'split into >1 profile', len(split),
      'extra profiles', sum(len({grp.get(k, k) for k in ks}) - 1 for ks in split.values()))
reasons = collections.Counter()
for x, ks in split.items():
    ts = {recs[k]['entityType'] for k in ks}
    reasons['mixed types ' + '+'.join(sorted(ts)) if len(ts) > 1 else 'same type ' + next(iter(ts))] += 1
print('VESSELREPORT split reasons', dict(reasons))
for x, ks in list(split.items())[:25]:
    print('  ', x, ' | '.join(f"{k}:{recs[k]['entityType'][0]}:{recs[k]['primaryName']['fullName'][:30]}:g={grp.get(k,k)}" for k in ks))
print('VESSELREPORT AVAX')
for k, r in recs.items():
    names = [r['primaryName']['fullName']] + [a['fullName'] for a in r.get('aliases') or []]
    if any(re.search(r'\bAVAX\b', n or '', re.I) for n in names):
        print('  ', k, r['entityType'], names[:3], 'ids', [(i['type'], i['value']) for i in r.get('identifiers') or []][:5], 'imo', imos(r), 'g', grp.get(k), 'vessel', r.get('vessel'))
