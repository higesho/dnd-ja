"""台本（.ncs）の文字列定数のうち、画面に出そうな英文を集めて束 S*.tsv にする（pool/ncs.tsv に 番号<TAB>英文）
  extract_ncs.py          束を作る
  extract_ncs.py build    out/S*.tsv の訳で bin/win32/nwnjp/ncs.tsv（英文<TAB>訳）を書く
"""
import os, sys, re, glob, struct
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import keybif
from unify_ja import finish

G = keybif.GAME
TARGET = 3200
MAXLINES = 420


def esc(s):
    return s.replace('\\', '\\\\').replace('\t', '\\t').replace('\r', '\\r').replace('\n', '\\n')


def strings(d):
    out = []
    i = 13
    n = len(d)
    while i < n - 3:
        if d[i] == 0x04 and d[i + 1] == 0x05:
            ln = struct.unpack('>H', d[i + 2:i + 4])[0]
            out.append(d[i + 4:i + 4 + ln].decode('cp1252', 'replace'))
            i += 4 + ln
        else:
            i += 1
    return out


def looks_text(s):
    t = s.strip()
    if len(t) < 4 or not re.search(r'[A-Za-z]', t):
        return False
    if re.fullmatch(r'[\w\-\.]+', t):        # 識別子・タグ・ファイル名
        return False
    if not re.search(r'[a-z]{2,}', t):
        return False
    if re.search(r'\b(nw_|x[0-9]_|os_|sg_|km_|ww_)\w+\(', t):
        return False
    return bool(re.search(r"[A-Za-z]{2,}[ ,.!?']", t) or ' ' in t)


if len(sys.argv) > 1 and sys.argv[1] == 'build':
    ids = {}
    for pf in ('ncs.tsv', 'ncs_dlc.tsv', 'ncs_base.tsv', 'ncs_dlc2.tsv', 'ncs_var.tsv', 'ncs_id2da.tsv'):
        if not os.path.exists(os.path.join(POOL, pf)):
            continue
        for ln in open(os.path.join(POOL, pf), encoding='utf-8'):
            a = ln.rstrip('\n').split('\t', 1)
            ids[int(a[0])] = a[1]
    ja = {}
    for p in sorted(glob.glob(os.path.join(OUTD, 'S*.tsv'))) + sorted(glob.glob(os.path.join(OUTD, 'U*.tsv'))) + sorted(glob.glob(os.path.join(OUTD, 'V*.tsv'))) + sorted(glob.glob(os.path.join(OUTD, 'Y*.tsv'))):
        for ln in open(p, encoding='utf-8-sig'):
            a = ln.rstrip('\n').split('\t', 1)
            if len(a) == 2 and a[0].strip().isdigit():
                ja[int(a[0])] = a[1].rstrip(chr(13))

    def keep_space(e, t):
        # 前後の文字列とつなげて出すので、英文の先頭・末尾の空白にそろえる
        t = t.strip()
        lead = e[:len(e) - len(e.lstrip(' '))]
        trail = e[len(e.rstrip(' ')):]
        return lead + t + trail
    ja = {i: keep_space(ids[i], finish(ids[i], t)) for i, t in ja.items() if i in ids}
    outp = os.path.join(G, r'bin\win32\nwnjp\ncs.tsv')
    n = 0
    with open(outp, 'w', encoding='utf-8', newline='\n') as f:
        done = set()
        for i, e in ids.items():
            if i in ja and ja[i] != e:
                f.write('%s\t%s\n' % (e, ja[i]))
                done.add(e)
                n += 1
        # v1.8 で足した文（英文<TAB>訳。台本で画面に出る短い文・決まり文句）
        addp = os.path.join(G, r'jp_work\translation\ncs_add.tsv')
        if os.path.exists(addp):
            for ln in open(addp, encoding='utf-8-sig'):
                a = ln.rstrip('\r\n').split('\t')
                if len(a) >= 2 and a[0] and not a[0].startswith('#') and a[0] not in done:
                    f.write('%s\t%s\n' % (a[0], a[1]))
                    done.add(a[0])
                    n += 1
    print('wrote', outp, n)
    sys.exit()

blocks = []
mods = sorted(glob.glob(os.path.join(G, r'data\mod\*.mod'))) + sorted(glob.glob(os.path.join(G, r'data\hk\*.hak'))) + \
    sorted(glob.glob(os.path.join(G, r'data\nwm\*.nwm')))
for p in mods:
    mn = os.path.splitext(os.path.basename(p))[0]
    for rr, t, d in sorted(keybif.Erf(p).items()):
        if keybif.ext(t) != 'ncs':
            continue
        rows = [s for s in strings(d) if looks_text(s)]
        if rows:
            blocks.append(('# 台本 %s（%s）' % (rr, mn), rows))

seen = {}
nid = 0
cblocks = []
for head, rows in blocks:
    out = []
    for s in rows:
        k = esc(s)
        if k in seen:
            continue
        nid += 1
        seen[k] = nid
        out.append((nid, '台本の文', k))
    if out:
        cblocks.append((head, out))

chunks, cur, curw, curl = [], [], 0, 0
for head, rows in cblocks:
    part = []
    for row in rows:
        w = len(row[2].split()) + 1
        if (cur or part) and (curw + w > TARGET or curl >= MAXLINES):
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
if cur:
    chunks.append(cur)
for p in glob.glob(os.path.join(CHUNKS, 'S*.tsv')):
    os.remove(p)
ref = load_ref_gloss()
for k, ck in enumerate(chunks):
    name = 'S%03d' % (k + 1)
    alltext = []
    with open(os.path.join(CHUNKS, name + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('# 台本の中の文字列。前後の文字列や数値とつなげて表示されることがある（先頭・末尾の空白や句読点は残す）。'
                '人に見せない内部の印・デバッグ用の文は英語のまま写す\n')
        for head, part in ck:
            f.write(head + '\n')
            for r, kind, t in part:
                f.write('%d\t%s\t%s\n' % (r, kind, t))
                alltext.append(t)
    write_gloss(name, ' '.join(alltext), ref)
with open(os.path.join(POOL, 'ncs.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for k, i in seen.items():
        f.write('%d\t%s\n' % (i, k))
print('chunks', len(chunks), 'texts', nid, 'words', sum(len(t.split()) for ck in chunks for _, p in ck for _, _, t in p))
