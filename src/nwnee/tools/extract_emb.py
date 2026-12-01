"""冒険（.mod/.nwm/.hak）と基本資源の GFF に埋め込まれた英文（LocString の言語 0 の文）を集め、訳の束 E*.tsv を作る。
  extract_emb.py          束を作る（pool/emb.tsv に 番号<TAB>英文）
  extract_emb.py build    out/E*.tsv の訳で bin/win32/nwnjp/emb.tsv（英文<TAB>訳）を書く
同じ英文は 1 度だけ。dialog.tlk の訳と同じ英文は tlk の訳を使う（束に入れない）。
"""
import os, sys, re, glob, json, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import keybif, gff
from unify_ja import finish

G = keybif.GAME
TARGET = 3200
MAXLINES = 420


def esc(s):
    return s.replace('\\', '\\\\').replace('\t', '\\t').replace('\r', '\\r').replace('\n', '\\n')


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


def emb_of(v):
    if isinstance(v, dict) and '_loc' in v:
        s = v['subs'].get(0, '') or ''
        return s if s.strip() else ''
    return ''


LABEL = {'FirstName': '人物名', 'LastName': '人物の姓', 'Description': '説明', 'LocalizedName': '名前',
         'DescIdentified': '品物の説明', 'LocName': '名前', 'Name': '名前', 'MapNote': '地図の印',
         'Mod_Name': '冒険の名前', 'Mod_Description': '冒険の説明', 'Text': '文'}
EXTL = {'utc': '人物', 'uti': '品物', 'utp': '置物', 'utd': '扉', 'utm': '店', 'are': '地域', 'git': '置かれた物',
        'utw': '目印', 'utt': '仕掛け', 'ute': '出現点', 'uts': '音', 'ifo': '冒険', 'jrl': '日誌', 'itp': '一覧',
        'fac': '勢力', 'utg': '?'}
GFFEXT = set(EXTL) | {'dlg'}


def collect():
    blocks = []   # (見出し, [(種類, 英文)])

    def do_gff(ext, data, src, mod):
        try:
            ty, root = gff.load(data)
        except Exception as e:
            return
        if ext == 'dlg':
            E = root.get('EntryList') or []
            R = root.get('ReplyList') or []
            seen = set()
            rows = []

            def visit(kind, idx):
                if (kind, idx) in seen:
                    return
                seen.add((kind, idx))
                L = E if kind == 'E' else R
                if idx >= len(L):
                    return
                node = L[idx]
                t = emb_of(node.get('Text'))
                if t:
                    rows.append(('N:' + (node.get('Speaker') or '?') if kind == 'E' else 'P', t))
                for c in node.get('RepliesList' if kind == 'E' else 'EntriesList') or []:
                    if not c.get('IsChild'):
                        visit('R' if kind == 'E' else 'E', c.get('Index', 0))
            for s in root.get('StartingList') or []:
                visit('E', s.get('Index', 0))
            for i in range(len(E)):
                visit('E', i)
            for i in range(len(R)):
                visit('R', i)
            if rows:
                blocks.append(('# 会話 %s（%s）' % (src, mod), rows))
            return
        rows = []

        def walk(v, key):
            if isinstance(v, dict):
                if '_loc' in v:
                    t = emb_of(v)
                    if t:
                        rows.append(('%s:%s' % (EXTL.get(ext, ext), LABEL.get(key, key)), t))
                    return
                for k, x in v.items():
                    if k != '_id':
                        walk(x, k)
            elif isinstance(v, list):
                for x in v:
                    walk(x, key)
        walk(root, '')
        if rows:
            blocks.append(('# %s %s（%s）' % (EXTL.get(ext, ext), src, mod), rows))

    mods = sorted(glob.glob(os.path.join(G, r'data\mod\*.mod'))) + sorted(glob.glob(os.path.join(G, r'data\hk\*.hak'))) + \
        sorted(glob.glob(os.path.join(G, r'data\nwm\*.nwm')))
    for p in mods:
        mn = os.path.splitext(os.path.basename(p))[0]
        e = keybif.Erf(p)
        items = sorted(e.items(), key=lambda x: (keybif.ext(x[1]) != 'ifo', keybif.ext(x[1]) != 'dlg', x[0]))
        for rr, t, d in items:
            x = keybif.ext(t)
            if x in GFFEXT:
                do_gff(x, d, '%s.%s' % (rr, x), mn)
    for keyf in ('nwn_base.key', 'nwn_retail.key'):
        k = keybif.Key(os.path.join(G, 'data', keyf))
        for rr, t, rid in k.res:
            x = keybif.ext(t)
            if x in GFFEXT:
                d = keybif.read_bif(k.bif_path(rid >> 20), rid & 0xFFFFF)
                do_gff(x, d, '%s.%s' % (rr, x), 'base')
    return blocks


