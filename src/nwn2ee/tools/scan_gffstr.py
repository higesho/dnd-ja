"""冒険・キャンペーン・データ・hak の GFF に入っている CExoString（LocString ではない普通の文字列）のうち、文らしいものを集める。
会話の台本の引数（ScriptList の Parameters）や局所変数（VarTable の文字列）など、台本が画面に出すかもしれない文の洗い出し用。
translation/report_gffstr.tsv に 欄の道筋<TAB>文<TAB>出どころ<TAB>ncs.tsv で訳が当たるか を書く。
"""
import os, sys, glob, zipfile, re, collections
sys.path.insert(0, os.path.dirname(__file__))
import gff, keybif

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
W = os.path.join(G, 'jp_work')
GFFEXT = {'dlg', 'utc', 'utp', 'uti', 'utd', 'utm', 'utt', 'ute', 'uts', 'utw', 'git', 'are', 'ifo', 'jrl', 'fac', 'gic', 'utr', 'upe', 'ult', 'pfb'}
SKIP = {'Comment', 'Tag', 'TemplateResRef', 'LinkedTo', 'ScriptName', 'Script', 'Conversation', 'Sound', 'Speaker', 'Listener',
        'Name', 'Mod_Tag', 'Mod_Entry_Area', 'ResRef', 'Category', 'ActionID'}
LOOK = re.compile(r"[A-Za-z]{2,}[ ,.!?']")


def looks(s):
    s = s.strip()
    return len(s) >= 4 and re.search('[a-z]{2,}', s) and (' ' in s) and LOOK.search(s)


full, pre, suf = set(), [], []
for l in open(os.path.join(W, 'nwn2jp_dev', 'ncs.tsv'), encoding='utf-8'):
    if l.startswith('#') or '\t' not in l:
        continue
    k = l.rstrip('\n').split('\t')[0]
    full.add(k)
    if k.endswith(' ') or k.endswith(':'):
        pre.append(k)
    if k.startswith(' '):
        suf.append(k)


def hit(s):
    if s in full:
        return 'full'
    if any(s.startswith(p) for p in pre) or any(s.endswith(p) for p in suf):
        return 'part'
    return ''


rows = collections.OrderedDict()


def walk(o, path, src):
    if isinstance(o, dict):
        if '_loc' in o:
            return
        # VarTable: {Name, Type, Value}
        if 'Name' in o and 'Type' in o and 'Value' in o and o.get('Type') == 3 and isinstance(o['Value'], str):
            if looks(o['Value']):
                rows.setdefault(('VarTable:' + o['Name'], o['Value']), src)
            return
        # 台本の引数: {Parameter / Key / Value}
        for k, v in o.items():
            if k == '_id':
                continue
            if isinstance(v, str):
                if k not in SKIP and looks(v):
                    rows.setdefault((path + '/' + k, v), src)
            elif isinstance(v, (dict, list)):
                walk(v, path + '/' + k, src)
    elif isinstance(o, list):
        for x in o:
            walk(x, path, src)


def scan(name, data, src):
    e = name.rsplit('.', 1)[-1].lower()
    if e not in GFFEXT:
        return
    try:
        t, r = gff.load(data)
    except Exception:
        return
    walk(r, e, src + '/' + name)


for p in sorted(glob.glob(os.path.join(G, 'modules', '*.mod')) + glob.glob(os.path.join(G, 'hak', '*.hak'))):
    mn = os.path.basename(p)
    for rr, t, d in keybif.Erf(p).items():
        scan(rr + '.' + keybif.ext(t), d, mn)
for p in glob.glob(os.path.join(G, 'campaigns', '*', '*')):
    if os.path.isfile(p):
        scan(os.path.basename(p), open(p, 'rb').read(), os.path.basename(os.path.dirname(p)))
for p in sorted(glob.glob(os.path.join(G, 'data', '*.zip')) + glob.glob(os.path.join(G, 'enhanced', 'data', '*.zip'))):
    z = zipfile.ZipFile(p)
    for n in z.namelist():
        scan(os.path.basename(n), z.read(n), os.path.basename(p))
c = collections.Counter()
with open(os.path.join(W, 'translation', 'report_gffstr.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for (path, s), src in rows.items():
        h = hit(s)
        c[(path.split('/')[0] if not path.startswith('VarTable') else 'VarTable', h)] += 1
        f.write('%s\t%s\t%s\t%s\n' % (path, s.replace('\n', '\\n').replace('\t', '\\t'), src, h))
for k in sorted(c):
    print(k, c[k])
