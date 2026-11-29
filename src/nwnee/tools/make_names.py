"""第1段: 用語・名前の束を作る（translation/chunks/T*.tsv と *.gloss.tsv）"""
import os, sys, re, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *

KIND_JA = {'utc_first': '人・生き物の名', 'utc_last': '人・生き物の姓', 'are_name': '地域名', 'utm_name': '店の名',
           'jrl_title': 'クエスト名', 'utw_note': '地図の印', 'utd_name': '扉の名'}
use = load_usage()
en = load_en()
pick = {}
for r, lst in use.items():
    t = en.get(r, '')
    if not t or len(t) > 60 or '\n' in t:
        continue
    for k, s in lst:
        if k == '2da':
            f, col = s.split(':', 1)[1].rsplit(':', 1)
            pick.setdefault(r, '%s:%s' % (f.replace('.2da', ''), col))
        elif k in KIND_JA:
            pick.setdefault(r, KIND_JA[k])
# 同じ英文はまとめる（最初の番号だけ訳す）
seen = {}
rows = []
for r in sorted(pick):
    t = en[r]
    if t in seen:
        continue
    seen[t] = r
    rows.append((r, pick[r], t))
# 種類ごとに並べる
rows.sort(key=lambda x: (x[1].split(':')[0], x[0]))
ref = load_ref_gloss()
N = 600
os.makedirs(CHUNKS, exist_ok=True)
for bi in range(0, len(rows), N):
    name = 'T%03d' % (bi // N + 1)
    part = rows[bi:bi + N]
    with open(os.path.join(CHUNKS, name + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('# 用語・名前の束。種類の欄は出どころ（例 feat:FEAT は特技名、spells:Name は呪文名、classes:Name はクラス名）\n')
        for r, k, t in part:
            f.write('%d\t%s\t%s\n' % (r, k, t))
    write_gloss(name, ' '.join(t for _, _, t in part), ref)
print(len(rows), 'rows', (len(rows) + N - 1) // N, 'chunks')
