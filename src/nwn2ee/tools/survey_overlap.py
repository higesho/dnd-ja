"""NWN2 の TLK の英文のうち、NWN1 の訳をそのまま使えるもの（同じ英文）を数える"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import tlk

G = 'L:/Games/GOG/TocaRaceDriver3/NWN2 Enhanced Edition/'
N1 = 'L:/Games/GOG/TocaRaceDriver3/Neverwinter Nights Enhanced Edition/jp_work/'


def esc(s):
    return s.replace('\\', '\\\\').replace('\t', '\\t').replace('\r', '\\r').replace('\n', '\\n')


en1 = {}
for ln in open(N1 + 'pool/tlk_en.tsv', encoding='utf-8'):
    r, t = ln.rstrip('\n').split('\t', 1)
    en1.setdefault(t, int(r))
ja1 = {}
for ln in open(N1 + 'translation/ja.tsv', encoding='utf-8'):
    r, t = ln.rstrip('\n').split('\t', 1)
    ja1[int(r)] = t
tot = hit = hw = tw = uw = 0
uniq = set()
for p in ['localization/english/dialog.tlk', 'localization/english/dialogee.tlk', 'tlk/westgate.tlk']:
    lang, ents = tlk.read(G + p, 'utf-8')
    for e in ents:
        t = e['text']
        if not t.strip():
            continue
        k = esc(t)
        w = len(t.split())
        tot += 1
        tw += w
        if k in en1 and en1[k] in ja1:
            hit += 1
            hw += w
        elif k not in uniq:
            uniq.add(k)
            uw += w
print('total', tot, tw, 'nwn1 hit', hit, hw, 'remaining unique', len(uniq), uw)
