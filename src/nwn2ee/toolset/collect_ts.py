# ツールセットの各アセンブリから訳す文字列を集める
#   python collect_ts.py
#   dump/en_<名>.tsv, dump/de_<名>.tsv を作り（restool dump）、
#   src_all.tsv（アセンブリ TAB リソース名 TAB キー TAB 英語 TAB ドイツ語）と
#   uniq.tsv（番号 TAB 英語 TAB 使われ方の例 TAB ドイツ語の例）を書く
import os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.abspath(os.path.join(HERE, '..', '..'))
RES = os.path.join(HERE, 'restool.exe')
DUMP = os.path.join(HERE, 'dump')
P64 = os.path.join('nwn2toolset', 'Plugins64')

def targets():
    t = []
    for f in sorted(os.listdir(os.path.join(GAME, 'de'))):
        n = f.replace('.resources.dll', '')
        t.append((n, n + '.dll', os.path.join('de', f)))
    for f in sorted(os.listdir(os.path.join(GAME, P64, 'de'))):
        n = f.replace('.resources.dll', '')
        if n.startswith('Sano.'): continue  # 本体の方と同じもの
        t.append(('P_' + n, os.path.join(P64, n + '.dll'), os.path.join(P64, 'de', f)))
    return t

SUFFIX = re.compile(r'\.(Text|ToolTip|ToolTipText|Title|SubTitle|CaptionTitle|HeaderText|HelpString|Items\d*|Button\w*Text|Caption|Description)$')

def read(p):
    d = {}
    if not os.path.exists(p): return d
    for line in open(p, encoding='utf-8'):
        a = line.rstrip('\n').split('\t', 2)
        if len(a) == 3: d[(a[0], a[1])] = a[2]
    return d

def norm_de(resname):
    # NWN2Toolset.NWN2ToolsetMainForm.de.resources -> nwn2toolset.nwn2toolsetmainform.resources
    return resname.replace('.de.resources', '.resources').lower()

def want(key, val):
    if not val.strip(): return False
    if key.startswith('>>') or key.startswith('$this.') and not SUFFIX.search(key): return False
    if '.' in key: return bool(SUFFIX.search(key))
    return True

def main():
    os.makedirs(DUMP, exist_ok=True)
    rows = []
    for name, main_dll, de_dll in targets():
        en_p = os.path.join(DUMP, 'en_' + name + '.tsv')
        de_p = os.path.join(DUMP, 'de_' + name + '.tsv')
        if not os.path.exists(en_p):
            subprocess.run([RES, 'dump', os.path.join(GAME, main_dll), en_p], check=True, stdout=subprocess.DEVNULL)
        if not os.path.exists(de_p):
            subprocess.run([RES, 'dump', os.path.join(GAME, de_dll), de_p], check=True, stdout=subprocess.DEVNULL)
        en = read(en_p)
        de = {(norm_de(r), k): v for (r, k), v in read(de_p).items()}
        n = 0
        for (r, k), v in en.items():
            if not want(k, v): continue
            rows.append((name, r, k, v, de.get((r.lower(), k), '')))
            n += 1
        print(name, n)
    with open(os.path.join(HERE, 'src_all.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for r in rows: f.write('\t'.join(r) + '\n')
    uniq = {}
    for name, r, k, v, d in rows:
        u = uniq.setdefault(v, [[], ''])
        if len(u[0]) < 3: u[0].append(r.split('.')[-2] + ':' + k)
        if d and not u[1]: u[1] = d
    with open(os.path.join(HERE, 'uniq.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for i, (v, (ctx, d)) in enumerate(uniq.items()):
            f.write('%d\t%s\t%s\t%s\n' % (i + 1, v, ' / '.join(ctx), d))
    print('rows', len(rows), 'uniq', len(uniq))

main()
