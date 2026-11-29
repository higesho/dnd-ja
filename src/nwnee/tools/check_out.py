"""束の訳の抜けを調べる。 check_out.py B001 [B002 ...]  （引数なしなら全部の B 束の状況）
out/B001.tsv と out/B001_*.tsv をまとめて見る"""
import os, sys, re, glob
sys.path.insert(0, os.path.dirname(__file__))
from common import *


def ids_in(p):
    s = []
    for ln in open(p, encoding='utf-8-sig'):
        a = ln.rstrip('\n').split('\t')
        if len(a) >= 2 and a[0].strip().isdigit():
            s.append(int(a[0]))
    return s


def check(name, verbose=True):
    want = []
    for ln in open(os.path.join(CHUNKS, name + '.tsv'), encoding='utf-8'):
        if ln.startswith('#'):
            continue
        want.append(int(ln.split('\t', 1)[0]))
    got = []
    bad = 0
    for p in [os.path.join(OUTD, name + '.tsv')] + sorted(glob.glob(os.path.join(OUTD, name + '_*.tsv'))):
        if os.path.exists(p):
            got += ids_in(p)
            for ln in open(p, encoding='utf-8-sig'):
                a = ln.rstrip('\n').split('\t')
                if len(a) >= 2 and a[0].strip().isdigit() and (len(a) > 2 or not a[1].strip()):
                    bad += 1
    miss = [r for r in want if r not in set(got)]
    extra = [r for r in set(got) if r not in set(want)]
    if verbose:
        print('%s: %d/%d 件' % (name, len(want) - len(miss), len(want)), end='')
        if miss:
            print('  抜け %d 件: %s' % (len(miss), ' '.join(map(str, miss[:60]))), end='')
        if extra:
            print('  余分 %d 件' % len(extra), end='')
        if bad:
            print('  空・タブ入り %d 件' % bad, end='')
        print('  OK' if not miss and not extra and not bad else '')
    return len(miss), len(want)


if len(sys.argv) > 1:
    for n in sys.argv[1:]:
        check(n)
else:
    done = part = none = 0
    rest = []
    for p in sorted(glob.glob(os.path.join(CHUNKS, 'B*.tsv'))):
        if p.endswith('.gloss.tsv'):
            continue
        n = os.path.basename(p)[:-4]
        m, w = check(n, False)
        if m == 0:
            done += 1
        elif m < w:
            part += 1
            rest.append(n + '(%d)' % m)
        else:
            none += 1
    print('済', done, '一部', part, '未', none)
    if rest:
        print(' '.join(rest))
