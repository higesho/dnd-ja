# オプション画面の見出し（設定名から自動で作られる英語）の訳を ui_text.tsv にまとめる
import os
T = os.path.join(os.path.dirname(__file__), '..', 'translation')
def rd(n):
    out = []
    for l in open(os.path.join(T, n), encoding='utf-8'):
        l = l.rstrip('\r\n')
        if l and '\t' in l:
            out.append(tuple(l.split('\t', 1)))
    return out
def tc(segs):
    w = []
    for s in segs:
        w += [x.capitalize() for x in s.split('-')]
    return ' '.join(w)
rows = {}
order = []
def put(k, v):
    if k not in rows:
        order.append(k)
    rows[k] = v
for k, v in rd('ui_text_base.tsv'):
    put(k, v)
keys = rd('options_keys.tsv')
var = {}
for key, ja in keys:
    segs = key.split('.')
    if segs[-1] == 'enabled':
        segs = segs[:-1]
    for i in range(len(segs)):
        var.setdefault(tc(segs[i:]), set()).add(ja)
base = set(rows)
for v, js in sorted(var.items()):
    if v in base:
        continue
    if len(js) == 1:
        put(v, next(iter(js)))
for k, v in rd('options_extra.tsv'):
    put(k, v)
miss = [v for v, js in var.items() if len(js) > 1 and v not in rows]
assert not miss, miss
with open(os.path.join(T, 'ui_text.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for k in order:
        f.write(k + '\t' + rows[k] + '\n')
print(len(order), 'rows')
