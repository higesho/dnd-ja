"""第1段（T 束）の訳から用語集.tsv を作る。
- 名前の種類（人名・地域名・クエスト名など）と、規則の 2DA の名前（クラス・種族・技能・特技・呪文・品物の種類など）
- 1 語だけの一般的な英単語（本文で小文字でもよく出る語）は除く
- 用語集_基本.tsv を優先
"""
import os, sys, re, glob, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *

NAMEKINDS = {'人・生き物の名', '人・生き物の姓', '地域名', '店の名', 'クエスト名', '地図の印', '扉の名', '品物名'}
GOOD2DA = re.compile(r'^(classes|racialtypes|skills|feat|spells|baseitems|domains|disease|poison|appearance|'
                     r'iprp_\w+|hen_companion|hen_familiar|masterfeats|damagetypes|creaturespeed|'
                     r'itemprops|categories|spellschools|packages|traps|effecticons|nwn2_deities|racialsubtypes|armorrulestats|iprp_feats|iprp_spells):', re.I)

en = load_en()
words = collections.Counter()
for t in en.values():
    for w in re.findall(r"[a-z][a-z'\-]+", t):
        words[w] += 1

rows = {}
for p in sorted(glob.glob(os.path.join(CHUNKS, 'T*.tsv'))):
    if p.endswith('.gloss.tsv'):
        continue
    name = os.path.basename(p)[:-4]
    outp = os.path.join(OUTD, name + '.tsv')
    if not os.path.exists(outp):
        print('missing', name)
        continue
    out = {}
    for ln in open(outp, encoding='utf-8'):
        a = ln.rstrip('\n').split('\t', 1)
        if len(a) == 2:
            out[a[0]] = a[1]
    for ln in open(p, encoding='utf-8'):
        if ln.startswith('#'):
            continue
        r, kind, t = ln.rstrip('\n').split('\t', 2)
        ja = out.get(r)
        if not ja:
            continue
        if kind not in NAMEKINDS and not GOOD2DA.match(kind):
            continue
        t = re.sub(r'\{[^}]*\}', '', t).strip()
        ja = re.sub(r'\{[^}]*\}', '', ja).strip()
        if not ja:
            continue
        if len(t) < 3 or not re.search('[A-Za-z]', t) or '<' in t or len(t) > 45:
            continue
        if not t[0].isupper():
            continue
        ws = t.split()
        if len(ws) == 1 and words[t.lower()] >= 15:
            continue
        if re.search(r'\d', t) and not re.search(r'[A-Za-z]{3}', t):
            continue
        rows.setdefault(t, ja)

base = read_tsv2(os.path.join(TR, '用語集_基本.tsv'))
for k, v in base.items():
    rows[k] = v
with open(os.path.join(TR, '用語集.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for k in sorted(rows, key=str.lower):
        f.write('%s\t%s\n' % (k, rows[k]))
print(len(rows), 'terms')
