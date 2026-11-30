# ゲームの TLK（英語・日本語）から短い語の対訳表を作る（ツールセットの訳で用語をそろえるため）
import sys, os, collections
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
import tlk
G = os.path.join(os.path.dirname(__file__), '..', '..')
_, en = tlk.read(os.path.join(G, 'dialog.tlk'))
_, ja = tlk.read(os.path.join(G, 'nwn2jp', 'files', 'localization', 'english', 'dialog.tlk'), 'utf-8')
m = collections.defaultdict(collections.Counter)
for i, e in enumerate(en):
    t = e['text'].strip()
    if not t or len(t) > 40 or '\n' in t: continue
    if i < len(ja) and ja[i]['text'] and ja[i]['text'] != t:
        m[t][ja[i]['text'].strip()] += 1
with open(os.path.join(os.path.dirname(__file__), 'terms_tlk.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('# ゲームの訳（英語<TAB>日本語、使われた数の多い順）\n')
    for k in sorted(m, key=str.lower):
        f.write(k + '\t' + ' / '.join(v for v, _ in m[k].most_common(3)) + '\n')
print(len(m))
