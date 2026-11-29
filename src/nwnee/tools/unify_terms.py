"""第1段（T 束）の訳の揺れをそろえる（out/T*.tsv を書き換え、元は out_bak/ に残す）
- 英文が特定の語を含む行だけ、訳の中の言い方を置き換える
- 「呪文名 (N)」は呪文名だけの行の訳にそろえる
"""
import os, sys, re, glob, shutil
sys.path.insert(0, os.path.dirname(__file__))
from common import *

# (英文に含まれる語, 訳の古い言い方（正規表現）, 新しい言い方)
RULES = [
    (r'Blacklake', r'黒湖', 'ブラックレイク'),
    (r'Lizard ?folk', r'トカゲ人間', 'リザードフォーク'),
    (r'Mumm', r'ミイラ', 'マミー'),
    (r'Quasit', r'ク[アワ]シット', 'クァシット'),
    (r'Moonstone', r'ムーンストーンの仮面', 'ムーンストーン・マスク'),
    (r'Docks', r'埠頭', '波止場'),
    (r'Greater Shadow Conjuration', r'大影の召喚', 'グレーター・シャドウ・コンジュレーション'),
    (r'Shadow Conjuration', r'影の召喚', 'シャドウ・コンジュレーション'),
    (r"Greater Cat's Grace", r'上級猫の優雅さ', 'グレーター・キャッツ・グレース'),
    (r"Cat's Grace", r'猫の優雅さ', 'キャッツ・グレース'),
    (r'Endurance', r'エンデュアランス', 'エンデュランス'),
    (r'Deafness', r'失聴', 'デフネス'),
    (r'Deafness', r'ブラインドネス／', 'ブラインドネス/'),
    (r'^Restoration', r'^回復', 'リストレーション'),
    (r'^Lesser Restoration', r'^.*?(?=\(|（|$)', 'レッサー・リストレーション'),
    (r'^Shapechange', r'^変身', 'シェイプチェンジ'),
    (r'^Polymorph Self', r'^自己変身', 'ポリモーフ・セルフ'),
    (r'^Polymorph,', r'^変身', 'ポリモーフ'),
    (r"Tenser's Transformation", r'テンサーの変身', 'テンサーズ・トランスフォーメーション'),
    (r"Mordenkainen's Sword", r'モルデンカイネンの剣', 'モルデンカイネンズ・ソード'),
    (r"Bigby's Clenched Fist", r'ビグビーの握りしめた拳', 'ビグビーズ・クレンチト・フィスト'),
    (r"Bigby's Crushing Hand", r'ビグビーの押しつぶす手', 'ビグビーズ・クラッシング・ハンド'),
    (r"Bigby's Forceful Hand", r'ビグビーの強力な手', 'ビグビーズ・フォースフル・ハンド'),
    (r"Bigby's Grasping Hand", r'ビグビーの掴む手', 'ビグビーズ・グラスピング・ハンド'),
    (r"Bigby's Interposing Hand", r'ビグビーの割り込みの手', 'ビグビーズ・インターポージング・ハンド'),
    (r"Evard's Black Tentacles", r'エヴァードの黒い触手', 'エヴァーズ・ブラック・テンタクルズ'),
    (r"Melf's Acid Arrow", r'メルフの酸の矢', 'メルフズ・アシッド・アロー'),
    (r"Isaac's Lesser Missile Storm", r'アイザックの下級ミサイル・ストーム', 'アイザックス・レッサー・ミサイル・ストーム'),
    (r"Isaac's Greater Missile Storm", r'アイザックの上級ミサイル・ストーム', 'アイザックス・グレーター・ミサイル・ストーム'),
    (r"Tasha's Hideous Laughter", r'タシャのおぞましい笑い', 'タシャズ・ヒディアス・ラフター'),
    (r'Minor Globe of Invulnerability', r'下級グローブ', 'マイナー・グローブ'),
    (r'Hammer of the Gods', r'神々の(鉄槌|ハンマー)', 'ハンマー・オブ・ザ・ゴッズ'),
]

OUTB = os.path.join(TR, 'out_bak')
os.makedirs(OUTB, exist_ok=True)

# T 束の英文
T = {}   # (束, 番号) → 英文
for p in sorted(glob.glob(os.path.join(CHUNKS, 'T*.tsv'))):
    if p.endswith('.gloss.tsv'):
        continue
    nm = os.path.basename(p)[:-4]
    for ln in open(p, encoding='utf-8'):
        if ln.startswith('#'):
            continue
        a = ln.rstrip('\n').split('\t', 2)
        if len(a) == 3:
            T[(nm, a[0])] = a[2]

files = {}
for p in sorted(glob.glob(os.path.join(OUTD, 'T*.tsv'))):
    nm = os.path.basename(p)[:-4]
    if not os.path.exists(os.path.join(OUTB, nm + '.tsv')):
        shutil.copy(p, os.path.join(OUTB, nm + '.tsv'))
    rows = []
    for ln in open(os.path.join(OUTB, nm + '.tsv'), encoding='utf-8'):
        a = ln.rstrip('\n').split('\t', 1)
        rows.append(a)
    files[nm] = rows

n = 0
for nm, rows in files.items():
    for a in rows:
        if len(a) != 2:
            continue
        e = T.get((nm, a[0]), '')
        for er, old, new in RULES:
            if re.search(er, e):
                b = re.sub(old, new, a[1])
                if b != a[1]:
                    a[1] = b
                    n += 1

# 「名前 (N)」→ 名前だけの訳 + (N)
base = {}
for nm, rows in files.items():
    for a in rows:
        if len(a) == 2:
            e = T.get((nm, a[0]), '').strip()
            if e and not re.search(r'\(\d+\)$', e):
                base.setdefault(e, a[1])
m = 0
for nm, rows in files.items():
    for a in rows:
        if len(a) != 2:
            continue
        e = T.get((nm, a[0]), '').strip()
        mm = re.match(r'^(.+?) ?\((\d+)\)$', e)
        if mm and mm.group(1) in base:
            b = '%s(%s)' % (base[mm.group(1)], mm.group(2))
            if b != a[1]:
                a[1] = b
                m += 1

for nm, rows in files.items():
    with open(os.path.join(OUTD, nm + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for a in rows:
            f.write('\t'.join(a) + '\n')
print('rules', n, 'level-forms', m)
