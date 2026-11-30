"""translation/toolset/ts_fix.tsv の置き換え記号と改行の数を、英文・元の訳と比べる"""
import os, pickle, re
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
en, ja = pickle.load(open('x/tlk_enja.pkl', 'rb'))
pat = re.compile(r'%[a-z0-9]|<[A-Za-z/][^>]*>')
BS = chr(92)
bad = 0
for line in open('translation/toolset/ts_fix.tsv', encoding='utf-8'):
    p = line.rstrip('\n').split('\t')
    if not p[0].isdigit():
        continue
    r = int(p[0])
    new = p[1]
    if sorted(pat.findall(en[r]['text'])) != sorted(pat.findall(new)):
        print('TOKEN', r)
        bad += 1
    old_n = ja[r]['text'].count('\n')
    new_n = new.count(BS + 'n')
    if old_n != new_n:
        print('NL', r, old_n, new_n)
        bad += 1
print('bad', bad)
