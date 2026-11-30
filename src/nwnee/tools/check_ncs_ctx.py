"""report_ncs_miss.tsv の notcollected の文が、基本データの .nss でどう使われているか（その行）を出す。
画面に出る関数（SpeakString・SendMessageToPC・FloatingText・SetName など）か、記録用（PrintString など）かを見分けるため。
translation/report_ncs_ctx.tsv に 文<TAB>種類<TAB>行 を書く。
"""
import os, sys, re, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif

G = keybif.GAME
REP = os.path.join(G, r'jp_work\translation\report_ncs_miss.tsv')
OUT = os.path.join(G, r'jp_work\translation\report_ncs_ctx.tsv')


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


want = []
for ln in open(REP, encoding='utf-8'):
    a = ln.rstrip('\n').split('\t')
    if a[0] == 'notcollected' and len(a[1]) < 200:
        want.append(unesc(a[1]))

src = {}
for keyf in ('nwn_base.key', 'nwn_retail.key'):
    k = keybif.Key(os.path.join(G, 'data', keyf))
    for rr, t, rid in k.res:
        if keybif.ext(t) == 'nss':
            src[rr] = keybif.read_bif(k.bif_path(rid >> 20), rid & 0xFFFFF).decode('cp1252', 'replace')

SHOW = re.compile(r'SpeakString|SendMessageToPC|FloatingTextString|SetName|SetCustomToken|SetDescription|'
                  r'ActionSpeakString|SendMessageToAllDMs|DisplayMessage|SpeakOneLiner|SetLocalString|SendServerMessage|'
                  r'StringToObject|AssignCommand|SetTextureOverride|SetPanelButtonFlash|PostString|NuiSet|GUI')
LOG = re.compile(r'PrintString|WriteTimestampedLogEntry|dbSpeak|Debug|debug|DBG|MyPrintString|Log\(|_Log|PrintInteger|PrintObject')
rows = []
for w in want:
    lit = '"' + w.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
    hits = []
    for rr, s in src.items():
        p = s.find(lit)
        if p < 0:
            p = s.find(w)
        if p >= 0:
            a = s.rfind('\n', 0, p) + 1
            b = s.find('\n', p)
            hits.append((rr, s[a:b if b > 0 else None].strip()))
    if not hits:
        rows.append((w, 'nosrc', ''))
        continue
    line = hits[0][1]
    kind = 'show' if SHOW.search(line) else ('log' if LOG.search(line) else 'other')
    rows.append((w, kind, '%s: %s' % (hits[0][0], line[:200])))
c = collections.Counter(r[1] for r in rows)
print(dict(c))
with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    for w, kind, line in rows:
        f.write('%s\t%s\t%s\n' % (kind, w.replace('\n', '\\n').replace('\t', '\\t'), line.replace('\t', ' ')))
print('->', OUT)
