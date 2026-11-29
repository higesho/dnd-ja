"""第2段: 本文の束を作る（translation/chunks/B*.tsv と *.gloss.tsv、pool/dup.tsv）
- 会話は 1 本ずつ（大きいものは分割）、話し手付き
- 同じ英文は最初の 1 件だけ訳す（pool/dup.tsv に 写し先<TAB>写し元）
- 第1段（T 束）で訳した英文は除く
"""
import os, sys, re, json, glob, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *

TARGET = 3200   # 1 束のおおよその語数
MAXLINES = 420

en = load_en()
use = load_usage()
dlgs = json.load(open(os.path.join(POOL, 'dlg.json'), encoding='utf-8'))
names = json.load(open(os.path.join(POOL, 'names.json'), encoding='utf-8'))
own = names['conv_owner']
tagname = names['tag']

# 第1段の訳（英文 → 訳）
t_done = {}
for p in sorted(glob.glob(os.path.join(CHUNKS, 'T*.tsv'))):
    if p.endswith('.gloss.tsv'):
        continue
    for ln in open(p, encoding='utf-8'):
        if ln.startswith('#'):
            continue
        a = ln.rstrip('\n').split('\t')
        if len(a) >= 3:
            t_done[a[2]] = int(a[0])

n1 = load_n1()
npc = set(r for r, l in use.items() if any(k == 'dlg_npc' for k, _ in l))
n1use = []      # NWN1 の訳をそのまま使う番号
first_of = {}   # 英文 → 最初の番号
dup = []
assigned = set()


def claim(r):
    """r を訳す対象として確保。訳すなら True"""
    if r in assigned:
        return False
    t = en.get(r, '')
    if not t.strip():
        return False
    assigned.add(r)
    if t in n1 and r not in npc:
        n1use.append((r, n1[t]))
        return False
    if t in t_done:
        dup.append((r, t_done[t]))
        return False
    if t in first_of:
        dup.append((r, first_of[t]))
        return False
    first_of[t] = r
    return True


ORDER = ['0_tutorial', 'cam:neverwinter nights 2 campaign/', 'data:convo/', '0100', '1000', '1100', '1200', '1300', '1600', '1700',
         '1800', '1900', '2000', '2100', '2200', '2300', '2400', '2600', '3000', '3400', '3500',
         'cam:neverwinter nights 2 campaign_x1/', 'data:convo_x1/', 'a_x1', 'b_x1', 'c_x1', 'd_x1', 'e_x1', 'z_x1',
         'cam:neverwinter nights 2 campaign_x2/', 'f_x2', 'g_x2', 'm_x2', 'n_x2', 'o_x2', 's_x2', 't_x2', 'x_x2',
         'westgate', 'data']


def modkey(src):
    for i, k in enumerate(ORDER):
        if src.startswith(k):
            return (i, src)
    return (99, src)


blocks = []   # (見出し, [(r, 種類, 英文)])

for x in sorted(dlgs, key=lambda d: modkey(d['src'])):
    mod, res = x['src'].split(':', 1)
    res = res.split('/')[-1].rsplit('.', 1)[0]
    mod = mod if mod not in ('cam', 'data') else x['src'].split('/')[0]
    o = own.get(res.lower())
    head = '# 会話 %s（%s）持ち主: %s' % (res, mod, '、'.join(o[:2]) if o else '不明')
    rows = []
    for n in x['nodes']:
        r = n['ref']
        if r < 0 or not claim(r):
            continue
        if n['k'] == 'E':
            who = tagname.get(n['spk'].lower()) if n['spk'] else None
            if not who:
                who = o[0] if o else '?'
            kind = 'N:' + who
        else:
            kind = 'P'
        rows.append((r, kind, en[r]))
    if rows:
        blocks.append((head, rows))

