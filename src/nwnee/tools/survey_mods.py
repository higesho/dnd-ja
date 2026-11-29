import sys, os, glob, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif, gff
G = keybif.GAME
GFFEXT = {'dlg','utc','uti','utp','utd','are','git','ifo','jrl','utm','utt','ute','uts','utw','itp','fac','ssf'}
def walk(v, out, path=''):
    if isinstance(v, dict):
        if '_loc' in v:
            out.append((path, v['_loc'], v['subs'])); return
        for k, x in v.items():
            if k != '_id': walk(x, out, path + '/' + k)
    elif isinstance(v, list):
        for x in v: walk(x, out, path)
tot = collections.Counter()
for p in sorted(glob.glob(G + r'\data\nwm\*.nwm') + glob.glob(G + r'\data\mod\*.mod')):
    e = keybif.Erf(p)
    c = collections.Counter(); emb = 0; embw = 0; refs = 0
    for rr, t, d in e.items():
        x = keybif.ext(t); c[x] += 1
        if x in GFFEXT:
            try:
                ty, root = gff.load(d)
            except Exception as ex:
                print('ERR', rr, x, ex); continue
            out = []; walk(root, out)
            for path, sref, subs in out:
                if sref >= 0 and sref != 0xffffffff: refs += 1
                s = subs.get(0, '')
                if s.strip(): emb += 1; embw += len(s.split())
    print('%-35s dlg=%d strref=%d embedded=%d words=%d' % (os.path.basename(p), c['dlg'], refs, emb, embw))
