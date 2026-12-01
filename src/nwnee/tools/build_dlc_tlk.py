"""v1.6 のプレミアムモジュールの独自 TLK を訳で書き出す: out/P1*.tsv → nwnjp/dla.tlk、out/P2*.tsv → nwnjp/tyrants.tlk（UTF-8）"""
import os, sys, glob
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import keybif, tlk
from unify_ja import finish

G = keybif.GAME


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


for nm, pat in (('dla', 'P1*.tsv'), ('tyrants', 'P2*.tsv')):
    ja = {}
    for p in sorted(glob.glob(os.path.join(OUTD, pat))):
        for ln in open(p, encoding='utf-8-sig'):
            a = ln.rstrip('\r\n').split('\t', 1)
            if len(a) == 2 and a[0].strip().isdigit():
                ja[int(a[0])] = a[1].strip()
    lang, ents = tlk.read(os.path.join(G, 'data', 'tlk', nm + '.tlk'))
    n = 0
    for i, e in enumerate(ents):
        if i in ja and e['text'].strip():
            en = e['text'].replace('\\', '\\\\').replace('\t', '\\t').replace('\r', '\\r').replace('\n', '\\n')
            e['text'] = unesc(finish(en, ja[i]))
            n += 1
    outp = os.path.join(G, 'bin', 'win32', 'nwnjp', nm + '.tlk')
    tlk.write(outp, lang, ents)
    print('wrote', outp, n, '/', sum(1 for e in ents if e['text'].strip()))
