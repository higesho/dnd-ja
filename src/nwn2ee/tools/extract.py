"""NWN2: TLK の全文と、その文がどこで使われるか（会話の並び・2DA・品物など）を集める。
番号: dialog.tlk（dialogee.tlk の上書きを当てたもの）は strref そのまま、westgate.tlk は 0x01000000 + n
出力:
  pool/tlk_en.tsv        番号 <TAB> 英文（\\n などで逃がす）
  pool/usage.tsv         番号 <TAB> 種類 <TAB> 出どころ
  pool/dlg.json          会話ごとの節点の並び
  pool/names.json        生き物の tag/resref → 名前、会話 → 持ち主
  pool/emb_raw.json      埋め込みの英文（言語 0）[出どころ, 種類, 英文]
"""
import os, sys, json, glob, re, zipfile, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif, gff, tlk

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
OUT = os.path.join(os.path.dirname(__file__), '..', 'pool')
os.makedirs(OUT, exist_ok=True)
WG = 0x01000000


def esc(s):
    return s.replace('\\', '\\\\').replace('\t', '\\t').replace('\r', '\\r').replace('\n', '\\n')


_, dents = tlk.read(os.path.join(G, r'localization\english\dialog.tlk'), 'utf-8')
_, eents = tlk.read(os.path.join(G, r'localization\english\dialogee.tlk'), 'utf-8')
_, wents = tlk.read(os.path.join(G, r'tlk\westgate.tlk'), 'utf-8')
EN = {}
for i, e in enumerate(dents):
    if e['text']:
        EN[i] = e['text']
for i, e in enumerate(eents):
    if e['text'].strip():
        EN[i] = e['text']
for i, e in enumerate(wents):
    if e['text']:
        EN[WG + i] = e['text']


def T(ref):
    return EN.get(ref, '')


def locref(v):
    if isinstance(v, dict) and '_loc' in v:
        r = v['_loc']
        if r is not None and r in EN:
            return r
    return -1


def loctext(v):
    if not isinstance(v, dict) or '_loc' not in v:
        return ''
    emb = v['subs'].get(0, '') or ''
    if emb.strip():
        return emb
    r = locref(v)
    return T(r) if r >= 0 else ''


usage = collections.defaultdict(list)
names = {'tag': {}, 'resref': {}, 'conv_owner': collections.defaultdict(list)}
dlgs = []
emb = []


def add_use(ref, kind, src):
    if ref in EN:
        usage[ref].append((kind, src))


GFF_KINDS = {
    'utc': [('FirstName', 'utc_first'), ('LastName', 'utc_last'), ('Description', 'utc_desc')],
    'uti': [('LocalizedName', 'uti_name'), ('Description', 'uti_desc'), ('DescIdentified', 'uti_descid')],
    'utp': [('LocName', 'utp_name'), ('Description', 'utp_desc')],
    'utd': [('LocName', 'utd_name'), ('Description', 'utd_desc')],
    'utm': [('LocName', 'utm_name')],
    'utt': [('LocalizedName', 'utt_name')],
    'ute': [('LocalizedName', 'ute_name')],
    'uts': [('LocName', 'uts_name')],
    'utw': [('LocalizedName', 'utw_name'), ('Description', 'utw_desc'), ('MapNote', 'utw_note')],
    'are': [('Name', 'are_name')],
    'ifo': [('Mod_Name', 'ifo_name'), ('Mod_Description', 'ifo_desc')],
}


def walk_locs(v, src, kind):
    if isinstance(v, dict):
        if '_loc' in v:
            add_use(locref(v), kind, src)
            s = v['subs'].get(0, '') or ''
            if s.strip():
                emb.append((src, kind, s))
            return
        for k, x in v.items():
            if k != '_id':
                walk_locs(x, src, kind)
    elif isinstance(v, list):
        for x in v:
            walk_locs(x, src, kind)


def handle_creature(root, src):
    nm = (loctext(root.get('FirstName')) + ' ' + loctext(root.get('LastName'))).strip()
    tag = (root.get('Tag') or '').lower()
    rr = (root.get('TemplateResRef') or '').lower()
    if nm:
        if tag:
            names['tag'].setdefault(tag, nm)
        if rr:
            names['resref'].setdefault(rr, nm)
        conv = (root.get('Conversation') or '').lower()
        if conv and nm not in names['conv_owner'][conv]:
            names['conv_owner'][conv].append(nm)


def handle_dlg(root, src):
    E = root.get('EntryList') or []
    R = root.get('ReplyList') or []
    S = root.get('StartingList') or []
    order = []
    seen = set()

    def visit(kind, idx, depth):
        key = (kind, idx)
        if key in seen:
            return
        seen.add(key)
        L = E if kind == 'E' else R
        if idx >= len(L):
            return
        node = L[idx]
        txt = node.get('Text')
        ref = locref(txt)
        e = (txt['subs'].get(0, '') or '') if isinstance(txt, dict) and '_loc' in txt else ''
        order.append({'k': kind, 'i': idx, 'd': depth, 'ref': ref, 'emb': e,
                      'spk': (node.get('Speaker') or '') if kind == 'E' else ''})
        if e.strip():
            emb.append((src, 'dlg_' + ('npc' if kind == 'E' else 'pc'), e))
        for c in node.get('RepliesList' if kind == 'E' else 'EntriesList') or []:
            if c.get('IsChild'):
                continue
            visit('R' if kind == 'E' else 'E', c.get('Index', 0), depth + 1)

    for s in S:
        visit('E', s.get('Index', 0), 0)
    for i in range(len(E)):
        visit('E', i, 0)
    for i in range(len(R)):
        visit('R', i, 0)
    dlgs.append({'src': src, 'nodes': order})
    for n in order:
        add_use(n['ref'], 'dlg_' + ('npc' if n['k'] == 'E' else 'pc'), src)


