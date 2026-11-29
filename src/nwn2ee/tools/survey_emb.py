"""NWN2 の冒険・キャンペーン・データに埋め込まれた英文（LocString の言語 0）の量を数える"""
import os, sys, glob, zipfile, collections
sys.path.insert(0, os.path.dirname(__file__))
import gff, keybif

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"


def is_gff(d):
    return len(d) > 56 and d[4:8] in (b'V3.2', b'V3.3')


def texts(d):
    try:
        ty, root = gff.load(d, 'utf-8')
    except Exception:
        return None, []
    out = []
    nref = [0]

    def walk(v):
        if isinstance(v, dict):
            if '_loc' in v:
                s = v['subs'].get(0, '') or ''
                if s.strip():
                    out.append(s)
                elif v['_loc'] not in (-1, 0xFFFFFFFF):
                    nref[0] += 1
                return
            for k, x in v.items():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(root)
    return ty, out, nref[0]


def sources():
    for p in sorted(glob.glob(os.path.join(G, 'modules', '*.mod'))):
        e = keybif.Erf(p)
        for rr, t, off, size in e.ents:
            with open(p, 'rb') as f:
                f.seek(off)
                yield 'mod:' + os.path.basename(p), rr, f.read(size)
    for p in sorted(glob.glob(os.path.join(G, 'campaigns', '*', '*'))):
        if os.path.isfile(p):
            yield 'cam:' + os.path.basename(os.path.dirname(p)), os.path.basename(p), open(p, 'rb').read()
    for p in sorted(glob.glob(os.path.join(G, 'data', '*.zip')) + glob.glob(os.path.join(G, 'enhanced', 'data', '*.zip'))):
        z = zipfile.ZipFile(p)
        for n in z.namelist():
            if n.lower().endswith(('.mdb', '.dds', '.tga', '.wav', '.gr2', '.sef', '.pfx', '.nss', '.ncs', '.2da', '.mdl', '.lip', '.fxa', '.xml', '.ogg', '.bmu', '.spt')):
                continue
            yield 'zip:' + os.path.basename(p), n, z.read(n)


cnt = collections.Counter()
words = collections.Counter()
refs = collections.Counter()
seen = set()
uniq_words = 0
for src, name, d in sources():
    if not is_gff(d):
        continue
    r = texts(d)
    if r[0] is None:
        continue
    ty, out, nref = r
    key = src.split(':')[0] + ':' + src.split(':')[1][:20]
    refs[key] += nref
    for s in out:
        cnt[key] += 1
        words[key] += len(s.split())
        if s not in seen:
            seen.add(s)
            uniq_words += len(s.split())
for k in sorted(cnt):
    print(k, cnt[k], words[k], 'strrefs', refs[k])
print('unique texts', len(seen), 'unique words', uniq_words)
