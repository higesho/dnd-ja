"""英文の <StartCheck>[…]</Start> などの色の印が訳で抜けたとき、訳の中の対応する括弧に印を付け直す"""
import re

SEG = re.compile(r'<(Start\w+)>(.*?)</Start>', re.S)
BR = re.compile(r'\[[^\[\]<>]{1,30}\]|〈[^〈〉<>]{1,30}〉|【[^【】<>]{1,30}】')


def fix_start(e, t):
    segs = SEG.findall(e)
    if not segs or t.count('<Start') >= len(segs):
        return t
    if '<Start' in t:
        return t
    es = e.strip()
    # 文全体が一つの印のとき
    if len(segs) == 1 and SEG.fullmatch(es):
        tag = segs[0][0]
        inner = t.strip()
        return '<%s>%s</Start>' % (tag, inner)
    out, pos = [], 0
    for tag, c in segs:
        if not re.fullmatch(r'\s*\[[^\]]*\]\s*', c):
            continue
        m = BR.search(t, pos)
        if not m:
            break
        inner = m.group()[1:-1]
        out.append(t[pos:m.start()])
        out.append('<%s>[%s]</Start>' % (tag, inner))
        pos = m.end()
        # 括弧の直後の全角空白は半角に
        if t[pos:pos + 1] == '\u3000':
            out.append(' ')
            pos += 1
    out.append(t[pos:])
    return ''.join(out)


CANON = {'Persuade': '説得', 'Success': '成功', 'Successful': '成功', 'Failure': '失敗', 'Failed': '失敗', 'Fail': '失敗',
         'Insight': '洞察', 'Lie': '嘘', 'Intimidate': '威圧', 'Lore': '知識', 'Bluff': 'はったり', 'Flirt': '誘惑',
         'Attack': '攻撃', 'Constitution': '耐久力', 'Dexterity': '敏捷力', 'Intelligence': '知力', 'Strength': '筋力',
         'Wisdom': '判断力', 'Charisma': '魅力', 'Threaten': '脅迫', 'Persuade - lie': '説得・嘘',
         'Persuade - Lie': '説得・嘘', 'Spellcraft': '呪文学', 'Taunt': '挑発', 'Heal': '治療', 'Perform': '芸能',
         'Pick Pocket': 'スリ', 'Animal Empathy': '動物共感', 'Use Magic Device': '魔法装置使用', 'hic': 'ひっく', 'Hic': 'ひっく'}


def canon_start(e, t):
    es = SEG.findall(e)
    ts = list(SEG.finditer(t))
    if not es or len(es) != len(ts):
        return t
    out, pos = [], 0
    for (tag, c), m in zip(es, ts):
        k = c.strip()
        if k.startswith('[') and k.endswith(']') and k[1:-1] in CANON:
            out.append(t[pos:m.start()])
            out.append('<%s>[%s]</Start>' % (m.group(1), CANON[k[1:-1]]))
            pos = m.end()
    out.append(t[pos:])
    return ''.join(out)


def fix_all(e, t):
    return canon_start(e, fix_start(e, t))
