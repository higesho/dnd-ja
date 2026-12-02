"""画面に出す命令に渡す文が + でつないだもののとき、DLL の照合（丸ごと・頭・尻）で訳が当たるかを .nss から調べる。
引数の式を + で分け、文字列の定数の部分のうち訳が当たらないものが残るものを出す。
同じ関数の中で `s = 式;` と組み立てた変数は一段だけ展開する。
translation/report_concat.tsv に 判定<TAB>台本<TAB>命令<TAB>式 を書く。
"""
import os, sys, glob, zipfile, re, collections
sys.path.insert(0, os.path.dirname(__file__))
import keybif

G = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
W = os.path.join(G, 'jp_work')
CMDS = {'ActionSpeakString': 0, 'SpeakString': 0, 'SetCustomToken': 1, 'SendMessageToPC': 1, 'FloatingTextStringOnCreature': 0,
        'SendMessageToAllDMs': 0, 'SetFirstName': 1, 'SetLastName': 1, 'SetDescription': 1, 'SetNoticeText': 1,
        'SetKeyRequiredFeedbackMessage': 1, 'DisplayMessageBox': 2, 'SetGUIObjectText': 4}

full, pre, suf = {}, {}, {}
for l in open(os.path.join(W, 'nwn2jp_dev', 'ncs.tsv'), encoding='utf-8'):
    if l.startswith('#') or '\t' not in l:
        continue
    k, v = l.rstrip('\n').split('\t', 1)
    full[k] = v
    if k.endswith(' ') or k.endswith(':'):
        pre[k] = v
    if k.startswith(' '):
        suf[k] = v

nss = {}
for p in sorted(glob.glob(os.path.join(G, 'modules', '*.mod')) + glob.glob(os.path.join(G, 'hak', '*.hak'))):
    mn = os.path.splitext(os.path.basename(p))[0]
    for rr, t, d in keybif.Erf(p).items():
        if keybif.ext(t) == 'nss':
            nss.setdefault(rr.lower(), (mn, d.decode('cp1252', 'replace')))
for p in glob.glob(os.path.join(G, 'campaigns', '*', '*.nss')):
    b = os.path.basename(p).lower()[:-4]
    nss.setdefault(b, (os.path.basename(os.path.dirname(p)), open(p, 'rb').read().decode('cp1252', 'replace')))
for p in sorted(glob.glob(os.path.join(G, 'data', '*.zip')) + glob.glob(os.path.join(G, 'enhanced', 'data', '*.zip'))):
    z = zipfile.ZipFile(p)
    for n in z.namelist():
        b = os.path.basename(n).lower()
        if b.endswith('.nss'):
            nss.setdefault(b[:-4], (os.path.basename(p), z.read(n).decode('cp1252', 'replace')))
print('nss', len(nss))


def strip_comments(s):
    out, i, n = [], 0, len(s)
    while i < n:
        if s.startswith('//', i):
            j = s.find('\n', i)
            i = n if j < 0 else j
        elif s.startswith('/*', i):
            j = s.find('*/', i + 2)
            i = n if j < 0 else j + 2
        elif s[i] == '"':
            j = i + 1
            while j < n and s[j] != '"':
                j += 2 if s[j] == '\\' else 1
            out.append(s[i:j + 1])
            i = j + 1
        else:
            out.append(s[i])
            i += 1
    return ''.join(out)


