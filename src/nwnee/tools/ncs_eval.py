"""ncs_flow.py の結果（画面に出す命令へ渡る文の式）に、DLL と同じ訳し方（定数・途中の値を取り出すたびに表の丸ごと→名前の型→前後の一致）を当て、
英語が残る・英日が混ざる所を translation/report_flow.tsv に書く。
  種類: EN = 訳の無い英文の定数だけ / MIX = 訳した部分と英語の部分が混ざる / VAR = 変数や 2da の値で英語が残りそうなもの
"""
import os, sys, re, pickle, collections, itertools, json
sys.path.insert(0, os.path.dirname(__file__))
import keybif
sys.argv = sys.argv[:1]
import test_idtmpl as TI

G = keybif.GAME
X = os.path.join(G, r'jp_work\x')
OUT = os.path.join(G, r'jp_work\translation\report_flow.tsv')

NCS = {}
for k, v in TI.NCS.items():
    NCS[k] = v
    try:
        NCS.setdefault(k.encode('utf-8').decode('cp1252'), v)
    except Exception:
        pass
LENS = sorted({len(k) for k in NCS}, reverse=True)
DT, RR = [], []
for _ln in open(os.path.join(G, r'jp_work\translation\idtmpl.tsv'), encoding='utf-8'):
    _a = _ln.rstrip('\n').split('\t')
    if _a[0] == 'D' and len(_a) >= 3:
        DT.append((_a[1], _a[2]))
    elif _a[0] == 'R' and len(_a) >= 3:
        RR.append((_a[1], _a[2]))
RR.sort(key=lambda x: -len(x[0]))


def r_fix(s):
    if not RR or not re.search(r'[^\x00-\x7f]', s):
        return s
    out, i, n = [], 0, len(s)
    A = lambda c: c.isascii() and c.isalpha()
    while i < n:
        hit = None
        if not (i > 0 and A(s[i - 1])):
            for en, ja in RR:
                L = len(en)
                if s.startswith(en, i) and not (i + L < n and A(s[i + L])):
                    hit = (en, ja)
                    break
        if not hit:
            out.append(s[i])
            i += 1
            continue
        if len(out) >= 2 and out[-1] == ' ' and not out[-2].isascii():
            out.pop()
        out.append(hit[1])
        i += len(hit[0])
        if i + 1 < n and s[i] == ' ' and not s[i + 1].isascii():
            i += 1
    return ''.join(out)


import raw_flow_lib as RF

SCR = set(x.lower() for x in open(os.path.join(G, r'bin\win32\nwnjp\idtmpl.tsv'), encoding='utf-8').read().split('\n')
          if x.startswith('S\t') for x in [x.split('\t')[1]])


def tr(s):
    """DLL の my_PopStr と同じ。訳せたら (訳, 方法)、だめなら (s, None)"""
    if len(s) < 2:
        return s, None
    if s in NCS:
        return NCS[s], 'whole'
    if len(s) > 8:
        r = TI.tryt(TI.N, s) if hasattr(TI, 'tryt') else None
        if r:
            return r, 'name'
    if ' ' not in s:
        return s, None
    pj = sj = None
    pl = sl = 0
    n = len(s)
    A = lambda c: c.isascii() and c.isalpha()
    for L in LENS:
        if L >= n or L < 3:
            continue
        if L > pl and not (A(s[L - 1]) and A(s[L])) and s[:L] in NCS:
            pj, pl = NCS[s[:L]], L
        if L > sl and not (A(s[n - L - 1]) and A(s[n - L])) and s[n - L:] in NCS:
            sj, sl = NCS[s[n - L:]], L
    if pl + sl > n:
        sl = 0
        sj = None
    if pj or sj:
        return (pj or '') + s[pl:n - sl] + (sj or ''), 'part'
    return s, None


def english(s):
    """英語の語が残っているか（色の印・記号・数・名前らしい 1 語は除く）"""
    t = re.sub(r'<c...>|</c>|<[A-Z/][A-Za-z0-9_]*>', ' ', s)
    return re.search(r'[A-Za-z]{3,}[^A-Za-z]+[A-Za-z]{2,}|\b[a-z]{3,}\b', t) is not None


# 値の出どころの種類
SAFE_FN = {'IntToString', 'FloatToString', 'GetName', 'GetStringByStrRef', 'ObjectToString', 'GetCampaignString',
           'IntToHexString', 'GetStringLength', 'RandomName', 'GetPCPlayerName', 'GetDeity', 'GetSubRace',
           'GetPCPublicCDKey', 'GetPCIPAddress', 'GetResRef', 'GetModuleName'}
PASS_FN = {'GetStringUpperCase': 0, 'GetStringLowerCase': 0, 'GetStringLeft': 0, 'GetStringRight': 0, 'GetSubString': 0}


def lit(e):
    return e[1].decode('cp1252', 'replace') if isinstance(e, tuple) and e[0] == 'c' else None


