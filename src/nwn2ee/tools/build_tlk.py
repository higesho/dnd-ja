"""訳を集めて日本語の TLK を作る
入力: translation/out/*.tsv（T・B・fix）、translation/ja_fix.tsv（手直し、最優先）、pool/n1.tsv（NWN1 の訳）、pool/dup.tsv（同じ英文の写し）
出力: translation/ja.tsv（番号<TAB>訳、逃がした形）
      ../nwn2jp/files/localization/english/dialog.tlk, dialogee.tlk, ../nwn2jp/files/tlk/westgate.tlk
"""
import os, sys, glob, re
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import tlk

G = os.path.join(W, '..')
FILES = os.path.join(G, 'nwn2jp', 'files')


def unesc(s):
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == '\\' and i + 1 < len(s):
            n = s[i + 1]
            out.append({'n': '\n', 't': '\t', 'r': '\r', '\\': '\\'}.get(n, '\\' + n))
            i += 2
            continue
        out.append(c)
        i += 1
    return ''.join(out)


BR = re.compile(r'\{[^}]*\}')
JA = re.compile(r'[぀-ヿ一-鿿]')


def load_unify():
    u = []
    for ln in open(os.path.join(TR, '統一メモ.tsv'), encoding='utf-8'):
        if ln.startswith('#') or '\t' not in ln:
            continue
        a, b = ln.rstrip('\r\n').split('\t')[:2]
        if a and b:
            u.append((a, b))
    return u


UNIFY = load_unify()
UNIFY_IF = []
for ln in open(os.path.join(TR, '統一メモ_条件.tsv'), encoding='utf-8'):
    if ln.startswith('#') or ln.count('\t') < 2:
        continue
    c, a, b = ln.rstrip('\r\n').split('\t')[:3]
    UNIFY_IF.append((re.compile(c), a, b))


SP1 = re.compile('(?<=[぀-ヿ一-鿿！-～]) (?=[0-9+\-])')
SP2 = re.compile('(?<=[0-9%]) (?=[぀-ヿ一-鿿])')
KEEPSP = set()   # 空白を残す番号（暗号の文など）
for ln in open(os.path.join(TR, 'fix', 'F002.tsv'), encoding='utf-8'):
    a = ln.split('	', 1)
    if a[0].isdigit():
        KEEPSP.add(int(a[0]))


EPAIR = re.compile(r'<([A-Za-z]+)/([A-Za-z]+)>')
JPAIR = re.compile(r'<([^<>/\x00-\x7f][^<>/]*)/([^<>/]+)>')
# 性別の印はゲームが英語の名前で探して TLK の語（4939 Sir → 旦那 など）に置き換える。日本語の印は空になるので英語に戻す
JMAP = {('彼', '彼女'): 'he/she', ('彼の', '彼女の'): 'his/her', ('旦那', '奥様'): 'sir/madam', ('男', '女'): 'man/woman',
        ('閣下', '奥方様'): 'lord/lady', ('昼', '夜'): 'day/night', ('坊主', '嬢ちゃん'): 'lad/lass',
        ('兄弟', '姉妹'): 'brother/sister', ('旦那', '奥さん'): 'mister/missus', ('坊や', 'お嬢ちゃん'): 'boy/girl',
        ('主人', '女主人'): 'master/mistress', ('少年', '少女'): 'boy/girl', ('坊や', '嬢ちゃん'): 'boy/girl',
        ('主', '女主人'): 'master/mistress'}


def fix_pairs(e, j):
    ep = ['%s/%s' % m for m in EPAIR.findall(e)]
    jp = JPAIR.findall(j)
    if jp:
        it = iter(range(len(jp)))

        def rep(m):
            i = next(it)
            k = (m.group(1), m.group(2))
            if k in (('彼', '彼女'), ('彼の', '彼女の')):
                return '<%s>' % JMAP[k]
            if len(jp) == len(ep):
                return '<%s>' % ep[i]
            if k in JMAP:
                return '<%s>' % JMAP[k]
            return '<%s>' % ep[min(i, len(ep) - 1)] if ep else m.group(1)
        j = JPAIR.sub(rep, j)
    # him/her の her は his/her と同じ語（彼女の）になるので、目的語は he/she にする
    j = j.replace('<him/her>', '<he/she>').replace('<Him/Her>', '<He/She>')
    return j


