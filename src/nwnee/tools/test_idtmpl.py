"""idtmpl.tsv の型を、DLL と同じ手順で試す。無限のダンジョンの台本と同じ組み立てで英文を作り、型に当てて日本語を出す。
  test_idtmpl.py [件数]   乱数で文を作って当て、当たらなかった文・英字が残った訳を出す
"""
import os, sys, re, random
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import keybif
import extract_var_id as E

G = keybif.GAME
NWNJP = os.path.join(G, r'bin\win32\nwnjp')


def load():
    W, ty, T, N, GW = {}, {}, [], [], {}
    for ln in open(os.path.join(os.path.dirname(__file__), '..', 'translation', 'idtmpl.tsv'), encoding='utf-8'):
        a = ln.rstrip('\n').split('\t')
        if not a[0] or a[0].startswith('#'):
            continue
        if a[0] == 'W':
            a = [x if x != '_' else '' for x in a]
            W[(a[1], a[2])] = a[3]
            if '@' not in a[1]:
                ty.setdefault(a[1], []).append(a[2])
        elif a[0] == 'G':
            GW[a[1]] = a[2]
        elif a[0] in 'TN':
            (T if a[0] == 'T' else N).append((a[1], a[2]))
    ncs = {}
    for ln in open(os.path.join(NWNJP, 'ncs.tsv'), encoding='utf-8'):
        k, _, v = ln.rstrip('\n').partition('\t')
        ncs[k.replace('\\n', '\n')] = v.replace('\\n', '\n')
    for k in ty:
        ty[k].sort(key=len, reverse=True)
    return W, ty, T, N, GW, ncs


W, TY, T, N, GW, NCS = load()


def parse(en):
    toks = []
    for m in re.finditer(r'\{([^}]*)\}|[^{]+', en):
        if m.group(1) is not None:
            nm = m.group(1)
            toks.append(('S', nm, re.sub(r'(?<=.)\d+$', '', nm)))
        else:
            toks.append(('L', m.group(0)))
    return toks


def known(v):
    return not re.search('[A-Za-z]', v) or v in GW or v in NCS


def match(toks, i, s, pos, cap):
    if i == len(toks):
        return pos == len(s)
    t = toks[i]
    if t[0] == 'L':
        return s.startswith(t[1], pos) and match(toks, i + 1, s, pos + len(t[1]), cap)
    if t[2] in TY:
        for c in TY[t[2]]:
            if s.startswith(c, pos):
                cap[i] = (pos, len(c), c)
                if match(toks, i + 1, s, pos + len(c), cap):
                    return True
        return False
    if i + 1 == len(toks):
        cap[i] = (pos, len(s) - pos, None)
        return True
    if toks[i + 1][0] == 'L':
        for ps in (0, 1):
            q = s.find(toks[i + 1][1], pos)
            while q >= 0:
                if known(s[pos:q]) == (ps == 0):
                    cap[i] = (pos, q - pos, None)
                    if match(toks, i + 1, s, q, cap):
                        return True
                q = s.find(toks[i + 1][1], q + 1)
        return False
    for e in range(pos, len(s) + 1):
        cap[i] = (pos, e - pos, None)
        if match(toks, i + 1, s, e, cap):
            return True
    return False


def free(v, typ, depth):
    if not v:
        return ''
    m = re.fullmatch(r'(<c[^>]*>)(.*)(</c>)', v, re.S)
    if m:
        return m.group(1) + free(m.group(2), typ, depth) + m.group(3)
    if typ in ('lv', 'lvs'):
        o = re.sub(r'Level (\d+)', r'\1階' if typ == 'lv' else r'\1', v)
        return o.replace(', ', '・').replace(' and ', '・')
    if v in GW:
        return GW[v]
    if v in NCS:
        return NCS[v]
    r = tryt(N, v, depth)
    return r if r is not None else v


