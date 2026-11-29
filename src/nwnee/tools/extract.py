"""dialog.tlk の全文と、その文がどこで使われるか（会話の並び・2DA・品物など）を集める。
出力:
  pool/tlk_en.tsv        strref <TAB> 英文（\\n などで逃がす）
  pool/usage.tsv         strref <TAB> 種類 <TAB> 出どころ
  pool/dlg.json          会話ごとの節点の並び
  pool/names.json        生き物の tag/resref → 名前、会話 → 持ち主
"""
import os, sys, json, glob, re, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif, gff, tlk

G = keybif.GAME
OUT = os.path.join(os.path.dirname(__file__), '..', 'pool')
os.makedirs(OUT, exist_ok=True)


def esc(s):
    return s.replace('\\', '\\\\').replace('\t', '\\t').replace('\r', '\\r').replace('\n', '\\n')


lang, ents = tlk.read(os.path.join(G, r'lang\en\data\dialog.tlk'))
NT = len(ents)


def T(ref):
    if ref is None or ref < 0 or ref >= NT:
        return ''
    return ents[ref]['text']


def locref(v):
    if isinstance(v, dict) and '_loc' in v:
        r = v['_loc']
        if r is not None and 0 <= r < 0x01000000:
            return r
    return -1


def loctext(v):
    if not isinstance(v, dict) or '_loc' not in v:
        return ''
    r = locref(v)
    if r >= 0:
        return T(r)
    return v['subs'].get(0, '') or ''


usage = collections.defaultdict(list)   # strref -> [(kind, src)]
names = {'tag': {}, 'resref': {}, 'conv_owner': collections.defaultdict(list)}
dlgs = []


def add_use(ref, kind, src):
    if 0 <= ref < NT:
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
    """構造の中の全ての LocString を拾う（種類は既定の kind）"""
    if isinstance(v, dict):
        if '_loc' in v:
            add_use(locref(v), kind, src)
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
        node = (E if kind == 'E' else R)[idx] if idx < len((E if kind == 'E' else R)) else None
        if node is None:
            return
        txt = node.get('Text')
        ref = locref(txt)
        emb = '' if ref >= 0 else (txt['subs'].get(0, '') if isinstance(txt, dict) else '')
        order.append({'k': kind, 'i': idx, 'd': depth, 'ref': ref, 'emb': emb,
                      'spk': (node.get('Speaker') or '') if kind == 'E' else ''})
        kids = node.get('RepliesList' if kind == 'E' else 'EntriesList') or []
        for c in kids:
            if c.get('IsChild'):
                continue
            visit('R' if kind == 'E' else 'E', c.get('Index', 0), depth + 1)

    for s in S:
        visit('E', s.get('Index', 0), 0)
    # 取り残し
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


def handle_gff(ext, data, src):
    try:
        ty, root = gff.load(data)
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


GFFEXT = set(GFF_KINDS) | {'dlg', 'jrl', 'git', 'itp', 'fac', 'utg'}


def handle_2da(data, src):
    lines = data.decode('latin-1', errors='replace').splitlines()
    if len(lines) < 3:
        return
    hdr = lines[2].split()
    for ln in lines[3:]:
        cols = ln.split()
        if not cols:
            continue
        row = cols[0]
        for ci, v in enumerate(cols[1:]):
            if ci >= len(hdr):
                break
            col = hdr[ci]
            if re.fullmatch(r'\d+', v) and re.search(r'(?i)name|desc|strref|label|tlk|text|tooltip|plural|lower|abbrev|gamestr|str', col):
                r = int(v)
                if 0 < r < NT:
                    add_use(r, '2da', '%s:%s' % (src, col))


# 基本資源
for keyf in ('nwn_base.key', 'nwn_retail.key'):
    k = keybif.Key(os.path.join(G, 'data', keyf))
    for rr, t, rid in k.res:
        e = keybif.ext(t)
        if e not in GFFEXT and e != '2da':
            continue
        d = keybif.read_bif(k.bif_path(rid >> 20), rid & 0xFFFFF)
        src = 'base:%s.%s' % (rr, e)
        if e == '2da':
            handle_2da(d, src)
        else:
            handle_gff(e, d, src)

# モジュール・hak
mods = sorted(glob.glob(os.path.join(G, r'data\nwm\*.nwm'))) + sorted(glob.glob(os.path.join(G, r'data\mod\*.mod'))) + \
       sorted(glob.glob(os.path.join(G, r'data\hk\*.hak')))
for p in mods:
    mn = os.path.splitext(os.path.basename(p))[0]
    e = keybif.Erf(p)
    for rr, t, d in e.items():
        x = keybif.ext(t)
        src = '%s:%s.%s' % (mn, rr, x)
        if x == '2da':
            handle_2da(d, src)
        elif x in GFFEXT:
            handle_gff(x, d, src)

with open(os.path.join(OUT, 'tlk_en.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for i, e in enumerate(ents):
        if e['text']:
            f.write('%d\t%s\n' % (i, esc(e['text'])))
with open(os.path.join(OUT, 'usage.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for r in sorted(usage):
        for kind, src in usage[r]:
            f.write('%d\t%s\t%s\n' % (r, kind, src))
json.dump(dlgs, open(os.path.join(OUT, 'dlg.json'), 'w', encoding='utf-8'), ensure_ascii=False)
names['conv_owner'] = dict(names['conv_owner'])
json.dump(names, open(os.path.join(OUT, 'names.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('strings', sum(1 for e in ents if e['text']), 'used', len(usage), 'dlgs', len(dlgs))
