"""UI の XML に直書きされた英語（text="..."）で、ui.tsv に置き換えが無いものを出す。"""
import os, re, glob, collections

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
done = set()
for ln in open(os.path.join(G, r'jp_work\nwn2jp_dev\ui.tsv'), encoding='utf-8'):
    a = ln.rstrip('\n').split('\t')
    if len(a) >= 3:
        done.add((a[0].lower(), a[1]))
files = glob.glob(os.path.join(G, 'UI', '**', '*.xml'), recursive=True) + \
    glob.glob(os.path.join(G, 'enhanced', '**', '*.xml'), recursive=True)
print('xml files', len(files))
res = collections.OrderedDict()
for p in files:
    s = open(p, 'rb').read().decode('utf-8', 'replace')
    rel = os.path.relpath(p, G).lower()
    for m in re.finditer(r'\btext\s*=\s*"([^"]*)"', s, re.I):
        t = m.group(1)
        if not re.search(r'[A-Za-z]{3,}', t):
            continue
        if re.fullmatch(r'[\w\.\-]+', t) and '_' in t:
            continue
        if (rel, t) in done:
            continue
        res.setdefault(t, []).append(rel)
for t, w in res.items():
    print('%-60s %3d %s' % (repr(t)[:60], len(w), w[0]))
