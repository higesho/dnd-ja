"""日本語の TLK で、英語のまま残っている項目を数える（英字が 3 字以上続き、かな・漢字を含まないもの）。
translation/report_tlk_left.tsv に 名前<TAB>番号<TAB>英語<TAB>日本語 を書く。
"""
import os, sys, re, glob
sys.path.insert(0, os.path.dirname(__file__))
import tlk

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
JPD = os.path.join(G, r'jp_work\nwn2jp_dev\files')
OUT = os.path.join(G, r'jp_work\translation\report_tlk_left.tsv')
JA = re.compile('[\u3040-\u30ff\u3400-\u9fff\uff00-\uffef]')
EN = re.compile('[A-Za-z]{3,}')


def find_en(rel):
    for p in (os.path.join(G, rel), os.path.join(G, os.path.basename(rel))):
        if os.path.exists(p):
            return p
    for p in glob.glob(os.path.join(G, '**', os.path.basename(rel)), recursive=True):
        if 'jp_work' not in p:
            return p


pairs = [(r'localization\english\dialog.tlk', 'dialog'), (r'localization\english\dialogee.tlk', 'dialogee'),
         (r'tlk\westgate.tlk', 'westgate')]
rows = []
for rel, name in pairs:
    enp, jap = find_en(rel), os.path.join(JPD, rel)
    if not enp or not os.path.exists(jap):
        print('skip', name, enp, jap)
        continue
    _, en = tlk.read(enp, 'utf-8')
    _, ja = tlk.read(jap, 'utf-8')
    n = same = 0
    for i, e in enumerate(en):
        t = e['text'] or ''
        if not EN.search(t):
            continue
        n += 1
        j = ja[i]['text'] if i < len(ja) else ''
        if not JA.search(j or ''):
            same += 1
            rows.append((name, i, t, j))
    print(name, enp, 'english entries', n, 'left without Japanese', same)
with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    for name, i, t, j in rows:
        e = lambda s: (s or '').replace('\r', '\\r').replace('\n', '\\n').replace('\t', '\\t')
        f.write('%s\t%d\t%s\t%s\n' % (name, i, e(t), e(j)))
print('->', OUT)
