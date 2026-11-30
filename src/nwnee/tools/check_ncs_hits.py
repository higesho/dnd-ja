"""すべての台本（冒険の .ncs と基本データの .ncs）の文字列定数のうち、画面に出そうなもの（extract_ncs.looks_text）を集め、
nwnjp\\ncs.tsv の訳が当たるか（UTF-8 の鍵とその cp1252 の形）を試す。
  当たらないもののうち、pool/ncs.tsv にあるもの = 訳す人が英語のまま残したもの（内部の印など）
  pool にも無いもの = 集める対象から漏れていたもの
translation/report_ncs_miss.tsv に書く。
"""
import os, sys, glob, re, struct, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif

G = keybif.GAME
OUT = os.path.join(G, r'jp_work\translation\report_ncs_miss.tsv')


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


def strings(d):
    out = []
    i = 13
    n = len(d)
    while i < n - 3:
        if d[i] == 0x04 and d[i + 1] == 0x05:
            ln = struct.unpack('>H', d[i + 2:i + 4])[0]
            out.append(d[i + 4:i + 4 + ln])
            i += 4 + ln
        else:
            i += 1
    return out


def looks_text(t):
    t = t.strip()
    if len(t) < 4 or not re.search(r'[A-Za-z]', t):
        return False
    if re.fullmatch(r'[\w\-\.]+', t):
        return False
    if not re.search(r'[a-z]{2,}', t):
        return False
    if re.search(r'\b(nw_|x[0-9]_|os_|sg_|km_|ww_)\w+\(', t):
        return False
    return bool(re.search(r"[A-Za-z]{2,}[ ,.!?']", t) or ' ' in t)


def keyset(path, col=0):
    s = set()
    for ln in open(path, encoding='utf-8'):
        a = ln.rstrip('\n').split('\t')
        if len(a) <= col:
            continue
        k = unesc(a[col])
        s.add(k.encode('utf-8'))
        try:
            s.add(k.encode('cp1252'))
        except UnicodeEncodeError:
            pass
    return s


tr = keyset(os.path.join(G, r'bin\win32\nwnjp\ncs.tsv'))
pool = set()
for pf in ('ncs.tsv', 'ncs_dlc.tsv', 'ncs_base.tsv'):
    p = os.path.join(G, r'jp_work\pool', pf)
    if os.path.exists(p):
        pool |= keyset(p, 1)

found = collections.OrderedDict()   # 元のバイト -> 出どころ
for p in sorted(glob.glob(os.path.join(G, r'data\mod\*.mod'))) + sorted(glob.glob(os.path.join(G, r'data\hk\*.hak'))) + \
        sorted(glob.glob(os.path.join(G, r'data\nwm\*.nwm'))):
    mn = os.path.splitext(os.path.basename(p))[0]
    for rr, t, d in keybif.Erf(p).items():
        if keybif.ext(t) == 'ncs':
            for b in strings(d):
                found.setdefault(b, []).append('%s/%s' % (mn, rr))
for keyf in ('nwn_base.key', 'nwn_retail.key'):
    k = keybif.Key(os.path.join(G, 'data', keyf))
    for rr, t, rid in k.res:
        if keybif.ext(t) == 'ncs':
            for b in strings(keybif.read_bif(k.bif_path(rid >> 20), rid & 0xFFFFF)):
                found.setdefault(b, []).append('base/%s' % rr)

cnt = collections.Counter()
rows = []
for b, where in found.items():
    s = b.decode('cp1252', 'replace')
    if not looks_text(s):
        continue
    if b in tr:
        cnt['hit'] += 1
        continue
    kind = 'kept' if b in pool else 'notcollected'
    cnt[kind] += 1
    rows.append((kind, s, where))
print(dict(cnt))
with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    for kind, s, where in sorted(rows, key=lambda r: (r[0], r[2][0])):
        e = s.replace('\\', '\\\\').replace('\r', '\\r').replace('\n', '\\n').replace('\t', '\\t')
        f.write('%s\t%s\t%d\t%s\n' % (kind, e, len(where), ' '.join(sorted(set(where))[:4])))
print('->', OUT)
