"""訳を集めて検査し、日本語の dialog.tlk（UTF-8）を作る。
  collect.py            検査の報告（translation/report_*.tsv）と ja.tsv
  collect.py build      ＋ bin/win32/nwnjp/dialog.tlk を書く
当たる順: out/*.tsv（名前順）→ fix/*.tsv（名前順）→ ja_fix*.tsv（手直し、最優先）
"""
import os, sys, re, glob, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import tlk, keybif
from unify_ja import finish, JCH

G = keybif.GAME
en = load_en()


def unesc(s):
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == '\\' and i + 1 < len(s):
            n = s[i + 1]
            out.append({'n': '\n', 't': '\t', 'r': '\r', '\\': '\\'}.get(n, '\\' + n))
            i += 2
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def read_out(p):
    d = {}
    for ln in open(p, encoding='utf-8-sig'):
        ln = ln.rstrip('\n').rstrip('\r')
        if not ln or ln.startswith('#'):
            continue
        a = ln.split('\t')
        if len(a) < 2 or not a[0].strip().isdigit():
            continue
        d[int(a[0].strip())] = '\t'.join(a[1:]).strip()
    return d


ja = {}
srcof = {}
for d in ('out', 'fix'):
    for p in sorted(glob.glob(os.path.join(TR, d, '*.tsv'))):
        if os.path.basename(p)[0] in 'ESR':   # 冒険・台本・一覧の訳は番号が別
            continue
        for r, t in read_out(p).items():
            ja[r] = t
            srcof[r] = os.path.basename(p)
for p in sorted(glob.glob(os.path.join(TR, 'ja_fix*.tsv'))):
    for r, t in read_out(p).items():
        ja[r] = t
        srcof[r] = os.path.basename(p)

# 同じ英文の写し
dup = []
if os.path.exists(os.path.join(POOL, 'dup.tsv')):
    for ln in open(os.path.join(POOL, 'dup.tsv'), encoding='utf-8'):
        a, b = map(int, ln.split())
        dup.append((a, b))
for a, b in dup:
    if a not in ja and b in ja:
        ja[a] = ja[b]
        srcof[a] = 'dup'

JCH = r'[\u3000-\u30ff\u4e00-\u9fff\uff00-\uffef]'


def normalize(t):
    t = t.replace('...', '……').replace('…...', '……')
    t = re.sub(r'(?<=%s)!' % JCH, '！', t)
    t = re.sub(r'(?<=%s)\?' % JCH, '？', t)
    t = re.sub(r'(?<=%s) +(?=%s)' % (JCH, JCH), '', t)
    # 全角英数は半角に
    t = re.sub(r'[\uff10-\uff19\uff21-\uff3a\uff41-\uff5a]', lambda m: chr(ord(m.group()) - 0xfee0), t)
    return t


TOK = re.compile(r'<[^<>]{1,40}>')
NUM = re.compile(r'\d+')
rep = collections.defaultdict(list)
final = {}
for r, e in en.items():
    t = ja.get(r)
    if t is None:
        rep['missing'].append((r, e, ''))
        continue
    t = finish(e, t)
    eu = unesc(e)
    tu = unesc(t)
    if sorted(TOK.findall(eu)) != sorted(TOK.findall(tu)):
        rep['token'].append((r, e, t))
    en_n = collections.Counter(NUM.findall(eu))
    ja_n = collections.Counter(NUM.findall(tu))
    if en_n != ja_n and not (set(en_n) <= set(ja_n)):
        rep['number'].append((r, e, t))
    if eu.count('\n') != tu.count('\n') and abs(eu.count('\n') - tu.count('\n')) > 1:
        rep['newline'].append((r, e, t))
    if re.search('[A-Za-z]{4,}', re.sub(r'<[^<>]*>', '', tu)) and len(eu) > 12 and not re.search(JCH, tu):
        rep['untranslated'].append((r, e, t))
    final[r] = tu

for k, v in rep.items():
    with open(os.path.join(TR, 'report_%s.tsv' % k), 'w', encoding='utf-8', newline='\n') as f:
        for r, e, t in v:
            f.write('%d\t%s\t%s\t%s\n' % (r, srcof.get(r, ''), e, t))
print('translated', len(final), '/', len(en), ' ', ' '.join('%s=%d' % (k, len(v)) for k, v in sorted(rep.items())))

with open(os.path.join(TR, 'ja.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for r in sorted(final):
        f.write('%d\t%s\n' % (r, final[r].replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r')))

if len(sys.argv) > 1 and sys.argv[1] == 'build':
    lang, ents = tlk.read(os.path.join(G, r'lang\en\data\dialog.tlk'))
    n = 0
    for r, t in final.items():
        if r < len(ents):
            ents[r]['text'] = t
            n += 1
    outp = os.path.join(G, r'bin\win32\nwnjp\dialog.tlk')
    tlk.write(outp, lang, ents, enc='utf-8')
    print('wrote', outp, n)
