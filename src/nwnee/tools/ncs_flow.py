"""台本（.ncs）を命令ごとに読み、文字列がどの命令（SpeakString・SendMessageToPC・SetCustomToken など画面に出すもの）に
どうつないで渡るかを式の形で集める。関数をまたぐ戻り値・大域変数・SetLocalString→GetLocalString もたどる。
  ncs_flow.py           すべての冒険・hak・基本データを調べて x/ncs_flow.pkl に書く
結果は [(出どころ, 台本名, 命令名, 式)] 。式は
  ('c', bytes)  定数 / ('cat', a, b) / ('fn', 名前, [引数の式]) / ('p', k) 引数 / ('u',) 不明 / ('alt', [式...])
"""
import os, sys, re, glob, struct, pickle, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif

G = keybif.GAME
X = os.path.join(G, r'jp_work\x')

# ---- nwscript.nss の命令表 ----
TSZ = {'int': 1, 'float': 1, 'string': 1, 'object': 1, 'vector': 3, 'location': 1, 'effect': 1, 'event': 1,
       'talent': 1, 'itemproperty': 1, 'sqlquery': 1, 'cassowary': 1, 'json': 1, 'void': 0, 'action': 0}


def load_actions():
    s = open(os.path.join(X, 'nwscript.nss'), encoding='cp1252').read()
    s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    s = re.sub(r'//[^\n]*', '', s)
    acts = []
    for m in re.finditer(r'^\s*(\w+)\s+(\w+)\s*\(([^)]*)\)\s*;', s, flags=re.M):
        rt, nm, ps = m.groups()
        pars = []
        for p in [x.strip() for x in ps.split(',') if x.strip()]:
            t = p.split()[0]
            pars.append(t)
        acts.append((nm, rt, pars))
    return acts


ACTS = load_actions()

# 画面に出す命令: 名前 -> 文の引数の位置
SHOW = {'SpeakString': [0], 'ActionSpeakString': [0], 'SendMessageToPC': [1], 'FloatingTextStringOnCreature': [0],
        'SetCustomToken': [1], 'SetName': [1], 'SetDescription': [1], 'SendMessageToAllDMs': [0],
        'PostString': [1], 'SetTlkOverride': [1], 'SetFirstName': [1], 'SetLastName': [1],
        'SetPCChatMessage': [0], 'SendMessageToPCByStrRef': [], 'SetSubRace': [1], 'SetDeity': [1],
        'AddJournalQuestEntry': [], 'SetMapPinNote': [], 'SetEventScript': []}
KEEP = {'SetLocalString': 2, 'SetCampaignString': 2}   # 変数に入れる文も記録


def decode(d):
    """(pc, op, typ, args) の列"""
    out = []
    i = 13
    n = len(d)
    while i < n:
        op = d[i]
        t = d[i + 1] if i + 1 < n else 0
        pc = i
        i += 2
        a = ()
        if op in (0x01, 0x03, 0x26, 0x27):
            a = struct.unpack('>ih', d[i:i + 6]); i += 6
        elif op == 0x04:
            if t == 3 or t == 6:
                a = (struct.unpack('>i', d[i:i + 4])[0],); i += 4
            elif t == 4:
                a = (struct.unpack('>f', d[i:i + 4])[0],); i += 4
            elif t == 5:
                ln = struct.unpack('>H', d[i:i + 2])[0]
                a = (d[i + 2:i + 2 + ln],); i += 2 + ln
            elif t == 0x0C:   # location? 予備
                a = (); i += 4
            else:
                a = (); i += 4
        elif op == 0x05:
            a = struct.unpack('>HB', d[i:i + 3]); i += 3
        elif op in (0x0B, 0x0C):
            if t == 0x24:
                a = struct.unpack('>H', d[i:i + 2]); i += 2
        elif op in (0x1B, 0x1D, 0x1E, 0x1F, 0x23, 0x24, 0x25, 0x28, 0x29):
            a = struct.unpack('>i', d[i:i + 4]); i += 4
        elif op == 0x21:
            a = struct.unpack('>hhh', d[i:i + 6]); i += 6
        elif op == 0x2C:
            a = struct.unpack('>ii', d[i:i + 8]); i += 8
        elif op == 0x42:
            i += 4
        out.append((pc, op, t, a))
    return out


