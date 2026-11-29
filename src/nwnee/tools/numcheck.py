import re, collections
KD = {'〇': 0, '一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}
KU = {'十': 10, '百': 100, '千': 1000}


def kan2int(s):
    if all(c in KD for c in s):          # 一三四〇
        return int(''.join(str(KD[c]) for c in s))
    total, sect, num = 0, 0, 0
    for c in s:
        if c in KD:
            num = KD[c]
        elif c in KU:
            sect += (num or 1) * KU[c]
            num = 0
        elif c == '万':
            total += (sect + num) * 10000
            sect, num = 0, 0
    return total + sect + num


def nums_en(s):
    s = re.sub(r'(?<=\d),(?=\d{3})', '', s)
    return collections.Counter(int(x) for x in re.findall(r'\d+', s))


def nums_ja(s):
    s = re.sub(r'(?<=\d),(?=\d{3})', '', s)
    s = re.sub(r'[０-９]', lambda m: chr(ord(m.group()) - 0xfee0), s)
    c = collections.Counter(int(x) for x in re.findall(r'\d+', s))
    for m in re.findall(r'[〇一二三四五六七八九十百千万]+', s):
        if re.search(r'[〇二三四五六七八九十百千万]', m) or len(m) > 1:
            c[kan2int(m)] += 1
    return c
