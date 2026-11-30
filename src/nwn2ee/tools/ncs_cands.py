"""台本の文のうち画面に出そうなものを候補として集め、NWN1 の訳（ncs.tsv）で引けるものは訳を添える。
translation/ncs_cands.tsv に 英語<TAB>NWN1 の訳<TAB>種類<TAB>出どころ<TAB>行 を書く。
"""
import os, re, collections

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N1 = r"L:\Games\GOG\TocaRaceDriver3\Neverwinter Nights Enhanced Edition\bin\win32\nwnjp\ncs.tsv"
SRC = os.path.join(W, 'translation', 'report_ncs_ctx.tsv')
OUT = os.path.join(W, 'translation', 'ncs_cands.tsv')

n1 = {}
for ln in open(N1, encoding='utf-8'):
    a = ln.rstrip('\n').split('\t')
    if len(a) >= 2:
        n1[a[0]] = a[1]

DBG = re.compile(r'debug|DEBUG|Debug|ResRef|resref|[Tt]ag\b|variable|script|2da|Tlk|\bint\b|Local|Global|invalid|obsolete|ERROR|Error|error|'
                 r'WARNING|Warning|^\s*[a-z_0-9]+\s*[:=]|\*\*\*|Row|nw_|x0_|x2_|gr_|ga_|gc_|ka_|kp_|' r'[A-Za-z]+_[A-Za-z]+')
rows = collections.OrderedDict()
for ln in open(SRC, encoding='utf-8'):
    a = ln.rstrip('\n').split('\t')
    if len(a) < 4:
        continue
    k, s, w, line = a[:4]
    if k in ('log', 'comment'):
        continue
    if DBG.search(s):
        continue
    if k != 'show':
        # 表示の関数の外で使われるものは、文らしいもの（大文字で始まり空白を含む）か、定数の代入だけ
        if not (re.match(r'[A-Z]', s) and ' ' in s.strip()):
            continue
    rows.setdefault(s, (k, w, line))
with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    for s, (k, w, line) in rows.items():
        f.write('%s\t%s\t%s\t%s\t%s\n' % (s, n1.get(s, ''), k, w, line[:160]))
print(len(rows), 'with nwn1', sum(1 for s in rows if s in n1), '->', OUT)
