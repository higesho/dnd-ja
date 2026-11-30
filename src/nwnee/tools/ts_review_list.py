"""ツールセットで使う文字列のうち、ゲームのデータで使われないものを見直し用に書き出す
  出力: translation/toolset/review_in.tsv  (strref, seen, en, ja)"""
import os, pickle
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
en, ja = pickle.load(open('x/tlk_enja.pkl', 'rb'))
refs = set(int(x) for x in open('x/ts_refs.txt'))
use = set()
for line in open('pool/usage.tsv', encoding='utf-8'):
    p = line.split('\t', 2)
    if p[0].isdigit():
        use.add(int(p[0]))
sel = set(r for r in refs if r not in use and en[r]['text'])
for a, b in [(7087, 8017), (67087, 67250)]:
    sel |= set(r for r in range(a, b + 1) if r not in use and en[r]['text'])


def esc(s):
    return s.replace('\\', '\\\\').replace('\t', '\\t').replace('\r', '\\r').replace('\n', '\\n')


rows = sorted(sel)
os.makedirs('translation/toolset', exist_ok=True)
with open('translation/toolset/review_in.tsv', 'w', encoding='utf-8') as f:
    f.write('strref\tseen\ten\tja\n')
    for r in rows:
        f.write('%d\t%d\t%s\t%s\n' % (r, r in refs, esc(en[r]['text']), esc(ja[r]['text'])))
print(len(rows), sum(len(en[r]['text']) for r in rows))