if len(sys.argv) > 1 and sys.argv[1] == 'build':
    ids = {}
    for pf in ('emb.tsv', 'emb_dlc.tsv', 'emb_dlc2.tsv'):
        if not os.path.exists(os.path.join(POOL, pf)):
            continue
        for ln in open(os.path.join(POOL, pf), encoding='utf-8'):
            a = ln.rstrip('\n').split('\t', 1)
            ids[int(a[0])] = a[1]
    ja = {}
    for p in sorted(glob.glob(os.path.join(OUTD, 'E*.tsv'))) + sorted(glob.glob(os.path.join(OUTD, 'F*.tsv'))):
        for ln in open(p, encoding='utf-8-sig'):
            a = ln.rstrip('\n').split('\t', 1)
            if len(a) == 2 and a[0].strip().isdigit():
                ja[int(a[0])] = a[1].strip()
    ja = {i: finish(ids[i], t) for i, t in ja.items() if i in ids}
    # tlk の訳と同じ英文
    tl = {}
    if os.path.exists(os.path.join(TR, 'ja.tsv')):
        en = load_en()
        jt = read_tsv2(os.path.join(TR, 'ja.tsv'))
        for r, e in en.items():
            if str(r) in jt:
                tl.setdefault(e, jt[str(r)])
    same = json.load(open(os.path.join(POOL, 'emb_tlk.json'), encoding='utf-8'))
    # 冒険の名前（module.ifo の Mod_Name）は置き換えない。
    # ゲームはこの名前でセーブのファイル（<名前>.sav）を作るので、日本語にするとセーブで落ちる
    modnames = set()
    for p in sorted(glob.glob(os.path.join(G, r'data\mod\*.mod'))) + sorted(glob.glob(os.path.join(G, r'data\nwm\*.nwm'))):
        for rr, t, d in keybif.Erf(p).items():
            if keybif.ext(t) == 'ifo':
                try:
                    s = emb_of(gff.load(d)[1].get('Mod_Name'))
                except Exception:
                    s = ''
                if s:
                    modnames.add(esc(s))
    print('module names kept in English:', len(modnames))
    n = 0
    outp = os.path.join(G, r'bin\win32\nwnjp\emb.tsv')
    # 冒険の名前と同じ英文（地名・日誌の項目名など）の訳は emb_mn.tsv に分けて書く。
    # DLL は Mod_Name を読んでいる間は訳さないので、この見分けが効くときだけ emb_mn.tsv を使う
    mn = {}
    with open(outp, 'w', encoding='utf-8', newline='\n') as f:
        for i, e in ids.items():
            if e in modnames:
                if i in ja:
                    mn.setdefault(e, ja[i])
                continue
            if i in ja:
                f.write('%s\t%s\n' % (e, ja[i]))
                n += 1
        for e in same:
            if e in tl and e not in modnames:
                f.write('%s\t%s\n' % (e, tl[e]))
                n += 1
    # 冒険の名前以外の欄（地名・日誌の項目名など）にも出てくるものだけ
    other = set()
    for head, rows in collect():
        for kind, t in rows:
            if not kind.endswith(':' + LABEL['Mod_Name']):
                other.add(esc(t))
    mn = {e: j for e, j in mn.items() if e in other}
    with open(os.path.join(G, r'bin\win32\nwnjp\emb_mn.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for e, j in mn.items():
            f.write('%s\t%s\n' % (e, j))
    print('module-name texts -> emb_mn.tsv', len(mn), mn)
    print('wrote', outp, n, 'missing', len(ids) - sum(1 for i in ids if i in ja))
    sys.exit()

blocks = collect()
en = load_en()
tlk_texts = set(en.values())
seen = {}
same = set()
nid = 0
cblocks = []
for head, rows in blocks:
    out = []
    for kind, t in rows:
        k = esc(t)
        if k in tlk_texts:
            same.add(k)
            continue
        if k in seen:
            continue
        nid += 1
        seen[k] = nid
        out.append((nid, kind, k))
    if out:
        cblocks.append((head, out))

chunks = []
cur, curw, curl = [], 0, 0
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

for p in glob.glob(os.path.join(CHUNKS, 'E*.tsv')):
    os.remove(p)
ref = load_ref_gloss()
for k, ck in enumerate(chunks):
    name = 'E%03d' % (k + 1)
    alltext = []
    with open(os.path.join(CHUNKS, name + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for head, part in ck:
            f.write(head + '\n')
            for r, kind, t in part:
                f.write('%d\t%s\t%s\n' % (r, kind, t))
                alltext.append(t)
    write_gloss(name, ' '.join(alltext), ref)
with open(os.path.join(POOL, 'emb.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for k, i in seen.items():
        f.write('%d\t%s\n' % (i, k))
json.dump(sorted(same), open(os.path.join(POOL, 'emb_tlk.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print('chunks', len(chunks), 'texts', nid, 'same-as-tlk', len(same),
      'words', sum(len(t.split()) for ck in chunks for _, p in ck for _, _, t in p))
