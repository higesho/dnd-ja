"""埋め込みの文（GFF の CExoLocString の言語 0）を translation/emb.tsv の訳に置き換えた資源を作る。
- キャンペーンのフォルダの GFF → ../nwn2jp/files/campaigns/<フォルダ>/<ファイル>（DLL がそのまま読み替える）
- 冒険（.mod）の中の GFF → ../nwn2jp/modpatch/<冒険名>/<resref>.<ext>（DLL が差し替えた写しを cache に作る）
"""
import os, sys, glob, shutil
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import gffpatch, keybif

G = os.path.join(W, '..')
JP = os.path.join(G, 'nwn2jp')
MODS = ['0100_uninvitedguests', 'westgate_ar1500', 'westgate_ar1600', 'westgate_ar1700', 'westgate_ar1800', 't_x2', 'b_x1', 'd_x1']   # 写しを作る冒険（埋め込みの文に訳があるもの）
GFFEXT = {'dlg', 'utc', 'uti', 'utm', 'jrl', 'cam', 'are', 'ifo', 'utp', 'utd', 'git', 'utt', 'utw', 'uts', 'ute'}


def load():
    m = {}
    for ln in open(os.path.join(TR, 'emb.tsv'), encoding='utf-8'):
        ln = ln.rstrip('\n')
        if not ln or ln.startswith('#') or '\t' not in ln:
            continue
        e, j = ln.split('\t', 1)
        m[e.replace('\\n', '\n')] = j.replace('\\n', '\n')
    return m


M = load()
used = set()


def fn(s):
    crlf = '\r\n' in s
    k = s.replace('\r\n', '\n')
    j = M.get(k)
    if j is None:
        j = M.get(k.rstrip())
    if j is None:
        return None
    used.add(k if k in M else k.rstrip())
    return j.replace('\n', '\r\n') if crlf else j


def main():
    nfile = 0
    # キャンペーンのフォルダ
    dst = os.path.join(JP, 'files', 'campaigns')
    for p in glob.glob(os.path.join(G, 'campaigns', '*', '*')):
        e = p.rsplit('.', 1)[-1].lower()
        if e not in GFFEXT:
            continue
        d = open(p, 'rb').read()
        n, nd = gffpatch.patch(d, fn)
        if n:
            camp = os.path.basename(os.path.dirname(p)).lower()
            o = os.path.join(dst, camp, os.path.basename(p).lower())
            os.makedirs(os.path.dirname(o), exist_ok=True)
            open(o, 'wb').write(nd)
            nfile += 1
            print('cam', camp, os.path.basename(p), n)
    # 冒険
    for mod in MODS:
        od = os.path.join(JP, 'modpatch', mod)
        if os.path.isdir(od):
            shutil.rmtree(od)
        erf = keybif.Erf(os.path.join(G, 'modules', mod + '.mod'))
        for rr, t, data in erf.items():
            e = keybif.ext(t)
            if e not in GFFEXT:
                continue
            n, nd = gffpatch.patch(data, fn)
            if n:
                os.makedirs(od, exist_ok=True)
                open(os.path.join(od, '%s.%s' % (rr, e)), 'wb').write(nd)
                nfile += 1
                print('mod', mod, rr, e, n)
    miss = [k for k in M if k not in used]
    print('files', nfile, 'unused', len(miss))
    for k in miss:
        print('  未使用:', k[:70].replace('\n', ' '))


if __name__ == '__main__':
    main()