def handle_jrl(root, src):
    for cat in root.get('Categories') or []:
        add_use(locref(cat.get('Name')), 'jrl_title', src + ':' + (cat.get('Tag') or ''))
        for e in cat.get('EntryList') or []:
            add_use(locref(e.get('Text')), 'jrl_entry', src + ':' + (cat.get('Tag') or ''))
    walk_locs(root, src, 'jrl_other')


def handle_gff(ext, data, src):
    try:
        ty, root = gff.load(data, 'cp1252')
    except Exception as e:
        print('ERR', src, e)
        return
    if ext == 'dlg':
        handle_dlg(root, src)
        return
    if ext == 'jrl':
        handle_jrl(root, src)
        return
    if ext == 'utc':
        handle_creature(root, src)
    if ext == 'git':
        for c in root.get('Creature List') or []:
            handle_creature(c, src)
        walk_locs(root, src, 'git')
        return
    if ext in GFF_KINDS:
        for fld, kind in GFF_KINDS[ext]:
            if fld in root:
                add_use(locref(root[fld]), kind, src)
        walk_locs(root, src, ext + '_other')
        return
    walk_locs(root, src, ext)


def handle_2da(data, src):
    lines = data.decode('latin-1', errors='replace').splitlines()
    if len(lines) < 3:
        return
    hdr = lines[2].split()
    for ln in lines[3:]:
        cols = ln.split()
        if not cols:
            continue
        for ci, v in enumerate(cols[1:]):
            if ci >= len(hdr):
                break
            col = hdr[ci]
            if re.fullmatch(r'\d+', v) and re.search(r'(?i)name|desc|strref|label|tlk|text|tooltip|plural|lower|abbrev|gamestr|str|title|help', col):
                add_use(int(v), '2da', '%s:%s' % (src, col))


def ext_of(name, data):
    x = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
    return x


def handle(name, data, src):
    x = ext_of(name, data)
    if x == '2da':
        handle_2da(data, src)
    elif len(data) > 56 and data[4:8] in (b'V3.2', b'V3.3'):
        if not x or x not in ('dlg', 'jrl', 'utc', 'git') and x not in GFF_KINDS:
            x = data[:4].decode('latin-1').strip().lower()
        handle_gff(x, data, src)


SKIP = ('.mdb', '.dds', '.tga', '.wav', '.gr2', '.sef', '.pfx', '.nss', '.ncs', '.mdl', '.lip', '.fxa',
        '.xml', '.ogg', '.bmu', '.spt', '.trx', '.pwc', '.mp3', '.ndb', '.gfx', '.jpg', '.png', '.fx', '.bik')

# データの zip
for p in sorted(glob.glob(os.path.join(G, 'data', '*.zip')) + glob.glob(os.path.join(G, 'enhanced', 'data', '*.zip'))):
    zn = os.path.splitext(os.path.basename(p))[0]
    z = zipfile.ZipFile(p)
    for n in z.namelist():
        if n.lower().endswith(SKIP) or n.endswith('/'):
            continue
        handle(n.split('/')[-1], z.read(n), 'data:%s/%s' % (zn, n.split('/')[-1]))

# キャンペーン
for d in sorted(glob.glob(os.path.join(G, 'campaigns', '*'))):
    cn = os.path.basename(d)
    for p in sorted(glob.glob(os.path.join(d, '*'))):
        if os.path.isfile(p) and not p.lower().endswith(SKIP):
            handle(os.path.basename(p), open(p, 'rb').read(), 'cam:%s/%s' % (cn, os.path.basename(p)))

# 冒険・hak
mods = sorted(glob.glob(os.path.join(G, 'modules', '*.mod'))) + sorted(glob.glob(os.path.join(G, 'enhanced', 'modules', '*.mod'))) + \
    sorted(glob.glob(os.path.join(G, 'hak', '*.hak'))) + sorted(glob.glob(os.path.join(G, 'enhanced', 'hak', '*.hak')))
for p in mods:
    mn = os.path.splitext(os.path.basename(p))[0]
    try:
        e = keybif.Erf(p)
    except Exception as ex:
        print('ERF?', p, ex)
        continue
    with open(p, 'rb') as f:
        for rr, t, off, size in e.ents:
            x = keybif.ext(t)
            if x in ('nss', 'ncs', 'mdb', 'dds', 'tga', 'wav', 'gr2', 'sef', 'pfx', 'trx'):
                continue
            f.seek(off)
            handle('%s.%s' % (rr, x), f.read(size), '%s:%s.%s' % (mn, rr, x))
    # 冒険の中のフォルダ形式は無し

with open(os.path.join(OUT, 'tlk_en.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for i in sorted(EN):
        f.write('%d\t%s\n' % (i, esc(EN[i])))
with open(os.path.join(OUT, 'usage.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for r in sorted(usage):
        for kind, src in usage[r]:
            f.write('%d\t%s\t%s\n' % (r, kind, src))
json.dump(dlgs, open(os.path.join(OUT, 'dlg.json'), 'w', encoding='utf-8'), ensure_ascii=False)
names['conv_owner'] = dict(names['conv_owner'])
json.dump(names, open(os.path.join(OUT, 'names.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
json.dump(emb, open(os.path.join(OUT, 'emb_raw.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print('strings', len(EN), 'used', len(usage), 'dlgs', len(dlgs), 'emb', len(emb))
