"""あとから入れたプレミアムモジュール（ダガーフォードの闇・ソード・コーストの海賊）の文を、前の束と別の番号で集める。
  extract_dlc.py names    名前の束 translation/chunks/TD*.tsv（人・地域・店・クエストの名前）
  extract_dlc.py          会話など埋め込みの文 E501〜（pool/emb_dlc.tsv）、台本の文 S501〜（pool/ncs_dlc.tsv）、
                          独自の TLK O*.tsv（pool/tlk_dlc.tsv）
前の pool/emb.tsv・ncs.tsv にある英文、dialog.tlk と同じ英文は入れない（もう訳がある）。
番号は埋め込み・台本とも 100001 から。訳は extract_emb.py build・extract_ncs.py build がいっしょに読む。
"""
import os, sys, re, glob, json
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import keybif, gff, tlk

G = keybif.GAME
TARGET = 3200
MAXLINES = 420
BASEID = 100000
FILES = [r'data\nwm\Neverwinter Nights - Darkness over Daggerford.nwm', r'data\hk\dodee_hf0_lib.hak',
         r'data\hk\dodee_dev.hak', r'data\hk\dodee_tno_addons.hak',
         r'data\nwm\Neverwinter Nights - Pirates of the Sword Coast.nwm', r'data\hk\potsc_top.hak',
         r'data\hk\potsc_resources.hak']
TLKS = ['ossian']
SHORT = {'Neverwinter Nights - Darkness over Daggerford': 'ダガーフォードの闇', 'dodee_hf0_lib': 'ダガーフォードの闇',
         'dodee_dev': 'ダガーフォードの闇', 'dodee_tno_addons': 'ダガーフォードの闇',
         'Neverwinter Nights - Pirates of the Sword Coast': 'ソード・コーストの海賊', 'potsc_top': 'ソード・コーストの海賊',
         'potsc_resources': 'ソード・コーストの海賊'}


def esc(s):
    return s.replace('\\', '\\\\').replace('\t', '\\t').replace('\r', '\\r').replace('\n', '\\n')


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
NAMEKEYS = {('人物', '人物名'), ('人物', '人物の姓'), ('地域', '名前'), ('店', '名前'), ('目印', '地図の印'),
            ('扉', '名前')}


def do_gff(ext, data, src, mod, blocks):
    try:
        ty, root = gff.load(data)
    except Exception:
        return
    if ext == 'dlg':
        E = root.get('EntryList') or []
        R = root.get('ReplyList') or []
        seen, rows = set(), []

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
    if ext == 'jrl':
        for cat in root.get('Categories') or []:
            t = emb_of(cat.get('Name'))
            if t:
                rows.append(('日誌:クエスト名', t))
            for en_ in cat.get('EntryList') or []:
                t = emb_of(en_.get('Text'))
                if t:
                    rows.append(('日誌:記録', t))
    else:
        walk(root, '')
    if rows:
        blocks.append(('# %s %s（%s）' % (EXTL.get(ext, ext), src, mod), rows))


def collect():
    emb, ncs = [], []
    import extract_ncs_lib as xn
    for f in FILES:
        p = os.path.join(G, f)
        mn = SHORT[os.path.splitext(os.path.basename(p))[0]]
        e = keybif.Erf(p)
        items = sorted(e.items(), key=lambda x: (keybif.ext(x[1]) != 'ifo', keybif.ext(x[1]) != 'jrl',
                                                 keybif.ext(x[1]) != 'dlg', x[0]))
        for rr, t, d in items:
            x = keybif.ext(t)
            if x in GFFEXT:
                do_gff(x, d, '%s.%s' % (rr, x), mn, emb)
            elif x == 'ncs':
                rows = [s for s in xn.strings(d) if xn.looks_text(s)]
                if rows:
                    ncs.append(('# 台本 %s（%s）' % (rr, mn), [('台本の文', s) for s in rows]))
    return emb, ncs


def old_texts(name):
    s = set()
    p = os.path.join(POOL, name)
    if os.path.exists(p):
        for ln in open(p, encoding='utf-8'):
            a = ln.rstrip('\n').split('\t', 1)
            if len(a) == 2:
                s.add(a[1])
    return s


def number(blocks, skip):
    seen, nid, out = {}, BASEID, []
    for head, rows in blocks:
        o = []
        for kind, t in rows:
            k = esc(t)
            if k in skip or k in seen:
                continue
            nid += 1
            seen[k] = nid
            o.append((nid, kind, k))
        if o:
            out.append((head, o))
    return seen, out


def chunkify(cblocks):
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
    return chunks


