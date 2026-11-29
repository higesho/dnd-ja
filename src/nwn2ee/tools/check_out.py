"""訳の点検: 束ごとの抜け・余分、<…> の印、{…}、[…] の判定、\\n の数、英語のまま、短すぎ
使い方: check_out.py [束の名前の頭 例 B0]   → 結果を translation/report_*.tsv に書き、束ごとの抜けを表示
"""
import os, sys, re, glob, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *

pre = sys.argv[1] if len(sys.argv) > 1 else ''
TAG = re.compile(r'<(/?(?:i|b|g|bold|I|color[^>]*|c=[^>]*))>')
TOK = re.compile(r'<(?!/?(?:i|b|g|bold|I|color|c=))[^<>/]+>')   # <FirstName> など
PAIR = re.compile(r'<[^<>/]+/[^<>]+>')                            # <sir/madam> など
BR = re.compile(r'\{[^}]*\}')
JA = re.compile(r'[぀-ヿ一-鿿]')

reports = collections.defaultdict(list)
missing_total = 0
for p in sorted(glob.glob(os.path.join(CHUNKS, pre + '*.tsv'))):
    if p.endswith('.gloss.tsv'):
        continue
    name = os.path.basename(p)[:-4]
    src = []
    for ln in open(p, encoding='utf-8'):
        if ln.startswith('#'):
            continue
        a = ln.rstrip('\n').split('\t', 2)
        if len(a) == 3:
            src.append((int(a[0]), a[1], a[2]))
    outs = glob.glob(os.path.join(OUTD, name + '.tsv')) + glob.glob(os.path.join(OUTD, name + '_*.tsv'))
    if not outs:
        continue
    got = {}
    for o in outs:
        for ln in open(o, encoding='utf-8-sig'):
            a = ln.rstrip('\n').rstrip('\r').split('\t', 1)
            if len(a) == 2 and a[0].strip().isdigit():
                got[int(a[0])] = a[1]
    ids = set(r for r, _, _ in src)
    miss = [r for r, _, _ in src if r not in got]
    extra = [r for r in got if r not in ids]
    if miss or extra:
        print(name, 'missing', len(miss), 'extra', len(extra))
        missing_total += len(miss)
    for r in miss:
        reports['missing'].append((name, r, '', ''))
    for r, kind, e in src:
        j = got.get(r)
        if j is None:
            continue
        if sorted(TAG.findall(e)) != sorted(TAG.findall(j)):
            reports['tag'].append((name, r, e, j))
        if sorted(TOK.findall(e)) != sorted(TOK.findall(j)):
            reports['token'].append((name, r, e, j))
        if len(PAIR.findall(e)) != len(PAIR.findall(j)):
            reports['pair'].append((name, r, e, j))
        if sorted(BR.findall(e)) != sorted(BR.findall(j)):
            reports['brace'].append((name, r, e, j))
        if e.count('\\n') != j.count('\\n') and abs(e.count('\\n') - j.count('\\n')) > 1:
            reports['newline'].append((name, r, e, j))
        plain = BR.sub('', TAG.sub('', e))
        if re.search('[a-z]{3}', plain) and not JA.search(j) and len(plain.split()) >= 2:
            reports['untranslated'].append((name, r, e, j))
        if len(plain) > 200 and len(j) < len(plain) * 0.18:
            reports['short'].append((name, r, e, j))
        if '\t' in j:
            reports['tab'].append((name, r, e, j))
for k, rows in reports.items():
    with open(os.path.join(TR, 'report_%s.tsv' % k), 'w', encoding='utf-8', newline='\n') as f:
        for row in rows:
            f.write('\t'.join(str(x) for x in row) + '\n')
    print(k, len(rows))
print('missing total', missing_total)
