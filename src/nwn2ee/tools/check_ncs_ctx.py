"""台本（.ncs）の文字列定数のうち文らしいものを集め、.nss のどの行（どの関数）で使われているかで分ける。
画面に出る関数（SpeakString・SendMessageToPC・FloatingTextString など）で使われるものが未訳の候補。
translation/report_ncs_ctx.tsv に 種類<TAB>文<TAB>台本<TAB>行 を書く。
"""
import os, sys, glob, zipfile, struct, re, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
OUT = os.path.join(G, r'jp_work\translation\report_ncs_ctx.tsv')


def consts(d):
    out = []
    i, n = 13, len(d)
    while i < n - 3:
        if d[i] == 0x04 and d[i + 1] == 0x05:
            L = struct.unpack('>H', d[i + 2:i + 4])[0]
            out.append(d[i + 4:i + 4 + L])
            i += 4 + L
        else:
            i += 1
    return out


def looks_text(t):
    t = t.strip()
    if len(t) < 4 or not re.search(r'[a-z]{2,}', t):
        return False
    if re.fullmatch(r'[\w\-\.]+', t):
        return False
    return bool(re.search(r"[A-Za-z]{2,}[ ,.!?']", t) or ' ' in t)


ncs = collections.OrderedDict()   # 文 -> [出どころ]
nss = {}                          # 名前 -> ソース
for p in sorted(glob.glob(os.path.join(G, 'modules', '*.mod'))):
    mn = os.path.splitext(os.path.basename(p))[0]
    for rr, t, d in keybif.Erf(p).items():
        e = keybif.ext(t)
        if e == 'ncs':
            for b in consts(d):
                ncs.setdefault(b, []).append('%s/%s' % (mn, rr))
        elif e == 'nss':
            nss.setdefault(rr.lower(), d.decode('cp1252', 'replace'))
for p in glob.glob(os.path.join(G, 'campaigns', '*', '*')):
    b = os.path.basename(p).lower()
    camp = os.path.basename(os.path.dirname(p))
    if b.endswith('.ncs'):
        for s in consts(open(p, 'rb').read()):
            ncs.setdefault(s, []).append('%s/%s' % (camp, b[:-4]))
    elif b.endswith('.nss'):
        nss.setdefault(b[:-4], open(p, 'rb').read().decode('cp1252', 'replace'))
for p in sorted(glob.glob(os.path.join(G, 'data', '*.zip')) + glob.glob(os.path.join(G, 'enhanced', 'data', '*.zip'))):
    z = zipfile.ZipFile(p)
    for n in z.namelist():
        b = os.path.basename(n).lower()
        if b.endswith('.ncs'):
            for s in consts(z.read(n)):
                ncs.setdefault(s, []).append('%s/%s' % (os.path.basename(p), b[:-4]))
        elif b.endswith('.nss'):
            nss.setdefault(b[:-4], z.read(n).decode('cp1252', 'replace'))
print('ncs strings', len(ncs), 'nss files', len(nss))

SHOW = re.compile(r'SpeakString|SendMessageToPC|FloatingTextString|SetFirstName|SetLastName|SetCustomToken|SetDescription|'
                  r'SendMessageToAllDMs|DisplayMessageBox|SetNoticeText|SetGUIObjectText|SetLocalGUIVariable|SetName|'
                  r'ActionSpeakString|SpeakOneLiner|DisplayGuiScreen|SetScrollBarValue|SetGlobalGUIVariable|AddJournal|'
                  r'DisplayInputBox|SendChatMessage|BarkString|SetToolTip')
LOG = re.compile(r'PrintString|WriteTimestampedLogEntry|Debug|debug|DBG|PrettyDebug|PrettyMessage|PrettyError|Log\(|_Log|PrintInteger|PrintObject|Notify\(|Note\(')
big = '\n'.join(nss.values())
rows = []
for b, where in ncs.items():
    s = b.decode('cp1252', 'replace')
    if not looks_text(s):
        continue
    lit = '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
    p = big.find(lit)
    if p < 0:
        rows.append(('nosrc', s, where[0], ''))
        continue
    a = big.rfind('\n', 0, p) + 1
    e = big.find('\n', p)
    line = big[a:e].strip()
    k = 'comment' if line.startswith('//') else ('show' if SHOW.search(line) else ('log' if LOG.search(line) else 'other'))
    rows.append((k, s, where[0], line[:220]))
c = collections.Counter(r[0] for r in rows)
print(dict(c))
with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    for k, s, w, line in rows:
        f.write('%s\t%s\t%s\t%s\n' % (k, s.replace('\n', '\\n').replace('\t', '\\t'), w, line.replace('\t', ' ')))
print('->', OUT)
