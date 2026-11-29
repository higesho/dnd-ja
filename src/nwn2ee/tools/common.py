import os, re, collections
W = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
POOL = os.path.join(W, 'pool')
TR = os.path.join(W, 'translation')
CHUNKS = os.path.join(TR, 'chunks')
OUTD = os.path.join(TR, 'out')
IWD2 = os.path.join(W, r'..\..\Icewind Dale 2\jp_work\translation')
N1 = os.path.join(W, r'..\..\Neverwinter Nights Enhanced Edition\jp_work')
N1TR = os.path.join(N1, 'translation')
WG = 0x01000000


def esc(s):
    return s.replace('\\', '\\\\').replace('\t', '\\t').replace('\r', '\\r').replace('\n', '\\n')


def load_n1():
    """NWN1 の英文（逃がした形）→ 訳"""
    en1 = {}
    for ln in open(os.path.join(N1, 'pool', 'tlk_en.tsv'), encoding='utf-8'):
        r, t = ln.rstrip('\n').split('\t', 1)
        en1.setdefault(t, int(r))
    ja1 = {}
    for ln in open(os.path.join(N1TR, 'ja.tsv'), encoding='utf-8'):
        a = ln.rstrip('\n').split('\t', 1)
        if len(a) == 2:
            ja1[int(a[0])] = a[1]
    return {t: ja1[r] for t, r in en1.items() if r in ja1 and ja1[r].strip()}


def load_en():
    en = {}
    for ln in open(os.path.join(POOL, 'tlk_en.tsv'), encoding='utf-8'):
        r, t = ln.rstrip('\n').split('\t', 1)
        en[int(r)] = t
    return en


def load_usage():
    u = collections.defaultdict(list)
    for ln in open(os.path.join(POOL, 'usage.tsv'), encoding='utf-8'):
        r, k, s = ln.rstrip('\n').split('\t')
        u[int(r)].append((k, s))
    return u


def read_tsv2(path):
    d = {}
    if not os.path.exists(path):
        return d
    for ln in open(path, encoding='utf-8'):
        p = ln.rstrip('\n').split('\t')
        if len(p) >= 2 and p[0].strip() and not p[0].startswith('#'):
            d[p[0].strip()] = p[1].strip()
    return d


def load_ref_gloss():
    """参考訳: 基本の用語集（最優先）＋ NWN の用語集（できたら）＋ IWD2 の用語集・名前集"""
    g = {}
    for f in (os.path.join(IWD2, '名前集.tsv'), os.path.join(IWD2, '用語集.tsv')):
        for k, v in read_tsv2(f).items():
            g[k] = ('IWD2', v)
    for k, v in read_tsv2(os.path.join(N1TR, '用語集.tsv')).items():
        g[k] = ('NWN1', v)
    for k, v in read_tsv2(os.path.join(N1TR, '用語集_基本.tsv')).items():
        g[k] = ('NWN1', v)
    for k, v in read_tsv2(os.path.join(TR, '用語集.tsv')).items():
        g[k] = ('NWN2', v)
    for k, v in read_tsv2(os.path.join(TR, '用語集_基本.tsv')).items():
        g[k] = ('基本', v)
    return g


_wordre = re.compile(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'\-]*")


def find_terms(text, g, maxw=6):
    """text に現れる用語集の語（語の区切りで一致）"""
    words = _wordre.findall(text)
    found = set()
    for i in range(len(words)):
        for n in range(1, maxw + 1):
            if i + n > len(words):
                break
            k = ' '.join(words[i:i + n])
            if k in g:
                found.add(k)
    # 区切り記号入りの語（Half-Orc など）はそのまま検索
    return found


_lowfreq = None


def lowfreq():
    global _lowfreq
    if _lowfreq is None:
        import collections
        _lowfreq = collections.Counter()
        for t in load_en().values():
            for w in re.findall(r"[a-z][a-z']+", t):
                _lowfreq[w] += 1
    return _lowfreq


def write_gloss(name, text, g, extra=None):
    found = find_terms(text, g)
    lf = lowfreq()
    # 1 文字・2 文字の一般語は省く
    rows = []
    for k in sorted(found, key=lambda x: (-len(x), x)):
        src, v = g[k]
        if len(k) < 3 and src != '基本':
            continue
        if src == 'IWD2' and k[0].islower():
            continue
        note = '' if src in ('基本', 'NWN2') else '参考(%s)' % src
        if ' ' not in k and lf[k.lower()] >= 5:
            note = (note + ' ' if note else '') + '名前・用語のときだけこの訳。普通の英単語（文頭の Will you… など）のときは文脈どおり訳す'
        rows.append('%s\t%s\t%s' % (k, v, note))
    with open(os.path.join(CHUNKS, name + '.gloss.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('# 用語集（英語<TAB>訳<TAB>注）。注が空の語は必ずこの訳を使う。「参考」は別の作品での訳なので、合わなければ変えてよい\n')
        f.write('\n'.join(rows) + ('\n' if rows else ''))
