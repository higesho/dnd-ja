"""TD 束（プレミアムモジュールの名前）の訳から translation/用語集_DLC.tsv を作る。
一般語（Guard など 1 語で本文によく出る語）と、内部の印のような語は除く。"""
import os, sys, re, glob, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *

words = collections.Counter()
for t in load_en().values():
    for w in re.findall(r"[a-z][a-z'\-]+", t):
        words[w] += 1
rows = {}
for p in sorted(glob.glob(os.path.join(CHUNKS, "TD*.tsv")) + glob.glob(os.path.join(CHUNKS, "TF*.tsv"))):
    if p.endswith('.gloss.tsv'):
        continue
    name = os.path.basename(p)[:-4]
    out = {}
    for q in [os.path.join(OUTD, name + '.tsv')] + sorted(glob.glob(os.path.join(OUTD, name + '_*.tsv'))):
        if os.path.exists(q):
            for ln in open(q, encoding='utf-8-sig'):
                a = ln.rstrip('\r\n').split('\t', 1)
                if len(a) == 2 and a[0].strip().isdigit():
                    out[a[0].strip()] = a[1].strip()
    for ln in open(p, encoding='utf-8'):
        if ln.startswith('#'):
            continue
        r, kind, t = ln.rstrip('\n').split('\t', 2)
        ja = out.get(r)
        t = t.strip()
        if not ja or ja == t or not re.search('[぀-ヿ一-鿿]', ja):
            continue
        if len(t) < 3 or '<' in t or len(t) > 45 or not t[0].isupper() or '_' in t:
            continue
        ws = t.split()
        if len(ws) == 1 and words[t.lower()] >= 15:
            continue
        rows.setdefault(t, ja)
base = read_tsv2(os.path.join(TR, '用語集_基本.tsv'))
for k in list(rows):
    if k in base:
        rows[k] = base[k]
with open(os.path.join(TR, '用語集_DLC.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for k in sorted(rows, key=str.lower):
        f.write('%s\t%s\n' % (k, rows[k]))
print(len(rows), 'terms')
