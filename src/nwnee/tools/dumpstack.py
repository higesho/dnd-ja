"""Windows のミニダンプから、例外を起こしたスレッドのスタックにある nwmain.exe 内の戻り先を、近い輸出名に当てて並べる。
  dumpstack.py <dmp> [件数]
"""
import sys, os, struct, pickle, bisect

DMP = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 60
d = open(DMP, 'rb').read()
sig, ver, nstreams, dir_rva = struct.unpack_from('<IIII', d, 0)
streams = {}
for i in range(nstreams):
    t, size, rva = struct.unpack_from('<III', d, dir_rva + i * 12)
    streams.setdefault(t, (size, rva))

# 4 = ModuleList, 6 = Exception, 5 = MemoryList, 9 = Memory64List, 3 = ThreadList
mods = []
size, rva = streams[4]
n = struct.unpack_from('<I', d, rva)[0]
for i in range(n):
    o = rva + 4 + i * 108
    base, msize = struct.unpack_from('<QI', d, o)
    name_rva = struct.unpack_from('<I', d, o + 20)[0]
    ln = struct.unpack_from('<I', d, name_rva)[0]
    name = d[name_rva + 4:name_rva + 4 + ln].decode('utf-16le')
    mods.append((base, msize, os.path.basename(name)))

size, rva = streams[6]
tid = struct.unpack_from('<I', d, rva)[0]
code, flags, rec, addr = struct.unpack_from('<IIQQ', d, rva + 8)
ctx_size, ctx_rva = struct.unpack_from('<II', d, rva + 8 + 152)
print('exception thread', tid, 'code %x addr %x' % (code, addr))
# CONTEXT (x64): Rsp at 0x98, Rip at 0xF8
rsp = struct.unpack_from('<Q', d, ctx_rva + 0x98)[0]
rip = struct.unpack_from('<Q', d, ctx_rva + 0xF8)[0]
print('rip %x rsp %x' % (rip, rsp))

# メモリ（Memory64List か MemoryList）
ranges = []
if 9 in streams:
    size, rva = streams[9]
    cnt, base_rva = struct.unpack_from('<QQ', d, rva)
    off = base_rva
    for i in range(cnt):
        start, sz = struct.unpack_from('<QQ', d, rva + 16 + i * 16)
        ranges.append((start, sz, off))
        off += sz
if 5 in streams:
    size, rva = streams[5]
    cnt = struct.unpack_from('<I', d, rva)[0]
    for i in range(cnt):
        start, sz, r = struct.unpack_from('<QII', d, rva + 4 + i * 16)
        ranges.append((start, sz, r))


def read(va, n):
    for s, sz, off in ranges:
        if s <= va and va + n <= s + sz:
            return d[off + va - s: off + va - s + n]
    return None


exe = [m for m in mods if m[2].lower() == 'nwmain.exe'][0]
EXP = pickle.load(open(os.path.join(os.path.dirname(__file__), '..', 'x', 'nwmain_exp.pkl'), 'rb'))
IMAGEBASE = 0x140000000
items = sorted((v, k) for k, v in EXP.items() if isinstance(v, int))
addrs = [a for a, _ in items]


def name_of(va):
    for b, sz, nm in mods:
        if b <= va < b + sz:
            if nm.lower() == 'nwmain.exe':
                x = va - b + IMAGEBASE
                i = bisect.bisect_right(addrs, x) - 1
                if i >= 0:
                    return '%x %s+%x' % (x, items[i][1][:110], x - items[i][0])
                return '%x' % x
            return '%s+%x' % (nm, va - b)
    return None


print('rip ->', name_of(rip))
shown = 0
for k in range(0, 0x8000, 8):
    b = read(rsp + k, 8)
    if b is None:
        break
    v = struct.unpack('<Q', b)[0]
    nm = name_of(v)
    if nm and ('nwmain' in nm.lower() or nm.startswith('1') or 'version' in nm.lower()):
        print('[rsp+%04x] %s' % (k, nm))
        shown += 1
        if shown >= N:
            break
