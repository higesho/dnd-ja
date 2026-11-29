"""NWN2 の .ncs に入っている文字列の定数を数える"""
import os, sys, glob, zipfile, struct, collections, re
sys.path.insert(0, os.path.dirname(__file__))
import keybif
G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"


def consts(d):
    out = []
    i = 13
    n = len(d)
    # 04 05 len(2) str の並びを素直に探す（命令の区切りを追わない簡易版）
    for m in re.finditer(rb'\x04\x05', d):
        j = m.start()
        if j + 4 > n:
            continue
        L = struct.unpack('>H', d[j + 2:j + 4])[0]
        s = d[j + 4:j + 4 + L]
        if len(s) == L and L > 0:
            out.append(s.decode('cp1252', 'replace'))
    return out


def srcs():
    for p in sorted(glob.glob(os.path.join(G, 'modules', '*.mod'))):
        e = keybif.Erf(p)
        with open(p, 'rb') as f:
            for rr, t, off, size in e.ents:
                if keybif.ext(t) == 'ncs':
                    f.seek(off)
                    yield os.path.basename(p), rr, f.read(size)
    for p in glob.glob(os.path.join(G, 'campaigns', '*', '*.ncs')):
        yield 'cam', os.path.basename(p), open(p, 'rb').read()
    for p in sorted(glob.glob(os.path.join(G, 'data', '*.zip')) + glob.glob(os.path.join(G, 'enhanced', 'data', '*.zip'))):
        z = zipfile.ZipFile(p)
        for n in z.namelist():
            if n.lower().endswith('.ncs'):
                yield os.path.basename(p), n, z.read(n)


cnt = collections.Counter()
seen = {}
for m, rr, d in srcs():
    for s in consts(d):
        if ' ' in s and re.search('[a-z]{3}', s) and not re.fullmatch(r'[\w ]+_[\w ]+', s):
            if s not in seen:
                seen[s] = m + ':' + rr
            cnt[m.split('.')[0][:6]] += 1
print(len(seen), sum(len(s.split()) for s in seen))
for s in list(seen)[:60]:
    print(repr(s[:100]), seen[s])
