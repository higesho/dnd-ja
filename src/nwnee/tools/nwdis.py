"""nwmain.exe の逆アセンブル補助。
  dis.py exp <正規表現>          関数名(輸出表)を探す
  dis.py fn <名前の一部|0xVA> [命令数]   関数を逆アセンブル
  dis.py xref <0xVA>             その番地を call/jmp/lea している所を探す（遅い）
  dis.py str <文字列>            文字列の番地とそれを参照する所
"""
import sys, re, os, pickle, struct
import pefile, capstone

EXE = r"L:\Games\GOG\TocaRaceDriver3\Neverwinter Nights Enhanced Edition\bin\win32\nwmain.exe"
CACHE = os.path.join(os.path.dirname(__file__), '..', 'x', 'nwmain_exp.pkl')

pefile.MAX_SYMBOL_EXPORT_COUNT = 10**7
pe = pefile.PE(EXE, fast_load=True)
BASE = pe.OPTIONAL_HEADER.ImageBase
DATA = open(EXE, 'rb').read()


def load_exports():
    if os.path.exists(CACHE) and os.path.getmtime(CACHE) > os.path.getmtime(EXE):
        return pickle.load(open(CACHE, 'rb'))
    d = pe.OPTIONAL_HEADER.DATA_DIRECTORY[0]
    o = va2off(BASE + d.VirtualAddress)
    nf, nn, af, an, ao = struct.unpack_from('<IIIII', DATA, o + 20)
    ex = {}
    afo, ano, aoo = va2off(BASE + af), va2off(BASE + an), va2off(BASE + ao)
    for i in range(nn):
        nrva = struct.unpack_from('<I', DATA, ano + 4 * i)[0]
        ordi = struct.unpack_from('<H', DATA, aoo + 2 * i)[0]
        frva = struct.unpack_from('<I', DATA, afo + 4 * ordi)[0]
        no = va2off(BASE + nrva)
        nm = DATA[no:DATA.index(b'\0', no)].decode('latin-1')
        ex[nm] = BASE + frva
    pickle.dump(ex, open(CACHE, 'wb'))
    return ex


EXP = None
RADDR = None


def exports():
    global EXP, RADDR
    if EXP is None:
        EXP = load_exports()
        RADDR = {}
        for k, v in EXP.items():
            RADDR.setdefault(v, k)
    return EXP


def va2off(va):
    return pe.get_offset_from_rva(va - BASE)


def name_of(va):
    exports()
    return RADDR.get(va)


def find(pat):
    ex = exports()
    r = re.compile(pat)
    return sorted([(v, k) for k, v in ex.items() if r.search(k)])


def disasm(va, n=200, stop_ret=True):
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    off = va2off(va)
    code = DATA[off:off + n * 16]
    out = []
    cnt = 0
    for ins in md.disasm(code, va):
        s = '%x: %-8s %s' % (ins.address, ins.mnemonic, ins.op_str)
        m = re.search(r'0x([0-9a-f]{6,})', ins.op_str)
        if m:
            t = int(m.group(1), 16)
            nm = name_of(t)
            if nm:
                s += '    ; ' + nm
            elif ins.mnemonic in ('lea', 'mov') and 'rip' in ins.op_str:
                pass
        if 'rip' in ins.op_str:
            m2 = re.search(r'\[rip ([+-]) 0x([0-9a-f]+)\]', ins.op_str)
            if m2:
                d = int(m2.group(2), 16) * (1 if m2.group(1) == '+' else -1)
                t = ins.address + ins.size + d
                nm = name_of(t)
                s += '    ; [%x]%s' % (t, (' ' + nm) if nm else '')
                try:
                    o = va2off(t)
                    bs = DATA[o:o + 64].split(b'\0')[0]
                    if len(bs) >= 3 and all(32 <= c < 127 for c in bs):
                        s += ' "%s"' % bs.decode()
                except Exception:
                    pass
        out.append(s)
        cnt += 1
        if cnt >= n or (stop_ret and ins.mnemonic in ('ret', 'int3') and cnt > 3 and ins.mnemonic == 'int3'):
            break
    return out


def text_section():
    for s in pe.sections:
        if s.Name.startswith(b'.text'):
            return s
    raise SystemExit('no text')


def xref(target):
    s = text_section()
    start = BASE + s.VirtualAddress
    raw = DATA[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    res = []
    # E8/E9 rel32
    for m in re.finditer(rb'[\xe8\xe9]', raw):
        i = m.start()
        if i + 5 > len(raw):
            break
        rel = struct.unpack_from('<i', raw, i + 1)[0]
        if start + i + 5 + rel == target:
            res.append(start + i)
    # rip-relative (lea/mov ... [rip+x]) : 7 byte instrs with disp at +3
    for i in range(0, len(raw) - 7):
        rel = struct.unpack_from('<i', raw, i + 3)[0]
        if start + i + 7 + rel == target and raw[i] in (0x48, 0x4c, 0x8b, 0x8d) or False:
            if start + i + 7 + rel == target:
                res.append(start + i)
    return res


def main():
    a = sys.argv[1:]
    if a[0] == 'exp':
        for v, k in find(a[1]):
            print('%x %s' % (v, k))
    elif a[0] == 'fn':
        if a[1].startswith('0x'):
            va = int(a[1], 16)
        else:
            r = find(a[1])
            for v, k in r[:5]:
                print('# %x %s' % (v, k))
            va = r[0][0]
        n = int(a[2]) if len(a) > 2 else 200
        print('\n'.join(disasm(va, n)))
    elif a[0] == 'xref':
        for x in xref(int(a[1], 16)):
            print('%x' % x)
    elif a[0] == 'str':
        b = a[1].encode()
        for m in re.finditer(re.escape(b), DATA):
            rva = pe.get_rva_from_offset(m.start())
            print('str at %x' % (BASE + rva))


if __name__ == '__main__':
    main()
