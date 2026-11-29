"""台本（.ncs）の中の文字列定数を数える"""
import os, sys, glob, re, struct, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif

G = keybif.GAME


def strings(d):
    out = []
    i = 13
    n = len(d)
    while i < n - 3:
        if d[i] == 0x04 and d[i + 1] == 0x05:
            ln = struct.unpack('>H', d[i + 2:i + 4])[0]
            s = d[i + 4:i + 4 + ln]
            out.append(s.decode('cp1252', 'replace'))
            i += 4 + ln
        else:
            i += 1
    return out


cnt = collections.Counter()
words = collections.Counter()
ex = collections.defaultdict(list)
srcs = [(os.path.basename(p), keybif.Erf(p).items()) for p in
        sorted(glob.glob(G + r'\data\nwm\*.nwm') + glob.glob(G + r'\data\mod\*.mod') + glob.glob(G + r'\data\hk\*.hak'))]
for name, items in srcs:
    for rr, t, d in items:
        if keybif.ext(t) != 'ncs':
            continue
        for s in strings(d):
            if re.search(r'[a-z]{3,} [a-z]{2,}', s):
                cnt[name] += 1
                words[name] += len(s.split())
                if len(ex[name]) < 6:
                    ex[name].append(s[:90])
for k in cnt:
    print(k, cnt[k], words[k], ex[k][:4])
