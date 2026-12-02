"""report_ncs_ctx.tsv の show / other / nosrc の文のうち、nwn2jp_dev\\ncs.tsv で（丸ごと・頭・尻の一致で）訳が当たらないものを
translation/report_ncs_miss.tsv に書く。"""
import os, collections
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
full, pre, suf = set(), [], []
for l in open(os.path.join(W, 'nwn2jp_dev', 'ncs.tsv'), encoding='utf-8'):
    if l.startswith('#') or '\t' not in l:
        continue
    k = l.rstrip('\n').split('\t')[0]
    full.add(k)
    if k.endswith(' ') or k.endswith(':'):
        pre.append(k)
    if k.startswith(' '):
        suf.append(k)
c = collections.Counter()
out = open(os.path.join(W, 'translation', 'report_ncs_miss.tsv'), 'w', encoding='utf-8', newline='\n')
for l in open(os.path.join(W, 'translation', 'report_ncs_ctx.tsv'), encoding='utf-8'):
    a = l.rstrip('\n').split('\t')
    if len(a) < 2:
        continue
    k, s = a[0], a[1]
    hit = 'full' if s in full else ('part' if any(s.startswith(p) for p in pre) or any(s.endswith(p) for p in suf) else '')
    c[(k, hit)] += 1
    if not hit and k in ('show', 'other', 'nosrc'):
        out.write(l)
for k in sorted(c, key=lambda x: (x[0][:10], x[1])):
    print(k[0][:10], k[1], c[k])
