"""v1.7 で足す台本の文（どちらも台本の文字列として ncs.tsv で丸ごと置き換える）。
  ・置物・人物などの変数（VarTable の文字列）に入った英文 → 束 V001〜（pool/ncs_var.tsv、番号 260001〜）
  ・無限のダンジョンの 2da の台詞・名前（台本が SetLocalString で覚えて使う）→ 束 Y001〜（pool/ncs_id2da.tsv、番号 270001〜）
文の一部だけの語（random_lines.2da、NAME・PAYMENT など）は ID の型（translation/idtmpl_src.tsv）で訳すのでここには入れない。
"""
import os, sys, re, glob, json
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import keybif
import extract_dlc as X
import scan_vartable as SV

G = keybif.GAME
X.TARGET = 2500
X.MAXLINES = 300
SHORT = {'Neverwinter Nights - Dark Dreams of Furiae.nwm': 'フリアエの暗い夢',
         'Neverwinter Nights - Darkness over Daggerford.nwm': 'ダガーフォードの闇',
         'Neverwinter Nights - Doom of Icewind Dale.nwm': 'アイスウィンド・デイルの破滅',
         'Neverwinter Nights - Tyrants of the Moonsea.nwm': 'ムーンシーの暴君たち',
         'Neverwinter Nights - Wyvern Crown of Cormyr.nwm': 'コーミアのワイバーンの王冠', 'wc_top.hak': 'コーミアのワイバーンの王冠'}
SKIPVAR = {'HF_SP_CREATURES_LIST'}
NOTE_V = ('# 置物や人物に覚えさせてある文。台本が読み出して、頭の上の台詞・調べたときの説明・扉の文などに出す。'
          'ひとつずつ独立した文として訳す（前後の行とはつながらない）')

# 2da の列: (ファイル, 列, 種類の説明)
ID2DA = []
for att, jn in (('pleasant', '友好的'), ('neutral', 'ふつう'), ('fearful', '怯えた'), ('hostile', '敵意のある')):
    for col, d in (('GREETING', 'あいさつ'), ('INTRODUCTION', '話の切り出し'), ('CONFIRMATION', '引き受けるかの確認'),
                   ('GOOD_RESPONSE', '引き受けたときの返事'), ('FAREWELL', '別れのことば'), ('BAD_RESPONSE', '断られたときの返事'),
                   ('RETURN', '再会のことば'), ('COMPLETE', '依頼を果たしたときのことば'), ('INCOMPLETE', 'まだ果たしていないときのことば')):
        ID2DA.append(('random_' + att, col, '依頼人（%s）:%s' % (jn, d)))
for att, jn in (('friendly', '愛想のよい'), ('hostile', '無愛想な')):
    for col, d in (('GREETING', 'あいさつ'), ('OFFER', '品物の勧め'), ('GOOD', '承諾への返事'), ('SHOW', '品物を見せる'),
                   ('FAREWELL', '別れのことば')):
        ID2DA.append(('merch_' + att, col, '商人（%s）:%s' % (jn, d)))
for col, d in (('GREETING', 'あいさつ'), ('REFUSED', '断られたとき'), ('ACCEPTED', '雇われたとき')):
    ID2DA.append(('hireling', col, '雇われ冒険者:' + d))
for col, d in (('GREETING', 'あいさつ'), ('DESCRIPTION', '商売の説明'), ('QUESTION', '注文を聞く'), ('HEALING', '癒やし'),
               ('REMAINDER', 'ほかの注文を聞く'), ('SPELLS', '呪文の案内'), ('CAST', '呪文をかけるとき'), ('FAREWELL', '別れ')):
    ID2DA.append(('random_caster', col, '呪文売り:' + d))
