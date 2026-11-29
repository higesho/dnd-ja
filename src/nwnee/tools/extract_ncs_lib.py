"""extract_ncs.py の台本の文字列の読み出し（ほかの道具から使う）"""
import re, struct


def strings(d):
    out = []
    i = 13
    n = len(d)
    while i < n - 3:
        if d[i] == 0x04 and d[i + 1] == 0x05:
            ln = struct.unpack('>H', d[i + 2:i + 4])[0]
            out.append(d[i + 4:i + 4 + ln].decode('cp1252', 'replace'))
            i += 4 + ln
        else:
            i += 1
    return out


def looks_text(s):
    t = s.strip()
    if len(t) < 4 or not re.search(r'[A-Za-z]', t):
        return False
    if re.fullmatch(r'[\w\-\.]+', t):        # 識別子・タグ・ファイル名
        return False
    if not re.search(r'[a-z]{2,}', t):
        return False
    if re.search(r'\b(nw_|x[0-9]_|os_|sg_|km_|ww_)\w+\(', t):
        return False
    return bool(re.search(r"[A-Za-z]{2,}[ ,.!?']", t) or ' ' in t)
