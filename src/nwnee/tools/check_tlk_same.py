"""日本語の TLK（dialog.tlk・ossian.tlk）で、英語のまま残っている項目を数える。
英字が 3 字以上続き、かなも漢字も含まない項目を「英語のまま」とみなす。translation/report_tlk_english.tsv に書く。
"""
import os, sys, re, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif, tlk

G = keybif.GAME
OUT = os.path.join(G, r'jp_work\translation\report_tlk_english.tsv')
JA = re.compile('[\u3040-\u30ff\u3400-\u9fff\uff00-\uffef]')
EN = re.compile('[A-Za-z]{3,}')

pairs = [(os.path.join(G, r'lang\en\data\dialog.tlk'), os.path.join(G, r'bin\win32\nwnjp\dialog.tlk'), 'dialog'),
         (os.path.join(G, r'data\tlk\ossian.tlk'), os.path.join(G, r'bin\win32\nwnjp\ossian.tlk'), 'ossian')]
rows = []
for enp, jap, name in pairs:
    if not os.path.exists(enp) or not os.path.exists(jap):
        print('skip', name)
        continue
    _, en = tlk.read(enp, 'cp1252')
    _, ja = tlk.read(jap, 'utf-8')
    n = same = 0
    for i, e in enumerate(en):
        t = e['text']
        if not EN.search(t or ''):
            continue
        n += 1
        j = ja[i]['text'] if i < len(ja) else ''
        if not JA.search(j or ''):
            same += 1
            rows.append((name, i, t, j))
    print(name, 'english entries', n, 'left without Japanese', same)

with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    for name, i, t, j in rows:
        e = lambda s: (s or '').replace('\r', '\\r').replace('\n', '\\n').replace('\t', '\\t')
        f.write('%s\t%d\t%s\t%s\n' % (name, i, e(t), e(j)))
print('->', OUT)