EQ = (0x0B, 0x0C)
BIN = (0x06, 0x07, 0x08, 0x09, 0x0A, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18)


class Script:
    def __init__(self, name, d):
        self.name = name
        self.ins = decode(d)
        self.at = {ins[0]: k for k, ins in enumerate(self.ins)}
        self.summ = {}
        self.glob = None
        self.hits = []      # (命令名, 式)
        self.sets = []      # (変数名式, 値式)

    def summary(self, addr, depth=0):
        if addr in self.summ:
            return self.summ[addr]
        self.summ[addr] = (0, {}, [], [])     # 再帰よけ
        r = self.run(addr, depth + 1)
        self.summ[addr] = r
        return r

    def run(self, start, depth=0, record=True):
        """start から RETN まで。戻り: (引数の枠数, 戻り値の枠の式)"""
        st = []          # 値の式
        base = [0]       # 下に伸ばした枠の数
        saved = {}
        k = self.at.get(start)
        if k is None:
            return (0, {}, [], [])
        hits, sets = [], []
        writes = collections.defaultdict(list)   # 入口より下の枠への書き込み

        def get(idx):    # idx: st の位置（負は下の枠）
            while idx < 0:
                pv = ('p', base[0])
                st.insert(0, pv)
                base[0] += 1
                idx += 1
                for kk in saved:
                    if saved[kk] is not None:
                        saved[kk][0].insert(0, pv)
            return st[idx]

        def pop():
            if not st:
                get(-1)
            return st.pop()

        def slot(off):   # SP からの負のずれ（バイト）を st の位置へ
            return len(st) + off // 4

        def put(idx, v):
            if idx < 0:
                get(idx)
                idx = 0
            st[idx] = v
            # 入口より下（引数・戻り値の枠）
            if idx < base[0]:
                writes[base[0] - idx].append(v)

        steps = 0
        dead = False
        n = len(self.ins)
        while k < n and steps < 200000:
            steps += 1
            pc, op, t, a = self.ins[k]
            if dead:
                if pc in saved and saved[pc] is not None:
                    st[:] = list(saved[pc][0])
                    dead = False
                elif pc in saved:
                    dead = False
                else:
                    k += 1
                    continue
            elif pc in saved and saved[pc] is not None and len(saved[pc][0]) == len(st):
                # 合流: 違う式は alt に
                for i, v in enumerate(saved[pc][0]):
                    if v != st[i]:
                        st[i] = ('alt', [st[i], v])
            if op == 0x01:     # CPDOWNSP
                off, sz = a
                for j in range(sz // 4):
                    src = len(st) - sz // 4 + j
                    put(slot(off) + j, get(src) if src >= 0 else ('u',))
            elif op == 0x02:   # RSADD
                st.append(('u',))
            elif op == 0x03:   # CPTOPSP
                off, sz = a
                i0 = slot(off)
                vals = [get(i0 + j) if i0 + j < len(st) else ('u',) for j in range(sz // 4)]
                # get が下に伸ばすと位置がずれるので取り直す
                i0 = slot(off)
                vals = [st[i0 + j] for j in range(sz // 4)]
                st.extend(vals)
            elif op == 0x04:
                st.append(('c', a[0]) if t == 5 else (('i', a[0]) if t == 3 else ('u',)))
            elif op == 0x05:   # ACTION
                rid, argc = a
                nm, rt, pars = ACTS[rid] if rid < len(ACTS) else ('?%d' % rid, 'void', [])
                args = []
                for p in pars[:argc]:
                    w = TSZ.get(p, 1)
                    if w == 0:
                        args.append(('u',))
                        continue
                    vs = [pop() for _ in range(w)]
                    args.append(vs[0])
                if nm in SHOW:
                    for ai in SHOW[nm]:
                        if ai < len(args):
                            nm2 = nm
                            if nm == 'SetCustomToken' and args and isinstance(args[0], tuple) and args[0][0] == 'i':
                                nm2 = 'SetCustomToken:%d' % args[0][1]
                            hits.append((nm2, args[ai]))
                if nm in KEEP and len(args) > KEEP[nm]:
                    sets.append((args[1], args[KEEP[nm]]))
                w = TSZ.get(rt, 1)
                for j in range(w):
                    st.append(('fn', nm, args) if j == 0 else ('u',))
            elif op in BIN or op in EQ:
                if t == 0x24:
                    sz = a[0] // 4
                    for _ in range(2 * sz):
                        pop()
                    st.append(('u',))
                elif t == 0x3A:
                    for _ in range(6):
                        pop()
                    st.extend([('u',)] * (1 if op in EQ else 3))
                elif t in (0x3B, 0x3C):
                    for _ in range(4):
                        pop()
                    st.extend([('u',)] * 3)
                else:
                    b = pop()
                    a0 = pop()
                    if op == 0x14 and t == 0x23:
                        st.append(cap(('cat', a0, b)))
                    else:
                        st.append(('u',))
            elif op in (0x19, 0x1A, 0x22):
                if not st:
                    get(-1)
            elif op == 0x1B:   # MOVSP
                for _ in range(-a[0] // 4):
                    pop()
            elif op in (0x1D,):  # JMP
                tgt = pc + a[0]
                if tgt > pc and tgt not in saved:
                    saved[tgt] = (list(st),)
                dead = True
            elif op in (0x1F, 0x25):   # JZ JNZ
                pop()
                tgt = pc + a[0]
                if tgt > pc and tgt not in saved:
                    saved[tgt] = (list(st),)
            elif op == 0x1E:   # JSR
                tgt = pc + a[0]
                if depth < 30:
                    nargs, ret, chits, csets = self.summary(tgt, depth)
                else:
                    nargs, ret, chits, csets = 0, {}, [], []
                args = [pop() for _ in range(nargs)]
                for nm_, e_ in chits:
                    hits.append((nm_, cap(subst(e_, args))))
                for k_, v_ in csets:
                    sets.append((subst(k_, args), cap(subst(v_, args))))
                # 引数は上から順に p0, p1 ...（p0 = 最後に積んだもの）
                for depth_k, vals in ret.items():
                    # depth_k: 入口の上から数えた位置（1 = 最上段の引数）。引数より下 = 呼んだ側の枠
                    j = depth_k - nargs
                    if j >= 1:
                        while len(st) - j < 0:
                            get(-1)
                        v = cap(subst(vals, args))
                        st[len(st) - j] = v
            elif op == 0x20:   # RETN
                dead = True
                if not any(pc2 > pc and v is not None for pc2, v in saved.items()):
                    break
            elif op == 0x21:   # DESTRUCT
                sz, keep, ksz = a
                tot = sz // 4
                if len(st) < tot:
                    get(len(st) - tot)
                blk = st[len(st) - tot:]
                del st[len(st) - tot:]
                kk = keep // 4
                st.extend(blk[kk:kk + ksz // 4])
            elif op == 0x2A:   # SAVEBP
                self.glob = list(st)
            elif op == 0x27:   # CPTOPBP
                off, sz = a
                g = self.glob or []
                i0 = len(g) + off // 4
                st.extend([g[i0 + j] if 0 <= i0 + j < len(g) else ('u',) for j in range(sz // 4)])
            elif op == 0x26:   # CPDOWNBP
                off, sz = a
                g = self.glob
                if g is not None:
                    i0 = len(g) + off // 4
                    for j in range(sz // 4):
                        if 0 <= i0 + j < len(g) and st:
                            g[i0 + j] = st[len(st) - sz // 4 + j]
            elif op == 0x2C:   # STORE_STATE: 次の JMP の後ろ = 後で動く塊
                if k + 2 < n:
                    saved.setdefault(self.ins[k + 2][0], (list(st),))
            elif op in (0x23, 0x24, 0x28, 0x29, 0x2B, 0x2D, 0x42):
                pass
            k += 1
        nargs = base[0] - len(st) if len(st) < base[0] else 0
        ret = {}
        for d_, vs in writes.items():
            uniq = []
            for v in vs:
                if v not in uniq:
                    uniq.append(v)
            ret[d_] = uniq[0] if len(uniq) == 1 else ('alt', uniq[:6])
        return (nargs, ret, hits, sets)


def esize(e, lim=120):
    n = 0
    stack = [e]
    while stack and n < lim:
        x = stack.pop()
        n += 1
        if isinstance(x, tuple):
            if x[0] == 'cat':
                stack += [x[1], x[2]]
            elif x[0] == 'alt':
                stack += list(x[1])
            elif x[0] == 'fn':
                stack += list(x[2])
    return n


def cap(e):
    if isinstance(e, tuple) and e[0] == 'alt':
        flat = []
        for x in e[1]:
            for y in (x[1] if isinstance(x, tuple) and x[0] == 'alt' else [x]):
                if y not in flat:
                    flat.append(y)
        e = ('alt', flat[:6]) if len(flat) > 1 else flat[0]
    return e if esize(e) < 120 else ('u',)


def subst(e, args):
    if not isinstance(e, tuple):
        return e
    if e[0] == 'p':
        k = e[1]
        return args[k] if k < len(args) else ('u',)
    if e[0] == 'cat':
        return ('cat', subst(e[1], args), subst(e[2], args))
    if e[0] == 'alt':
        return ('alt', [subst(x, args) for x in e[1]])
    if e[0] == 'fn':
        return ('fn', e[1], [subst(x, args) for x in e[2]])
    return e


def analyze(name, d):
    s = Script(name, d)
    if not s.ins:
        return s
    try:
        _, _, s.hits, s.sets = s.run(13)
    except Exception as ex:      # 読めない台本は飛ばす
        s.hits.append(('ERR', ('c', str(ex).encode())))
    return s


def all_scripts():
    for p in sorted(glob.glob(os.path.join(G, r'data\mod\*.mod'))) + sorted(glob.glob(os.path.join(G, r'data\hk\*.hak'))) + \
            sorted(glob.glob(os.path.join(G, r'data\nwm\*.nwm'))):
        mn = os.path.splitext(os.path.basename(p))[0]
        for rr, t, d in keybif.Erf(p).items():
            if keybif.ext(t) == 'ncs':
                yield mn, rr, d
    for keyf in ('nwn_base.key', 'nwn_retail.key'):
        k = keybif.Key(os.path.join(G, 'data', keyf))
        for rr, t, rid in k.res:
            if keybif.ext(t) == 'ncs':
                yield 'base', rr, keybif.read_bif(k.bif_path(rid >> 20), rid & 0xFFFFF)


if __name__ == '__main__':
    sys.setrecursionlimit(10000)
    res, sets = [], []
    cnt = collections.Counter()
    for mn, rr, d in all_scripts():
        s = analyze(rr, d)
        cnt['scripts'] += 1
        for nm, e in s.hits:
            res.append((mn, rr, nm, e))
        for k_, v in s.sets:
            sets.append((mn, rr, k_, v))
    pickle.dump((res, sets), open(os.path.join(X, 'ncs_flow.pkl'), 'wb'))
    print(dict(cnt), 'hits', len(res), 'sets', len(sets))
