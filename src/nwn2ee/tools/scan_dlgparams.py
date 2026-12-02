"""会話（.dlg）から呼ぶ台本の文字列の引数のうち、台本の中で画面に出す命令（SetCustomToken・SpeakString など）に渡るものを集める。
台本の main(...) の引数名が、画面に出す命令の引数の式に（そのままか、一段の代入を通して）現れるかで判定する。
translation/report_dlgparams.tsv に 台本<TAB>引数番号<TAB>値<TAB>出どころ<TAB>ncs.tsv の訳 を書く。
"""
import os, sys, glob, zipfile, re, collections
sys.path.insert(0, os.path.dirname(__file__))
import gff, keybif

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
W = os.path.join(G, 'jp_work')
SHOWCMD = r'\b(ActionSpeakString|SpeakString|SetCustomToken|SendMessageToPC|FloatingTextStringOnCreature|SendMessageToAllDMs|SetFirstName|SetLastName|SetDescription|SetNoticeText|DisplayMessageBox|SetGUIObjectText|SetKeyRequiredFeedbackMessage)\s*\('

ncs = {}
for l in open(os.path.join(W, 'nwn2jp_dev', 'ncs.tsv'), encoding='utf-8'):
    if not l.startswith('#') and '\t' in l:
        k, v = l.rstrip('\n').split('\t', 1)
        ncs[k] = v

nss, dlgs = {}, []


def add_res(name, data, src):
    b = name.lower()
    if b.endswith('.nss'):
        nss.setdefault(b[:-4], data.decode('cp1252', 'replace'))
    elif b.endswith('.dlg'):
        dlgs.append((src + '/' + name, data))


for p in sorted(glob.glob(os.path.join(G, 'modules', '*.mod')) + glob.glob(os.path.join(G, 'hak', '*.hak'))):
    mn = os.path.basename(p)
    for rr, t, d in keybif.Erf(p).items():
        add_res(rr + '.' + keybif.ext(t), d, mn)
for p in glob.glob(os.path.join(G, 'campaigns', '*', '*')):
    if os.path.isfile(p):
        add_res(os.path.basename(p), open(p, 'rb').read(), os.path.basename(os.path.dirname(p)))
for p in sorted(glob.glob(os.path.join(G, 'data', '*.zip')) + glob.glob(os.path.join(G, 'enhanced', 'data', '*.zip'))):
    z = zipfile.ZipFile(p)
    for n in z.namelist():
        if n.lower().endswith(('.nss', '.dlg')):
            add_res(os.path.basename(n), z.read(n), os.path.basename(p))
print('nss', len(nss), 'dlg', len(dlgs))

shown = {}   # 台本 -> 画面に出る文字列の引数の番号の集まり


def shown_params(name):
    if name in shown:
        return shown[name]
    r = set()
    src = nss.get(name)
    if src:
        m = re.search(r'\b(?:void|int)\s+(?:main|StartingConditional)\s*\(([^)]*)\)', src)
        if m:
            params = [x.strip() for x in m.group(1).split(',') if x.strip()]
            body = src[m.end():]
            for i, p in enumerate(params):
                mm = re.match(r'string\s+(\w+)', p)
                if not mm:
                    continue
                v = mm.group(1)
                names = {v}
                for a in re.finditer(r'(?:string\s+)?(\w+)\s*\+?=\s*([^;]*\b' + re.escape(v) + r'\b[^;]*);', body):
                    names.add(a.group(1))
                for c in re.finditer(SHOWCMD, body):
                    seg = body[c.end():c.end() + 300].split(';')[0]
                    if any(re.search(r'\b' + re.escape(n) + r'\b', seg) for n in names):
                        r.add(i)
    shown[name] = r
    return r


rows = collections.OrderedDict()


def walk(o, src):
    if isinstance(o, dict):
        if '_loc' in o:
            return
        if 'Script' in o and 'Parameters' in o and o['Script']:
            sc = o['Script'].lower()
            sp = shown_params(sc)
            for i, p in enumerate(o['Parameters'] or []):
                v = p.get('Parameter')
                if i in sp and isinstance(v, str) and re.search('[A-Za-z]{2,}', v):
                    rows.setdefault((sc, i, v), src)
        for v in o.values():
            walk(v, src)
    elif isinstance(o, list):
        for x in o:
            walk(x, src)


for src, d in dlgs:
    try:
        walk(gff.load(d)[1], src)
    except Exception as e:
        print('err', src, e)
c = collections.Counter()
with open(os.path.join(W, 'translation', 'report_dlgparams.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for (sc, i, v), src in rows.items():
        c[(sc, v in ncs)] += 1
        f.write('%s\t%d\t%s\t%s\t%s\n' % (sc, i, v, src, ncs.get(v, '')))
for k in sorted(c):
    print(k, c[k])
