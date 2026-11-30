# 設計図の分類（Classification）のうち英語で直書きされた段を、日本語の分類にそろえる表を作る
#   python make_classif.py   -> ..\..\nwn2jp\ts_classif.tsv（英語 TAB 置き換え）
#   同じ英語の分類が TLK の番号 {n} で書かれた設計図があればその番号に、なければ下の訳にする
import os, re, sys, zipfile, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import tlk, gff
GAME = os.path.abspath(os.path.join(HERE, '..', '..'))

EXTRA = {
    'Angels': '天使', 'Module': 'モジュール', 'Module B': 'モジュール B', 'Module C': 'モジュール C',
    'Module D': 'モジュール D', 'Module Z': 'モジュール Z', 'NX1 Items': 'NX1 の品物',
    'NX2 Campaign Items': 'NX2 キャンペーンの品物', 'Overland Encounters': '広域地図の遭遇',
    'Overland Terrain': '広域地図の地形', 'Plants': '植物', 'Quest Reward': 'クエストの報酬',
    'Summon Baatezu': 'バアテズの召喚', 'Summons': '召喚',
}

segs = collections.Counter()
for z in ['templates.zip', 'templates_x1.zip', 'templates_x2.zip']:
    zf = zipfile.ZipFile(os.path.join(GAME, 'data', z))
    for n in zf.namelist():
        if n[-4:-3] != '.' or not n[-3:].lower().startswith(('ut', 'up', 'ul')): continue
        try:
            _, r = gff.load(zf.read(n))
        except Exception:
            continue
        v = r.get('Classification')
        if v:
            for s in v.split('|'): segs[s] += 1
_, en = tlk.read(os.path.join(GAME, 'dialog.tlk'))
byen = {}
for s in sorted(segs):
    m = re.fullmatch(r'\{(\d+)\}', s)
    if m: byen.setdefault(en[int(m.group(1))]['text'], s)
out = []
for s in sorted(segs):
    if s.startswith('{'): continue
    rep = byen.get(s) or EXTRA.get(s)
    if rep: out.append((s, rep))
    else: print('no mapping:', s)
p = os.path.join(GAME, 'nwn2jp', 'ts_classif.tsv')
with open(p, 'w', encoding='utf-8', newline='\n') as f:
    f.write('# 設計図の分類の英語の段の置き換え（英語<TAB>{TLK 番号} または日本語）\n')
    for a, b in out: f.write(a + '\t' + b + '\n')
print(p, len(out))