def render(toks, s, cap, ja, depth):
    out, i = [], 0
    while i < len(ja):
        if ja[i] != '{':
            j = ja.find('{', i)
            j = len(ja) if j < 0 else j
            out.append(ja[i:j])
            i = j
            continue
        lvl, e, bar, at = 0, i, None, None
        while e < len(ja):
            c = ja[e]
            if c == '{':
                lvl += 1
            elif c == '}':
                lvl -= 1
                if lvl == 0:
                    break
            elif lvl == 1 and c == '|' and bar is None:
                bar = e
            elif lvl == 1 and c == '@' and bar is None and at is None:
                at = e
            e += 1
        ne = at if at is not None else bar if bar is not None else e
        nm = ja[i + 1:ne]
        ti = [k for k, t in enumerate(toks) if t[0] == 'S' and t[1] == nm]
        v = ''
        if ti:
            k = ti[0]
            t = toks[k]
            p, L, eng = cap[k]
            if t[2] in TY:
                form = ja[at:(bar if bar is not None else e)] if at is not None else ''
                v = W.get((t[2] + form, eng))
                if v is None:
                    v = s[p:p + L]
                    print('  !! 語の訳なし', t[2] + form, repr(eng))
            else:
                v = free(s[p:p + L], t[2], depth)
        if bar is not None:
            inner = render(toks, s, cap, ja[bar + 1:e], depth)
            v = v.replace('*', inner, 1) if '*' in v else inner + v
        out.append(v)
        i = e + 1
    return ''.join(out)


def tryt(arr, s, depth=0):
    if depth > 3:
        return None
    for en, ja in arr:
        toks = parse(en)
        cap = {}
        if match(toks, 0, s, 0, cap):
            return render(toks, s, cap, ja, depth + 1)
    return None


def token(s):
    out = []
    for line in s.split('\n'):
        r = tryt(T, line) if line else ''
        if r is None:
            r = NCS.get(line)
        out.append(r if r is not None else '??' + line)
    return '\n'.join(out)


# ---- 台本と同じ組み立てで英文を作る
def cols():
    e = keybif.Erf(os.path.join(G, r'data\hk\id_resources.hak'))
    das = {rr.lower(): d for rr, t, d in e.items() if keybif.ext(t) == '2da'}
    c = {}
    for f in das:
        rows = E.read2da(das[f])
        for h in (rows[0].keys() if rows else []):
            c[(f, h)] = [r.get(h, '') for r in rows if r.get(h, '')]
    return c


C = cols()
R = random.Random(1)


def w(f, h):
    return R.choice(C[(f, h)])


def L(c):
    return w('random_lines', c)


def att(col):
    return w(R.choice(['random_pleasant', 'random_neutral', 'random_fearful', 'random_hostile']), col)


def lv():
    n = R.randint(1, 3)
    return ', '.join('Level %d' % R.randint(1, 9) for _ in range(n))


def cre(pl=True):
    return w('creatures', 'Name_Plural' if pl else 'Name_Singular')


def item():
    return w('plotitems', 'ITEM_NAME')


