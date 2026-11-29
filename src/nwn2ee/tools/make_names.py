"""第1段: 用語・名前の束を作る（translation/chunks/T*.tsv と *.gloss.tsv）
NWN1 と同じ英文で訳があるものは pool/n1.tsv に入れて訳さない"""
import os, sys, re, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *

KIND_JA = {'utc_first': '人・生き物の名', 'utc_last': '人・生き物の姓', 'are_name': '地域名', 'utm_name': '店の名',
           'jrl_title': 'クエスト名', 'utw_note': '地図の印', 'utd_name': '扉の名', 'utw_name': '地図の印',
           'utp_name': '置物の名', 'uti_name': '品物名'}
use = load_usage()
en = load_en()
n1 = load_n1()
pick = {}
for r, lst in use.items():
    t = en.get(r, '')
    if not t or len(t) > 60 or '\n' in t:
        continue
    for k, s in lst:
        if k == '2da':
            f, col = s.split(':', 1)[1].rsplit(':', 1)
            pick.setdefault(r, '%s:%s' % (f.split('/')[-1].replace('.2da', ''), col))
        elif k in KIND_JA:
            pick.setdefault(r, KIND_JA[k])
seen = {}
rows = []
for r in sorted(pick):
    t = en[r]
    if t in seen or t in n1:
        continue
    seen[t] = r
    rows.append((r, pick[r], t))
rows.sort(key=lambda x: (x[1].split(':')[0], x[0]))
ref = load_ref_gloss()
N = 600
os.makedirs(CHUNKS, exist_ok=True)
for bi in range(0, len(rows), N):
    name = 'T%03d' % (bi // N + 1)
    part = rows[bi:bi + N]
    with open(os.path.join(CHUNKS, name + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('# 用語・名前の束。種類の欄は出どころ（例 feat:FEAT は特技名、spells:Name は呪文名、classes:Name はクラス名、品物名・置物の名など）\n')
        for r, k, t in part:
            f.write('%d\t%s\t%s\n' % (r, k, t))
    write_gloss(name, ' '.join(t for _, _, t in part), ref)
print(len(rows), 'rows', (len(rows) + N - 1) // N, 'chunks')
