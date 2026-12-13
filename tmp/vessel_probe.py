import json, glob, re, collections, sys
d = sys.argv[1]
IMO = re.compile(r'\bIMO\b[^0-9]{0,12}(\d{7})\b', re.I)
VW = re.compile(r'\b(vessel|tanker|ship|navire|flag state|pavillon|cargo|bulk carrier|imo)\b', re.I)
def ok(n): return sum(int(n[i])*(7-i) for i in range(6)) % 10 == int(n[6])
cnt = collections.Counter(); out = []
for f in sorted(glob.glob(d + '/entities/*/*.json')):
    for r in json.load(open(f)):
        if r['entityType'] == 'VESSEL': continue
        src = r['listSource']
        ids = [(i['type'], i.get('value') or '') for i in r.get('identifiers') or []]
        names = [r['primaryName']['fullName']] + [a['fullName'] for a in r.get('aliases') or []]
        rem = r.get('remarks') or ''
        reasons = ' '.join(r.get('listingReasons') or [])
        hits = []
        for t, v in ids:
            dg = re.sub(r'\D', '', v)
            if t == 'IMO_NUMBER' and len(dg) == 7: hits.append(('id', dg, ok(dg)))
            elif IMO.search(v): hits.append(('idtext:' + t, IMO.search(v).group(1), ok(IMO.search(v).group(1))))
        for n in names:
            m = IMO.search(n or '')
            if m: hits.append(('name', m.group(1), ok(m.group(1))))
        m = IMO.search(rem)
        if m: hits.append(('remark', m.group(1), ok(m.group(1))))
        words = VW.findall(rem + ' ' + reasons + ' ' + ' '.join(v for t, v in ids))
        key = (src, r['entityType'], tuple(sorted({h[0] + ('+' if h[2] else '-') for h in hits})), bool(words))
        if hits or words:
            cnt[key] += 1
            if src not in ('OFAC_SDN', 'US_TRADE_CSL') or cnt[key] <= 3:
                if len(out) < 260:
                    out.append(f"  {src}/{r['id']} {r['entityType'][:3]} {names[0][:35]!r} hits={hits[:2]} words={sorted(set(w.lower() for w in words))[:4]} rem={rem[:110]!r}")
print('VPROBE counts (src,type,hits,vesselwords)')
for k, n in sorted(cnt.items()): print('  ', k, n)
print('VPROBE samples'); print('\n'.join(out))
