"""冒険の一覧（data/nwm・data/mod の repository.json）の作品名と紹介文
  repo.py          pool/repo.tsv に書き出す（訳す元）
  repo.py build    translation/out/R001.tsv の訳で bin/win32/nwnjp/repo_nwm.json・repo_mod.json を書く
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import keybif

G = keybif.GAME
SRC = [('mod', r'data\mod\repository.json'), ('nwm', r'data\nwm\repository.json')]


def esc(t):
    return t.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t')


def unesc(s):
    out, i = [], 0
    while i < len(s):
        if s[i] == '\\' and i + 1 < len(s):
            out.append({'n': '\n', 't': '\t', '\\': '\\'}.get(s[i + 1], s[i + 1]))
            i += 2
        else:
            out.append(s[i])
            i += 1
    return ''.join(out)


def fields():
    for tag, f in SRC:
        d = json.load(open(os.path.join(G, f), encoding='utf-8'))
        res = []

        def walk(x, path):
            if isinstance(x, dict):
                for k, v in x.items():
                    if isinstance(v, str) and k in ('name', 'description') and v.strip():
                        res.append((x, k, v))
                    else:
                        walk(v, path + [k])
            elif isinstance(x, list):
                for v in x:
                    walk(v, path)
        walk(d, [])
        yield tag, d, res


if len(sys.argv) > 1 and sys.argv[1] == 'build':
    ja = {}
    for p in [os.path.join(OUTD, 'R001.tsv'), os.path.join(OUTD, 'R001_2.tsv'), os.path.join(OUTD, 'R001_3.tsv')]:
        if os.path.exists(p):
            for ln in open(p, encoding='utf-8-sig'):
                a = ln.rstrip('\n').split('\t', 1)
                if len(a) == 2 and a[0].isdigit():
                    ja[int(a[0])] = unesc(a[1])
    # 作品名は dialog.tlk に同じ英文があればその訳にそろえる
    tl = {}
    en = load_en()
    jt = read_tsv2(os.path.join(TR, 'ja.tsv'))
    for r, e in en.items():
        if str(r) in jt and e.strip():
            tl.setdefault(e.strip().lower(), unesc(jt[str(r)]))
    # 冒険の中の文（emb）に同じ英文があればそれも使う（冒険の名前など）
    import glob as _g
    eid = {}
    for ln in open(os.path.join(POOL, 'emb.tsv'), encoding='utf-8'):
        a = ln.rstrip('\n').split('\t', 1)
        eid[int(a[0])] = a[1]
    for pth in sorted(_g.glob(os.path.join(OUTD, 'E*.tsv'))):
        for ln in open(pth, encoding='utf-8-sig'):
            a = ln.rstrip('\n').split('\t', 1)
            if len(a) == 2 and a[0].strip().isdigit() and int(a[0]) in eid:
                tl.setdefault(unesc(eid[int(a[0])]).strip().lower(), unesc(a[1]).strip())
    n = 0
    for tag, d, res in fields():
        for obj, k, v in res:
            n += 1
            if k == 'name' and v.strip().lower() in tl:
                if n in ja and ja[n] != tl[v.strip().lower()]:
                    print('name', v, ja[n], '->', tl[v.strip().lower()])
                obj[k] = tl[v.strip().lower()]
            elif n in ja:
                obj[k] = ja[n]
        outp = os.path.join(G, r'bin\win32\nwnjp\repo_%s.json' % tag)
        with open(outp, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        print('wrote', outp)
else:
    n = 0
    with open(os.path.join(CHUNKS, 'R001.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('# 冒険の一覧の作品名（種類 name）と紹介文（種類 description）。「Chapter 1」などは章の名前\n')
        for tag, d, res in fields():
            for obj, k, v in res:
                n += 1
                f.write('%d\t%s\t%s\n' % (n, k, esc(v)))
    print(n)