def sentences():
    out = []
    for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 40):
        pl = R.random() < .5
        ref = L('PERSONAL_REFERENCE_B' if pl else 'PERSONAL_REFERENCE_A')
        want = L('VERB_WANT_PLURAL' if pl else 'VERB_WANT_SINGULAR')
        name = R.choice(['Darick', 'Mirela', 'Old Tom'])
        n, k = str(R.randint(10, 500)), str(R.randint(1, 5))
        it, cr = item(), cre()
        out += [
            '%s %s %s on %s. %s %s for you to %s them and I will %s you for each one.' % (L('PREP_PHRASE'), cr, L('VERB_LIVING'), lv(), ref, want, L('VERB_KILL'), L('VERB_REWARD')),
            "%s %s for you to %s all enemies in certain areas on %s. When you reach a level, I'll update the areas you'll need in your dungeon journal." % (ref, want, L('VERB_KILL'), lv()),
            '%s %s for you to %s %s. Some are found %s on %s and I will %s you for each one you %s.' % (ref, want, L('VERB_FETCH'), it, R.choice(['on creatures', 'in containers']), lv(), L('VERB_REWARD'), L('VERB_FETCH')),
            "%s %s for you to %s certain areas on %s and %s %s When you reach a level, I'll update the areas you'll need in your dungeon journal." % (ref, want, L('VERB_EXPLORE'), lv(), L('VERB_SEE'), L('NOUN_THERE')),
            '%s %s %s for you to %s %s %s named %s. %s can be found on %s.' % (ref, L('ADVERB'), want, L('VERB_SPEAK_TO'), R.choice(['a', 'an']), cre(False), name, name, lv()),
            '%s %s %s for you to %s a %s on %s. It is a very specific %s.' % (ref, L('ADVERB'), want, L('VERB_USE'), it, lv(), it),
            "%s You haven't managed to %s any %s since we last spoke. %s %s gold and experience for each one you %s. Some are %s on %s. " % (att('RETURN'), L('VERB_KILL'), cr, att('PAYMENT'), n, L('VERB_KILL'), L('VERB_LIVING'), lv()),
            '%s You have managed to %s %s %s since we last spoke. I will %s you with %s gold and experience for each one. More are %s on %s. ' % (att('RETURN'), L('VERB_KILL'), k, cr, L('VERB_REWARD'), n, L('VERB_LIVING'), lv()),
            "%s You haven't had time to %s all the areas I need on %s. When you reach those levels, your dungeon journal will list the areas I specify. I will %s you with %s gold and experience when you do. %s" % ('', L('VERB_EXPLORE'), lv(), L('VERB_REWARD'), n, att('INCOMPLETE')),
            "%s You haven't managed to %s any %s since we last spoke. %s %s gold and experience for each one you %s Some are on creatures %s on %s." % (att('RETURN'), L('VERB_FETCH'), it, att('PAYMENT'), n, L('VERB_FETCH'), L('VERB_LIVING'), lv()),
            "%s You haven't had time to %s %s yet, I see. I will %s you with %s gold and experience when you do. %s" % (att('RETURN'), L('VERB_SPEAK_TO'), name, L('VERB_REWARD'), n, att('INCOMPLETE')),
            '%s %s gold and experience for each %s you %s. %s' % (att('PAYMENT'), n, cre(False), L('VERB_KILL'), att('CONFIRMATION')),
            'Once you have spoken to %s, the %s will %s you with %s gold and experience. %s' % (name, cre(False), L('VERB_REWARD'), n, att('CONFIRMATION')),
            '%s %s %s %s.' % (att('GREETING'), att('INTRODUCTION'), att('NAME'), name),
            '%s As I said, here is %s gold and experience. I must leave now.' % (att('COMPLETE'), n),
            '%s My name is %s. I\'m %s and I have %s here for %s.' % (w('hireling', 'GREETING'), name, w('hireling', 'ADVENTURER'), w('hireling', 'BEEN_LIVED'), w('hireling', 'TIME')),
            'As %s, I could be very %s you. So are you %s? All I %s is %s percent of all %s.' % (w('hireling', 'ADVENTURER'), w('hireling', 'USEFUL'), w('hireling', 'HIRING'), w('hireling', 'ASK'), k, w('hireling', 'TREASURE')),
            '%s Each spell costs me time and energy, so you must compensate me with %s gold for each one. The spells will only last a limited duration. Which would you like me to cast?' % (w('random_caster', 'SPELLS'), n),
            '%s I sell %s for %s gold each. %s' % (w('random_seller', 'GREETING'), cr, n, w('random_seller', 'ASKING')),
            ' I have %s %s available for %s gold each. You can afford %s. %s' % (k, cr, n, k, w('random_seller', 'PURCHASE')),
            'This quest was given by the %s named %s on level %s who is accompanying your group.' % (cre(False), name, k),
            'Kill %s.<c\xfe  > [Active]</c>' % cr,
            'Clear areas on levels 2, 3 and 4.',
            'Find %s in containers.' % it,
            'Find the %s named %s on level %s.' % (cre(False), name, k),
            'Level 3 - (2,4) (5,1)',
        ]
    return out


if __name__ == '__main__' and len(sys.argv) > 2 and sys.argv[2] == 'emit':
    # DLL の自己試験用（nwnjp\idtest.txt）と、同じ文の Python での結果
    ss = sentences()
    NL = chr(10)
    with open(os.path.join(NWNJP, 'idtest.txt'), 'w', encoding='cp1252', errors='replace', newline=NL) as f:
        for s in ss:
            f.write(s.replace(NL, chr(92) + 'n') + NL)
    with open(os.path.join(NWNJP, 'idtest_py.txt'), 'w', encoding='utf-8', newline=NL) as f:
        for s in ss:
            f.write(token(s).replace(NL, chr(92) + 'n') + NL)
    sys.exit()

if __name__ == '__main__':
    bad = 0
    seen = set()
    for s in sentences():
        # 台本では 2da の文・名前は覚える時に訳されている
        r = token(s)
        if r.startswith('??') or re.search(r'[A-Za-z]{3,}', re.sub(r'<c[^>]*>|</c>|Darick|Mirela|Old Tom', '', r)):
            bad += 1
            if s[:30] not in seen:
                seen.add(s[:30])
                print('EN:', s)
                print('JA:', r)
    print('bad', bad)
    R.seed(7)
    for s in sentences()[:26]:
        print(token(s))