# 会話以外
KIND_GROUP = [
    ('jrl', '# 日誌（クエストの記録）。同じクエストの記録が順に並ぶ', ['jrl_title', 'jrl_entry']),
    ('2da', '# 規則の説明（呪文・特技・技能・クラス・種族など）。2DA の出どころ付き', ['2da']),
    ('uti', '# 品物の名前と説明', ['uti_name', 'uti_desc', 'uti_descid', 'uti_other']),
    ('utc', '# 人物・生き物の名前と説明', ['utc_first', 'utc_last', 'utc_desc', 'utc_other']),
    ('utp', '# 置物（家具・箱・看板など）・扉・店の名前と説明', ['utp_name', 'utp_desc', 'utp_other', 'utd_name',
                                                   'utd_desc', 'utd_other', 'utm_name', 'utm_other']),
    ('are', '# 地域・地図の印・その他の名前', ['are_name', 'are_other', 'utw_name', 'utw_note', 'utw_other',
                                        'utt_name', 'utt_other', 'ute_name', 'ute_other', 'uts_name', 'uts_other',
                                        'ifo_name', 'ifo_desc', 'git', 'itp', 'fac']),
]
LABEL = {'jrl_title': 'クエスト名', 'jrl_entry': '日誌', 'uti_name': '品物名', 'uti_desc': '品物の説明（未鑑定）',
         'uti_descid': '品物の説明', 'utc_first': '人物名', 'utc_last': '人物の姓', 'utc_desc': '人物の説明',
         'utp_name': '置物の名', 'utp_desc': '置物の説明', 'utd_name': '扉の名', 'utd_desc': '扉の説明',
         'utm_name': '店の名', 'are_name': '地域名', 'utw_note': '地図の印', 'git': '置かれた物の名'}
by_kind = collections.defaultdict(list)
for r in sorted(use):
    if r in assigned:
        continue
    kinds = [k for k, s in use[r]]
    srcs = [s for k, s in use[r]]
    for g, head, ks in KIND_GROUP:
        hit = [i for i, k in enumerate(kinds) if k in ks]
        if hit:
            k = kinds[hit[0]]
            s = srcs[hit[0]]
            if k == '2da':
                f, col = s.split(':', 1)[1].rsplit(':', 1)
                lab = '%s:%s' % (f.split('/')[-1].replace('.2da', ''), col)
            else:
                lab = LABEL.get(k, k)
            by_kind[g].append((s if g == 'jrl' else '', r, lab))
            break
for g, head, ks in KIND_GROUP:
    lst = by_kind[g]
    if g == 'jrl':
        lst.sort(key=lambda x: (x[0], x[1]))
    rows = []
    for _, r, lab in lst:
        if claim(r):
            rows.append((r, lab, en[r]))
    if rows:
        blocks.append((head, rows))

# どこにも使われていない番号（画面の文・台本から呼ばれる文など）
rows = []
for r in sorted(en):
    if r in assigned:
        continue
    if claim(r):
        rows.append((r, '画面・その他', en[r]))
blocks.append(('# 画面の文・台本から出る文・その他（番号順。近い番号は同じ場面のことが多い）', rows))


def words(t):
    return len(t.split()) + 1


# 束に詰める（会話の途中で切れるときは見出しを繰り返す）
chunks = []
cur, curw, curl = [], 0, 0
for head, rows in blocks:
    part = []
    for row in rows:
        w = words(row[2])
        if cur or part:
            if curw + w > TARGET or curl >= MAXLINES:
                if part:
                    cur.append((head, part))
                    part = []
                chunks.append(cur)
                cur, curw, curl = [], 0, 0
        part.append(row)
        curw += w
        curl += 1
    if part:
        cur.append((head, part))
    if curw >= TARGET * 0.85:
        chunks.append(cur)
        cur, curw, curl = [], 0, 0
if cur:
    chunks.append(cur)

for p in glob.glob(os.path.join(CHUNKS, 'B*.tsv')):
    os.remove(p)
ref = load_ref_gloss()
for k, ck in enumerate(chunks):
    name = 'B%03d' % (k + 1)
    alltext = []
    with open(os.path.join(CHUNKS, name + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for head, part in ck:
            f.write(head + '\n')
            for r, kind, t in part:
                f.write('%d\t%s\t%s\n' % (r, kind, t))
                alltext.append(t)
    write_gloss(name, ' '.join(alltext), ref)

with open(os.path.join(POOL, 'n1.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for a, b in n1use:
        f.write('%d\t%s\n' % (a, b))
with open(os.path.join(POOL, 'dup.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for a, b in dup:
        f.write('%d\t%d\n' % (a, b))
tot = sum(len(p) for ck in chunks for _, p in ck)
print('n1', len(n1use), 'chunks', len(chunks), 'lines', tot, 'dup', len(dup), 'words', sum(words(t) for ck in chunks for _, p in ck for _, _, t in p))
