"""ゲームが実際に受け取る冒険の中の英文（LocString）を元のバイトのまま集め、DLL と同じ照合（UTF-8 の鍵と、その cp1252 の形）で
nwnjp\\emb.tsv の訳が当たるかを全件試す。当たらないものを translation/report_emb_miss.tsv に書く。
  check_emb_hits.py [emb.tsv]
"""
import os, sys, glob, re, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif, gff

G = keybif.GAME
EMB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(G, r'bin\win32\nwnjp\emb.tsv')
OUT = os.path.join(G, r'jp_work\translation\report_emb_miss.tsv')
GFFEXT = {'utc', 'uti', 'utp', 'utd', 'utm', 'are', 'git', 'utw', 'utt', 'ute', 'uts', 'ifo', 'jrl', 'itp', 'fac', 'utg', 'dlg'}


def unesc(s):
    out, i = [], 0
    while i < len(s):
        if s[i] == '\\' and i + 1 < len(s):
            out.append({'n': '\n', 't': '\t', 'r': '\r', '\\': '\\'}.get(s[i + 1], s[i + 1]))
            i += 2
        else:
            out.append(s[i])
            i += 1
    return ''.join(out)


keys = set()
for ln in [l for f in (EMB, os.path.join(os.path.dirname(EMB), 'emb_mn.tsv')) if os.path.exists(f) for l in open(f, encoding='utf-8')]:
    a = ln.rstrip('\n').split('\t', 1)
    if len(a) != 2:
        continue
    k = unesc(a[0])
    keys.add(k.encode('utf-8'))
    try:
        keys.add(k.encode('cp1252'))
    except UnicodeEncodeError:
        pass

# 集める: (元のバイト, 言語id, 種類, 欄, 資源, 冒険)
rows = []


def walk(v, lab, ext, src, mod):
    if isinstance(v, dict):
        if '_loc' in v:
            for sid, s in v['subs'].items():
                rows.append((s.encode('latin-1'), sid, ext, lab, src, mod))
            return
        for k, x in v.items():
            if k != '_id':
                walk(x, k, ext, src, mod)
    elif isinstance(v, list):
        for x in v:
            walk(x, lab, ext, src, mod)


def do(ext, data, src, mod):
    try:
        ty, root = gff.load(data, 'latin-1')
    except Exception:
        return
    walk(root, '', ext, src, mod)


for p in sorted(glob.glob(os.path.join(G, r'data\mod\*.mod'))) + sorted(glob.glob(os.path.join(G, r'data\hk\*.hak'))) + \
        sorted(glob.glob(os.path.join(G, r'data\nwm\*.nwm'))):
    mn = os.path.splitext(os.path.basename(p))[0]
    for rr, t, d in keybif.Erf(p).items():
        x = keybif.ext(t)
        if x in GFFEXT:
            do(x, d, '%s.%s' % (rr, x), mn)
for keyf in ('nwn_base.key', 'nwn_retail.key'):
    k = keybif.Key(os.path.join(G, 'data', keyf))
    for rr, t, rid in k.res:
        x = keybif.ext(t)
        if x in GFFEXT:
            do(x, keybif.read_bif(k.bif_path(rid >> 20), rid & 0xFFFFF), '%s.%s' % (rr, x), 'base')

tot = hit = 0
miss = []
lang = collections.Counter()
for b, sid, ext, lab, src, mod in rows:
    lang[sid] += 1
    if not b.strip() or not re.search(rb'[A-Za-z]{2}', b):
        continue
    if lab == 'Mod_Name':
        continue    # 冒険の名前はわざと英語のまま（セーブのファイル名に使われる）
    tot += 1
    if sid == 0 and b in keys:
        hit += 1
    else:
        miss.append((b, sid, ext, lab, src, mod))

print('sub ids', dict(lang))
print('texts', tot, 'hit', hit, 'miss', len(miss))
by = collections.Counter((m[5], m[1]) for m in miss)
for (mod, sid), n in by.most_common(40):
    print('  %-45s lang%-3d %d' % (mod, sid, n))
uniq = collections.OrderedDict()
for b, sid, ext, lab, src, mod in miss:
    uniq.setdefault((b, sid), []).append('%s/%s:%s' % (mod, src, lab))
with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    for (b, sid), where in uniq.items():
        s = b.decode('cp1252', errors='replace').replace('\\', '\\\\').replace('\r', '\\r').replace('\n', '\\n').replace('\t', '\\t')
        f.write('%d\t%s\t%d\t%s\n' % (sid, s, len(where), ' '.join(where[:3])))
print('unique misses', len(uniq), '->', OUT)
