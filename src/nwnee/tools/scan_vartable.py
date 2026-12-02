"""置物・人物などに変数（VarTable の文字列）として入っている英文を集める（台本が GetLocalString で読んで出す文）。
  scan_vartable.py survey   モジュールごとの件数
"""
import os, sys, re, glob, json
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import keybif, gff
import extract_ncs_lib as xn

G = keybif.GAME
GFFEXT = {'utc', 'uti', 'utp', 'utd', 'utm', 'are', 'git', 'utw', 'utt', 'ute', 'uts', 'ifo', 'dlg'}


def files():
    return sorted(glob.glob(os.path.join(G, r'data\mod\*.mod'))) + sorted(glob.glob(os.path.join(G, r'data\nwm\*.nwm'))) + \
        sorted(glob.glob(os.path.join(G, r'data\hk\*.hak')))


def sentence(s):
    t = s.strip()
    if not xn.looks_text(t):
        return False
    # 識別子の並び・タグ・台本名などは外す。文らしいもの（小文字の語が 2 つ以上）だけ
    return len(re.findall(r'\b[a-z][a-z\']+\b', t)) >= 2 or re.search(r'[.!?]$', t) is not None


def scan(path):
    rows = []
    e = keybif.Erf(path)
    for rr, t, d in e.items():
        x = keybif.ext(t)
        if x not in GFFEXT:
            continue
        try:
            ty, root = gff.load(d)
        except Exception:
            continue

        def walk(v):
            if isinstance(v, dict):
                vt = v.get('VarTable')
                if isinstance(vt, list):
                    for var in vt:
                        if var.get('Type') == 3 and isinstance(var.get('Value'), str) and sentence(var['Value']):
                            rows.append(('%s.%s' % (rr, x), var.get('Name', ''), var['Value']))
                for k, y in v.items():
                    if k != 'VarTable':
                        walk(y)
            elif isinstance(v, list):
                for y in v:
                    walk(y)
        walk(root)
    return rows


if __name__ == '__main__':
    out = {}
    for p in files():
        rs = scan(p)
        if rs:
            out[os.path.basename(p)] = rs
            print(len(rs), len({r[2] for r in rs}), os.path.basename(p), sorted({r[1] for r in rs})[:12])
    json.dump(out, open(os.path.join(POOL, 'vartable_scan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
