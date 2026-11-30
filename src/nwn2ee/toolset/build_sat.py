# 訳から日本語の言語資源 DLL（ja\<名>.resources.dll）を作る
#   python build_sat.py [出力先]   既定の出力先は build\（中に ja\ と nwn2toolset\Plugins64\ja\ ができる）
#   訳: tr\out_*.tsv（番号 TAB 訳）と uniq.tsv・tr\in_extra.tsv（番号 TAB 英語 ...）、元: src_all.tsv と extra_src.tsv、直し: fix.tsv（英語 TAB 訳、あれば優先）
#   キーごとの直し: fix_key.tsv（アセンブリ TAB キー TAB 訳）
import glob, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.abspath(os.path.join(HERE, '..', '..'))
RES = os.path.join(HERE, 'restool.exe')
SDK = r'C:\Program Files (x86)\Microsoft SDKs\Windows\v10.0A\bin\NETFX 4.8 Tools\x64'
AL = os.path.join(SDK, 'al.exe')
SN = os.path.join(SDK, 'sn.exe')
P64 = os.path.join('nwn2toolset', 'Plugins64')


def unesc_ok(s):
    return s


def load_tr():
    en = {}
    for fn in ('uniq.tsv', os.path.join('tr', 'in_extra.tsv')):
        if not os.path.exists(os.path.join(HERE, fn)): continue
        for line in open(os.path.join(HERE, fn), encoding='utf-8'):
            a = line.rstrip('\n').split('\t')
            en[a[0]] = a[1]
    tr = {}
    for p in sorted(glob.glob(os.path.join(HERE, 'tr', 'out_*.tsv'))):
        for line in open(p, encoding='utf-8-sig'):
            a = line.rstrip('\n').split('\t', 1)
            if len(a) == 2 and a[0] in en and a[1].strip():
                tr[en[a[0]]] = a[1]
    fp = os.path.join(HERE, 'fix.tsv')
    if os.path.exists(fp):
        for line in open(fp, encoding='utf-8-sig'):
            if line.startswith('#'): continue
            a = line.rstrip('\n').split('\t')
            if len(a) >= 2: tr[a[0]] = a[1]
    fk = {}
    fp = os.path.join(HERE, 'fix_key.tsv')
    if os.path.exists(fp):
        for line in open(fp, encoding='utf-8-sig'):
            if line.startswith('#'): continue
            a = line.rstrip('\n').split('\t')
            if len(a) >= 3: fk[(a[0], a[1])] = a[2]
    return tr, fk


def asm_info(path):
    ps = ("$n=[Reflection.AssemblyName]::GetAssemblyName('%s'); $n.Version.ToString(); "
          "[BitConverter]::ToString($n.GetPublicKeyToken())") % path.replace("'", "''")
    out = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True).stdout.split()
    return out[0], (out[1] if len(out) > 1 else '')


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'build')
    tmp = os.path.join(HERE, 'obj')
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    tr, fk = load_tr()
    rows = {}
    miss = 0
    src = open(os.path.join(HERE, 'src_all.tsv'), encoding='utf-8').read().splitlines()
    # プロパティ欄で英語の名前がそのまま出ていた項目（propkeys.exe が見つけたもの）を足す
    if os.path.exists(os.path.join(HERE, 'extra_src.tsv')):
        src += open(os.path.join(HERE, 'extra_src.tsv'), encoding='utf-8').read().splitlines()
    for line in src:
        asm, res, key, en, de = line.split('\t')
        ja = fk.get((asm, key)) or tr.get(en)
        if not ja:
            miss += 1
            continue
        if ja == en: continue
        rows.setdefault(asm, []).append((res, key, ja))
    total = 0
    for asm, lst in sorted(rows.items()):
        if asm.startswith('P_'):
            name = asm[2:]
            main_dll = os.path.join(GAME, P64, name + '.dll')
            sat_dir = os.path.join(out, P64, 'ja')
        else:
            name = asm
            main_dll = os.path.join(GAME, name + '.dll')
            sat_dir = os.path.join(out, 'ja')
        os.makedirs(sat_dir, exist_ok=True)
        wd = os.path.join(tmp, name)
        os.makedirs(wd)
        tsv = os.path.join(wd, 'in.tsv')
        with open(tsv, 'w', encoding='utf-8', newline='\n') as f:
            for r in lst: f.write('\t'.join(r) + '\n')
        subprocess.run([RES, 'build', tsv, wd, 'ja'], check=True, stdout=subprocess.DEVNULL)
        ver, tok = asm_info(main_dll)
        cmd = [AL, '/nologo', '/culture:ja', '/version:' + ver, '/out:' + os.path.join(sat_dir, name + '.resources.dll')]
        if tok:
            key = os.path.join(wd, 'pub.snk')
            subprocess.run([SN, '-q', '-e', main_dll, key], check=True)
            cmd += ['/delaysign+', '/keyfile:' + key]
        for r in sorted(glob.glob(os.path.join(wd, '*.ja.resources'))):
            cmd.append('/embed:' + r)
        subprocess.run(cmd, check=True)
        total += len(lst)
        print('%-45s %5d  %s' % (name, len(lst), ver + (' signed' if tok else '')))
    print('total', total, 'untranslated', miss)


main()