def finish(e, j, r=0):
    """訳の仕上げ: {…}（開発用の注）を英文のものに戻す、表記の統一、日本語と数字の間の空白を取る"""
    be = BR.findall(e)
    bj = BR.findall(j)
    if be and len(be) == len(bj) and be != bj:
        it = iter(be)
        j = BR.sub(lambda m: next(it), j)
    for a, b in UNIFY:
        j = j.replace(a, b)
    for c, a, b in UNIFY_IF:
        if a in j and c.search(e):
            j = j.replace(a, b)
    if r not in KEEPSP:
        j = SP2.sub('', SP1.sub('', j))
    if '<' in j:
        j = fix_pairs(e, j)
    return j


def read_out(p, d):
    for ln in open(p, encoding='utf-8-sig'):
        ln = ln.rstrip('\n').rstrip('\r')
        if not ln or ln.startswith('#'):
            continue
        a = ln.split('\t', 1)
        if len(a) == 2 and a[0].strip().isdigit():
            v = a[1]
            if '\t' in v:   # 話し手の欄が混じったもの（P<TAB>訳 など）
                k, rest = v.split('\t', 1)
                if len(k) <= 40 and not JA.search(k):
                    v = rest
            d[int(a[0])] = v.replace('\t', ' ')


def collect():
    en = load_en()
    ja = {}
    for ln in open(os.path.join(POOL, 'n1.tsv'), encoding='utf-8'):
        a = ln.rstrip('\n').split('\t', 1)
        ja[int(a[0])] = a[1]
    for p in sorted(glob.glob(os.path.join(OUTD, '*.tsv'))):
        read_out(p, ja)
    for p in sorted(glob.glob(os.path.join(TR, 'fix', '*.tsv'))):
        read_out(p, ja)
    fx = os.path.join(TR, 'ja_fix.tsv')
    if os.path.exists(fx):
        read_out(fx, ja)
    # 第1段（T）で訳した英文 → 同じ英文のほかの番号へ
    byen = {}
    for p in sorted(glob.glob(os.path.join(CHUNKS, 'T*.tsv'))):
        if p.endswith('.gloss.tsv'):
            continue
        for ln in open(p, encoding='utf-8'):
            if ln.startswith('#'):
                continue
            a = ln.rstrip('\n').split('\t')
            if len(a) >= 3 and int(a[0]) in ja:
                byen.setdefault(a[2], ja[int(a[0])])
    for ln in open(os.path.join(POOL, 'dup.tsv'), encoding='utf-8'):
        a, b = map(int, ln.split())
        if a not in ja and b in ja:
            ja[a] = ja[b]
    for r, t in en.items():
        if r not in ja and t in byen:
            ja[r] = byen[t]
    ja = {r: finish(en[r], t, r) for r, t in ja.items() if r in en}
    return en, ja


def main():
    en, ja = collect()
    with open(os.path.join(TR, 'ja.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for r in sorted(ja):
            f.write('%d\t%s\n' % (r, ja[r]))
    miss = [r for r in en if r not in ja]
    print('ja', len(ja), 'missing', len(miss))

    def conv(path, out, base=0, only_nonempty=False):
        lang, ents = tlk.read(path, 'utf-8')
        n = 0
        for i, e in enumerate(ents):
            r = base + i
            if only_nonempty and not e['text'].strip():
                continue
            if r in ja and e['text']:
                e['text'] = unesc(ja[r])
                n += 1
        os.makedirs(os.path.dirname(out), exist_ok=True)
        tlk.write(out, lang, ents, 'utf-8')
        print(os.path.basename(out), n, '/', len(ents))

    conv(os.path.join(G, r'localization\english\dialog.tlk'), os.path.join(FILES, r'localization\english\dialog.tlk'))
    conv(os.path.join(G, r'localization\english\dialogee.tlk'), os.path.join(FILES, r'localization\english\dialogee.tlk'), 0, True)
    conv(os.path.join(G, r'tlk\westgate.tlk'), os.path.join(FILES, r'tlk\westgate.tlk'), WG)


if __name__ == '__main__':
    main()