def variants(e, lim=8):
    """式を、取り出しのたびに訳した結果の部品列の候補にする。部品 = (文字列, 種類) 種類: J 訳 / E 英 / N 中立 / V:出どころ"""
    if not isinstance(e, tuple):
        return [[('?', 'V:?')]]
    k = e[0]
    if k == 'c':
        s = lit(e)
        t, how = tr(s)
        if how:
            kind = 'J' if not english(t) else ('M' if re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', t) else 'E')
            return [[(t, kind)]]
        return [[(s, 'E' if english(s) else 'N')]]
    if k == 'cat':
        out = []
        for a, b in itertools.islice(itertools.product(variants(e[1], lim), variants(e[2], lim)), lim):
            out.append(a + b)
        return out
    if k == 'alt':
        out = []
        for x in e[1]:
            out += variants(x, lim)
        return out[:lim]
    if k == 'fn':
        nm, args = e[1], e[2]
        if nm in SAFE_FN:
            return [[('{%s}' % nm, 'N')]]
        if nm in PASS_FN and args:
            return variants(args[PASS_FN[nm]], lim)
        if nm == 'GetLocalString' and len(args) > 1 and lit(args[1]) is not None:
            return [[('{var:%s}' % lit(args[1]), 'V:var:' + lit(args[1]))]]
        if nm == 'Get2DAString' and len(args) > 1 and lit(args[0]) is not None:
            return [[('{2da:%s.%s}' % (lit(args[0]), lit(args[1]) or '?'), 'V:2da:%s.%s' % (lit(args[0]), lit(args[1]) or '?'))]]
        return [[('{%s}' % nm, 'V:fn:' + nm)]]
    if k == 'p':
        return [[('{arg}', 'V:arg')]]
    return [[('{?}', 'V:?')]]


DEBUG = re.compile(r'DEBUG|debug|ERROR|Error:|ERR:|WARNING|::|\(\)|\bo[A-Z]\w+|\bs[A-Z]\w+ |\bn[A-Z]\w+ |TEST|test |^\s*\*\*\*|'
                   r'\bscript\b|\bvar(iable)?\b|\bresref\b|\btag\b|\bnPlot|\bLocal|\binvalid\b|Invalid|nw_|x[0-3]_|_inc_', re.I)


if __name__ == '__main__':
    res, sets = pickle.load(open(os.path.join(X, 'ncs_flow.pkl'), 'rb'))
    rows = collections.OrderedDict()
    cnt = collections.Counter()
    for mn, rr, fn, e in res:
        listed = rr.lower() in SCR
        if listed or (DT and isinstance(e, tuple) and e[0] in ('c', 'alt')):
            vv = []
            for raw in RF.raw(e):
                t = TI.tryt(DT, raw) if (DT and not listed) else None
                if t is None and listed:
                    lines = []
                    for line in raw.split('\n'):
                        r1 = TI.tryt(TI.T, line) if line else ''
                        if r1 is None:
                            r1, _ = tr(line)
                        lines.append(r1)
                    t = '\n'.join(lines)
                if t is None:
                    vv = None
                    break
                t = r_fix(t)
                vv.append([(t, 'J' if not english(t) else ('M' if re.search(r'[぀-ヿ一-鿿]', t) else 'E'))])
            if vv is None:
                vv = [[(r_fix(''.join(x for x, _ in v)), 'J' if not english(r_fix(''.join(x for x, _ in v))) else 'M')] if any(k in 'JM' for _, k in v) and any(k == 'E' for _, k in v) else v for v in variants(e)]
        else:
            vv = []
            for v in variants(e):
                txt = ''.join(x for x, _ in v)
                fx = r_fix(txt)
                if fx != txt:
                    vv.append([(fx, 'J' if not english(fx) else 'M')])
                else:
                    vv.append(v)
        for v in vv:
            text = ''.join(s for s, _ in v)
            kinds = {k for _, k in v}
            consts = ''.join(s for s, k in v if not k.startswith('V'))
            if DEBUG.search(''.join(s for s, k in v)):
                continue
            has_e = 'E' in kinds or 'M' in kinds
            has_j = 'J' in kinds or 'M' in kinds
            vs = sorted(k[2:] for k in kinds if k.startswith('V:') and k not in ('V:arg', 'V:?'))
            nj = sum(1 for _, k in v if k == 'J')
            if has_e and has_j:
                cls = 'MIX'
            elif not has_e and nj >= 2 or (nj >= 1 and any(k.startswith('V') for _, k in v)):
                cls = 'JJ'
            elif has_e:
                cls = 'EN'
            elif vs and any(k.startswith('var:') or k.startswith('2da:') for k in vs):
                cls = 'VAR'
            else:
                continue
            key = (cls, fn, text)
            if key not in rows:
                rows[key] = set()
            rows[key].add('%s/%s' % (mn, rr))
    for (cls, fn, text), w in rows.items():
        cnt[cls] += 1
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        for (cls, fn, text), w in sorted(rows.items(), key=lambda r: (r[0][0], sorted(r[1])[0])):
            t = text.replace('\n', '\\n').replace('\t', '\\t')
            f.write('%s\t%s\t%s\t%d\t%s\n' % (cls, fn, t, len(w), ' '.join(sorted(w)[:3])))
    print(dict(cnt), '->', OUT)