def split_args(s, start):
    """s[start] は '(' の次。引数のリストと閉じ括弧の位置"""
    args, depth, cur, i = [], 0, [], start
    while i < len(s):
        c = s[i]
        if c == '"':
            j = i + 1
            while j < len(s) and s[j] != '"':
                j += 2 if s[j] == '\\' else 1
            cur.append(s[i:j + 1])
            i = j + 1
            continue
        if c in '([':
            depth += 1
        elif c in ')]':
            if depth == 0:
                args.append(''.join(cur).strip())
                return args, i
            depth -= 1
        elif c == ',' and depth == 0:
            args.append(''.join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    return args, i


def split_plus(e):
    parts, depth, cur, i = [], 0, [], 0
    while i < len(e):
        c = e[i]
        if c == '"':
            j = i + 1
            while j < len(e) and e[j] != '"':
                j += 2 if e[j] == '\\' else 1
            cur.append(e[i:j + 1])
            i = j + 1
            continue
        if c in '([':
            depth += 1
        elif c in ')]':
            depth -= 1
        if c == '+' and depth == 0:
            parts.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    parts.append(''.join(cur).strip())
    return parts


LIT = re.compile(r'^"((?:[^"\\]|\\.)*)"$')


def lit(p):
    m = LIT.match(p)
    return m.group(1).replace('\\n', '\n').replace('\\"', '"').replace('\\\\', '\\') if m else None


def judge(parts):
    """つないだ部分のリスト → (判定, 残る英語の定数)"""
    lits = [(i, lit(p)) for i, p in enumerate(parts)]
    if all(v is not None for _, v in lits):
        s = ''.join(v for _, v in lits)
        return ('ok' if s in full else 'miss'), ([s] if s not in full else [])
    left = []
    cover = set()
    # 頭: 最初の部分が定数で、頭の鍵が当たる
    if lits[0][1] is not None:
        s0 = lits[0][1]
        if s0 in pre or any(s0.startswith(k) and len(k) == len(s0) for k in pre):
            cover.add(0)
    if lits[-1][1] is not None:
        s1 = lits[-1][1]
        if s1 in suf:
            cover.add(len(parts) - 1)
    for i, v in lits:
        if v is not None and i not in cover and re.search('[A-Za-z]{2,}', v):
            left.append(v)
    if not left:
        return 'ok', []
    if len(left) < sum(1 for _, v in lits if v is not None and re.search('[A-Za-z]{2,}', v)):
        return 'mixed', left
    return 'english', left


DEBUG = re.compile(r'debug|DEBUG|ERROR|Error|WARNING|\b\w+\(\)|=\s*$|^\s*\w+ = |\[|script|Script|::|fired|invalid|Invalid|not found|TRUE|FALSE|GetIs|iSpell|resref|ResRef')
rows = []
for name, (src, text) in sorted(nss.items()):
    s = strip_comments(text)
    assigns = {}
    for m in re.finditer(r'(?:string\s+)?\b(s\w*|str\w*)\s*(\+?=)\s*([^;]*);', s):
        assigns.setdefault(m.group(1), []).append((m.group(2), m.group(3)))
    for m in re.finditer(r'\b(' + '|'.join(CMDS) + r')\s*\(', s):
        cmd = m.group(1)
        args, end = split_args(s, m.end())
        k = CMDS[cmd]
        if k >= len(args):
            continue
        e = args[k]
        parts = split_plus(e)
        # 変数一つだけなら、組み立てを一段だけ展開
        if len(parts) == 1 and re.fullmatch(r'\w+', parts[0]) and parts[0] in assigns:
            ex = []
            for op, rhs in assigns[parts[0]]:
                if op == '=':
                    ex = split_plus(rhs)
                else:
                    ex = ex + split_plus(rhs)
            if any(lit(p) is not None for p in ex):
                parts = ex
        if not any(lit(p) is not None and re.search('[A-Za-z]{2,}', lit(p)) for p in parts):
            continue
        j, left = judge(parts)
        if j == 'ok':
            continue
        expr = ' + '.join(parts).replace('\n', ' ')
        kind = 'debug' if (DEBUG.search(expr) or 'debug' in name or 'test' in name or 'cheat' in name) else 'play'
        rows.append((kind, j, src + '/' + name, cmd, expr[:300], ' | '.join(left)[:200]))
c = collections.Counter((r[0], r[1]) for r in rows)
for k in sorted(c):
    print(k, c[k])
with open(os.path.join(W, 'translation', 'report_concat.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for r in sorted(rows):
        f.write('\t'.join(x.replace('\t', ' ') for x in r) + '\n')
