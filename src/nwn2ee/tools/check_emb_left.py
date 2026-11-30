"""冒険・キャンペーン・データに埋め込まれた英文（LocString の言語 0）が、いまの日本語化で置き換わるかを全件調べる。
置き換わる = キャンペーンのフォルダの GFF か modpatch のある冒険で、emb.tsv に訳がある。
translation/report_emb_left.tsv に 出どころ<TAB>資源<TAB>欄<TAB>strref<TAB>訳の有無<TAB>英文 を書く。
"""
import os, sys, glob, zipfile, collections
sys.path.insert(0, os.path.dirname(__file__))
import gff, keybif

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
W = os.path.join(G, 'jp_work')
OUT = os.path.join(W, 'translation', 'report_emb_left.tsv')
PATCHED = set(os.listdir(os.path.join(W, 'nwn2jp_dev', 'modpatch')))
GFFEXT = {'dlg', 'utc', 'uti', 'utm', 'jrl', 'cam', 'are', 'ifo', 'utp', 'utd', 'git', 'utt', 'utw', 'uts', 'ute', 'gic', 'fac', 'itp', 'ult', 'upe', 'utr'}

M = set()
for ln in open(os.path.join(W, 'translation', 'emb.tsv'), encoding='utf-8'):
    ln = ln.rstrip('\n')
    if ln and not ln.startswith('#') and '\t' in ln:
        M.add(ln.split('\t', 1)[0].replace('\\n', '\n'))


def sources():
    for p in sorted(glob.glob(os.path.join(G, 'modules', '*.mod'))):
        mn = os.path.splitext(os.path.basename(p))[0]
        for rr, t, d in keybif.Erf(p).items():
            yield 'mod', mn, '%s.%s' % (rr, keybif.ext(t)), d
    for p in sorted(glob.glob(os.path.join(G, 'campaigns', '*', '*'))):
        if os.path.isfile(p):
            yield 'cam', os.path.basename(os.path.dirname(p)), os.path.basename(p), open(p, 'rb').read()
    for p in sorted(glob.glob(os.path.join(G, 'data', '*.zip')) + glob.glob(os.path.join(G, 'enhanced', 'data', '*.zip'))):
        z = zipfile.ZipFile(p)
        for n in z.namelist():
            if n.rsplit('.', 1)[-1].lower() in GFFEXT:
                yield 'zip', os.path.basename(p), n, z.read(n)


rows = []
for kind, src, name, d in sources():
    if name.rsplit('.', 1)[-1].lower() not in GFFEXT or len(d) < 56 or d[4:8] not in (b'V3.2', b'V3.3'):
        continue
    try:
        ty, root = gff.load(d, 'utf-8')
    except Exception:
        continue

    def walk(v, lab, top=''):
        if isinstance(v, dict):
            if '_loc' in v:
                s = v['subs'].get(0, '') or ''
                if s.strip():
                    k = s.replace('\r\n', '\n')
                    has = k in M or k.rstrip() in M
                    applied = has and (kind == 'cam' or (kind == 'mod' and src in PATCHED))
                    rows.append((kind, src, name, (top + '/' if top else '') + lab, v['_loc'], has, applied, s))
                return
            for k2, x in v.items():
                if k2 != '_id':
                    walk(x, k2, top if top else (k2 if isinstance(x, list) else ''))
        elif isinstance(v, list):
            for x in v:
                walk(x, lab, top)
    walk(root, '')

c = collections.Counter()
for r in rows:
    c[(r[0], r[1], 'applied' if r[6] else ('has-tr' if r[5] else 'no-tr'))] += 1
for k in sorted(c):
    print(k, c[k])
with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    for kind, src, name, lab, ref, has, applied, s in rows:
        if applied:
            continue
        f.write('%s:%s\t%s\t%s\t%d\t%s\t%s\n' % (kind, src, name, lab, ref if ref != 0xFFFFFFFF else -1,
                                                  'tr' if has else '-', s.replace('\r', '').replace('\n', '\\n')[:300]))
print('->', OUT)
