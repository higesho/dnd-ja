"""ncs_flow の結果から、指定した台本が画面に出す文を英語のまま（訳さず）出す。 raw_flow.py 台本名...（部分一致）"""
import os, sys, pickle, itertools
sys.path.insert(0, os.path.dirname(__file__))
import keybif
X = os.path.join(keybif.GAME, r'jp_work\x')


def raw(e, lim=12):
    k = e[0] if isinstance(e, tuple) else '?'
    if k == 'c':
        return [e[1].decode('cp1252', 'replace')]
    if k == 'cat':
        return [a + b for a, b in itertools.islice(itertools.product(raw(e[1]), raw(e[2])), lim)]
    if k == 'alt':
        return [x for y in e[1] for x in raw(y)][:lim]
    if k == 'fn':
        return ['{%s}' % e[1]]
    if k == 'i':
        return [str(e[1])]
    return ['{?}']


res, sets = pickle.load(open(os.path.join(X, 'ncs_flow.pkl'), 'rb'))
seen = set()
for mn, rr, fn, e in res:
    if any(p.lower() in rr.lower() for p in sys.argv[1:]):
        for s in raw(e):
            k = (rr, fn, s)
            if k not in seen:
                seen.add(k)
                print('%s\t%s\t%s' % (rr, fn, s.replace('\n', '\n')))