for col, d in (('GREETING', 'あいさつ'), ('ASKING', '売り込み'), ('PURCHASE', '数を聞く'), ('POOR', '金が足りないとき'),
               ('BOUGHT', '買ったあと'), ('GOODBYE', '別れ')):
    ID2DA.append(('random_seller', col, '怪物売り（味方にする生き物を売る）:' + d))
ID2DA += [('random_combat', 'Hostile', '戦闘中の叫び（敵）'), ('random_combat', 'Allies', '戦闘中の叫び（味方）'),
          ('creatures', 'Name_Singular', '怪物の名前（単数）'), ('creatures', 'Name_Plural', '怪物の名前（複数。日本語は単数と同じでよい）'),
          ('plotitems', 'ITEM_NAME', '依頼で集める品物の名前'), ('plotplaceable', 'PLACEABLE_NAME', '依頼で探す置物の名前')]
SUBTYPE = '怪物の種類の名前（単数）'


def read2da(data):
    lines = data.decode('cp1252').splitlines()
    head = None
    rows = []
    for ln in lines[1:]:
        if not ln.strip():
            continue
        toks = re.findall(r'"[^"]*"|\S+', ln)
        if head is None:
            head = toks
            continue
        rows.append({h: (t[1:-1] if t.startswith('"') else ('' if t == '****' else t)) for h, t in zip(head, toks[1:])})
    return rows


def id2da():
    e = keybif.Erf(os.path.join(G, r'data\hk\id_resources.hak'))
    das = {}
    for rr, t, d in e.items():
        if keybif.ext(t) == '2da':
            das[rr.lower()] = d
    m = keybif.Erf(os.path.join(G, r'data\nwm\Neverwinter Nights - Infinite Dungeons.nwm'))
    for rr, t, d in m.items():
        if keybif.ext(t) == '2da':
            das[rr.lower()] = d
    blocks = []
    for f, col, kind in ID2DA:
        rows = [r.get(col, '') for r in read2da(das[f])]
        rows = [s for s in rows if s and re.search('[A-Za-z]', s)]
        blocks.append(('# 無限のダンジョン %s.2da の %s' % (f, col), [(kind, s) for s in rows]))
    subs = []
    for f in sorted(das):
        if f.startswith('subtype'):
            subs += [r.get('Name_Singular', '') for r in read2da(das[f])]
    blocks.append(('# 無限のダンジョン subtype*.2da の Name_Singular', [(SUBTYPE, s) for s in subs if s]))
    return blocks


if __name__ == '__main__':
    ref = load_ref_gloss()
    skip = set()
    for pf in ('ncs.tsv', 'ncs_dlc.tsv', 'ncs_base.tsv', 'ncs_dlc2.tsv'):
        skip |= X.old_texts(pf)
    # 変数の文
    d = json.load(open(os.path.join(POOL, 'vartable_scan.json'), encoding='utf-8'))
    blocks = []
    for m, rs in d.items():
        rows = [('変数:' + n, v) for f, n, v in rs if n not in SKIPVAR]
        if rows:
            blocks.append(('# %s の変数の文' % SHORT.get(m, m), rows))
    X.BASEID = 260000
    seen, cb = X.number(blocks, skip)
    X.write_chunks('V', 1, X.chunkify(cb), ref, NOTE_V)
    with open(os.path.join(POOL, 'ncs_var.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for k, i in seen.items():
            f.write('%d\t%s\n' % (i, k))
    print('var', len(seen))
    skip |= set(seen)
    # 無限のダンジョンの 2da
    X.BASEID = 270000
    seen, cb = X.number(id2da(), skip)
    X.write_chunks('Y', 1, X.chunkify(cb), ref, '# プレミアムモジュール「無限のダンジョン」で、台本が 2da から読んで出す台詞・名前。'
                   'ひとつずつ独立した文・名前として訳す（前後の行とはつながらない）')
    with open(os.path.join(POOL, 'ncs_id2da.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for k, i in seen.items():
            f.write('%d\t%s\n' % (i, k))
    print('id2da', len(seen))
