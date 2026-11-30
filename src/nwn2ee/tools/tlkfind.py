"""英語の TLK で語を含む項目を探し、日本語の TLK の同じ番号の訳と並べる。  python tlkfind.py 語 [語...]"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import tlk

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
pairs = [(os.path.join(G, r'localization\english\dialog.tlk'), os.path.join(G, r'jp_work\nwn2jp_dev\files\localization\english\dialog.tlk')),
         (os.path.join(G, r'tlk\westgate.tlk'), os.path.join(G, r'jp_work\nwn2jp_dev\files\tlk\westgate.tlk'))]
for enp, jap in pairs:
    if not os.path.exists(enp) or not os.path.exists(jap):
        continue
    _, en = tlk.read(enp, 'utf-8')
    _, ja = tlk.read(jap, 'utf-8')
    for i, e in enumerate(en):
        t = e['text'] or ''
        for w in sys.argv[1:]:
            if (w.startswith('=') and t == w[1:]) or (not w.startswith('=') and w in t and len(t) < 120):
                print('%s %d [%s] -> [%s]' % (os.path.basename(enp), i, t.replace('\n', '\\n')[:100], (ja[i]['text'] or '').replace('\n', '\\n')[:100]))
                break
