"""GFF の LocString が指す strref を探す。 find_strref.py 番号 [番号...]"""
import os, sys, glob, zipfile
sys.path.insert(0, os.path.dirname(__file__))
import gff, keybif

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
want = set(int(x) for x in sys.argv[1:])
EXT = ('dlg', 'utc', 'utp', 'uti', 'utd', 'git', 'are', 'ifo', 'jrl', 'utm', 'utt', 'ute', 'uts', 'utw')


def walk(o, path, src):
    if isinstance(o, dict):
        if '_loc' in o:
            if o['_loc'] in want:
                print(o['_loc'], src, path)
            return
        for k, v in o.items():
            walk(v, path + '/' + str(k), src)
    elif isinstance(o, list):
        for i, x in enumerate(o):
            walk(x, path + '[%d]' % i, src)


def scan(name, d, src):
    if name.lower().rsplit('.', 1)[-1] not in EXT:
        return
    try:
        walk(gff.load(d)[1], '', src + '/' + name)
    except Exception:
        pass


for p in glob.glob(os.path.join(G, 'modules', '*.mod')) + glob.glob(os.path.join(G, 'hak', '*.hak')):
    for rr, t, d in keybif.Erf(p).items():
        scan(rr + '.' + keybif.ext(t), d, os.path.basename(p))
for p in glob.glob(os.path.join(G, 'campaigns', '*', '*')):
    if os.path.isfile(p):
        scan(os.path.basename(p), open(p, 'rb').read(), os.path.basename(os.path.dirname(p)))
for p in glob.glob(os.path.join(G, 'data', '*.zip')):
    z = zipfile.ZipFile(p)
    for n in z.namelist():
        scan(os.path.basename(n), z.read(n), os.path.basename(p))