def write_chunks(prefix, start, chunks, ref, note=None):
    for p in [q for q in glob.glob(os.path.join(CHUNKS, prefix + '*.tsv')) if os.path.basename(q)[len(prefix):len(prefix)+1] in '56789' and os.path.basename(q)[len(prefix):len(prefix)+3].isdigit() and int(os.path.basename(q)[len(prefix):len(prefix)+3]) >= start]:
        os.remove(p)
    names = []
    for k, ck in enumerate(chunks):
        name = '%s%03d' % (prefix, start + k)
        alltext = []
        with open(os.path.join(CHUNKS, name + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
            if note:
                f.write(note + '\n')
            for head, part in ck:
                f.write(head + '\n')
                for r, kind, t in part:
                    f.write('%d\t%s\t%s\n' % (r, kind, t))
                    alltext.append(t)
        write_gloss(name, ' '.join(alltext), ref)
        names.append(name)
    return names


if __name__ == '__main__':
    emb, ncs = collect()
    en = load_en()
    tlk_texts = set(en.values())
    ref = load_ref_gloss()
    if len(sys.argv) > 1 and sys.argv[1] == 'names':
        rows, seen = [], set()
        for head, rs in emb:
            for kind, t in rs:
                k = tuple(kind.split(':', 1))
                if (k in NAMEKEYS or kind == '日誌:クエスト名') and len(t) <= 60 and '\n' not in t:
                    if t in seen or t in ref:
                        continue
                    seen.add(t)
                    rows.append((kind, t))
        N = 600
        for p in glob.glob(os.path.join(CHUNKS, 'TD*.tsv')):
            os.remove(p)
        for bi in range(0, len(rows), N):
            name = 'TD%02d' % (bi // N + 1)
            part = rows[bi:bi + N]
            with open(os.path.join(CHUNKS, name + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
                f.write('# 用語・名前の束（プレミアムモジュール「ダガーフォードの闇」「ソード・コーストの海賊」）。'
                        '種類の欄は出どころ（人物:人物名 は人や生き物の名、地域:名前 は場所の名、店:名前 は店の名）\n')
                for i, (k, t) in enumerate(part):
                    f.write('%d\t%s\t%s\n' % (bi + i + 1, k, t))
            write_gloss(name, ' '.join(t for _, t in part), ref)
        print('names', len(rows))
        sys.exit()

    # 埋め込みの文
    skip = old_texts('emb.tsv') | tlk_texts
    same = set(json.load(open(os.path.join(POOL, 'emb_tlk.json'), encoding='utf-8')))
    for head, rs in emb:
        for kind, t in rs:
            if esc(t) in tlk_texts:
                same.add(esc(t))
    seen, cb = number(emb, skip)
    ch = chunkify(cb)
    ne = write_chunks('E', 501, ch, ref)
    with open(os.path.join(POOL, 'emb_dlc.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for k, i in seen.items():
            f.write('%d\t%s\n' % (i, k))
    json.dump(sorted(same), open(os.path.join(POOL, 'emb_tlk.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('emb chunks', len(ch), 'texts', len(seen), 'words', sum(len(t.split()) for t in seen))
    # 台本の文
    skip = old_texts('ncs.tsv')
    seen, cb = number(ncs, skip)
    ch = chunkify(cb)
    note = ('# 台本の中の文字列。前後の文字列や数値とつなげて表示されることがある（先頭・末尾の空白や句読点は残す）。'
            '人に見せない内部の印・デバッグ用の文は英語のまま写す')
    write_chunks('S', 501, ch, ref, note)
    with open(os.path.join(POOL, 'ncs_dlc.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for k, i in seen.items():
            f.write('%d\t%s\n' % (i, k))
    print('ncs chunks', len(ch), 'texts', len(seen), 'words', sum(len(t.split()) for t in seen))
    # 独自の TLK
    rows = []
    with open(os.path.join(POOL, 'tlk_dlc.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for nm in TLKS:
            lang, ents = tlk.read(os.path.join(G, 'data', 'tlk', nm + '.tlk'))
            for i, e in enumerate(ents):
                if e['text'].strip() and re.search('[A-Za-z]', e['text']):
                    f.write('%s:%d\t%s\n' % (nm, i, esc(e['text'])))
                    rows.append((i, '%s.tlk' % nm, esc(e['text'])))
    for p in glob.glob(os.path.join(CHUNKS, 'O*.tsv')):
        os.remove(p)
    with open(os.path.join(CHUNKS, 'O001.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('# プレミアムモジュール「ダガーフォードの闇」の追加の文字列表（品物・生き物・特技の名前や説明など）\n')
        for r, k, t in rows:
            f.write('%d\t%s\t%s\n' % (r, k, t))
    write_gloss('O001', ' '.join(t for _, _, t in rows), ref)
    print('tlk rows', len(rows))
