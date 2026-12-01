"""冒険の文（E）・台本の文（S）の訳を検査する: check_emb.py E|S"""
import os, sys, re, glob, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from unify_ja import finish, JCH

kind = sys.argv[1] if len(sys.argv) > 1 else 'E'
ids = {}
for pf in {'E': ('emb.tsv', 'emb_dlc.tsv'), 'S': ('ncs.tsv', 'ncs_dlc.tsv'), 'F': ('emb_dlc2.tsv',), 'U': ('ncs_dlc2.tsv',)}[kind]:
    pool = os.path.join(POOL, pf)
    if not os.path.exists(pool):
        continue
    for ln in open(pool, encoding='utf-8', errors='replace'):
        a = ln.rstrip('\n').split('\t', 1)
        ids[int(a[0])] = a[1]
ja, src = {}, {}
for p in sorted(glob.glob(os.path.join(OUTD, kind + '*.tsv'))):
    for ln in open(p, encoding='utf-8-sig'):
        a = ln.rstrip('\n').split('\t', 1)
        if len(a) == 2 and a[0].strip().isdigit():
            ja[int(a[0])] = a[1].strip('\r')
            src[int(a[0])] = os.path.basename(p)
TOK = re.compile(r'<[^<> ]{1,40}>')
G = re.compile(r'<(he/she|him/her|his/her|his/hers|man/woman|He/She|His/Her|Him/Her|lord/lady|Lord/Lady|boy/girl|sir/madam|Sir/Madam|master/mistress|bro/sis|brother/sister|lad/lass|race|Race|Lad/Lass|Brother/Sister|FirstName|FullName|LastName)>')
rep = collections.defaultdict(list)
for i, e in ids.items():
    t = ja.get(i)
    if t is None:
        rep['missing'].append((i, e, ''))
        continue
    t = finish(e, t)
    a = collections.Counter(x for x in TOK.findall(e) if not G.fullmatch(x))
    b = collections.Counter(x for x in TOK.findall(t) if not G.fullmatch(x))
    if a != b:
        rep['token'].append((i, e, t))
    if re.search('[A-Za-z]{4,}', re.sub(r'<[^<>]*>', '', t)) and len(e) > 12 and not re.search(JCH, t) and ' ' in e:
        rep['untranslated'].append((i, e, t))
    if len(e) > 60 and len(t) < len(e) * 0.25:
        rep['short'].append((i, e, t))
    if re.match(r'(N:|P\t|名前|説明)', t):
        rep['kindcol'].append((i, e, t))
for k, v in rep.items():
    with open(os.path.join(TR, 'report%s_%s.tsv' % (kind, k)), 'w', encoding='utf-8', newline='\n') as f:
        for i, e, t in v:
            f.write('%d\t%s\t%s\t%s\n' % (i, src.get(i, ''), e, t))
print(kind, len(ids), 'translated', len(ja), ' '.join('%s=%d' % (k, len(v)) for k, v in sorted(rep.items())))
