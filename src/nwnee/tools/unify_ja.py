"""訳の言い方の揺れをそろえる（dialog.tlk・冒険の文・台本の文の書き出しの前に通す）"""
import re

# どの文でも置き換えてよい言い方（訳の古い言い方（正規表現）, 新しい言い方）
PLAIN = [
    (r'ボード・レイド・ベア', 'むき出しの板'),
    (r'二十の矢筒', '矢筒の二十本'),
    (r'シーディー・タヴァーン', 'シーディ亭'),
    (r'シーディーの店', 'シーディ亭'),
    (r'シーディー(?![・ァ-ヶー亭])', 'シーディ亭'),
    (r'シーディー亭', 'シーディ亭'),
    (r'波止場：いかがわしい酒場', '波止場：シーディ亭'),
    (r'ウェイリング・デス', '嘆きの死'),
    (r'ウェイリングで死', '嘆きの死で死'),
    (r'ウェイリングの治療', '嘆きの死の治療'),
    (r'赤の魔術師', '赤のウィザード'),
    (r'レッド・ウィザード', '赤のウィザード'),
    (r'デヴァウアラー', 'デヴァラー'),
    (r'ユアン・ティ', 'ユアンティ'),
    (r'蛇人', 'ユアンティ'),
    (r'転送門', '転移門'),
    (r'移動の門', '転移門'),
    (r'ワーウルフ', '人狼'),
    (r'(?<![ァ-ヶー])トロル(?!ー)', 'トロール'),
    (r'ミスラル', 'ミスリル'),
    (r'緑のグリフォン亭', 'グリーン・グリフォン亭'),
    (r'黒湖', 'ブラックレイク'),
    (r'トカゲ人間', 'リザードフォーク'),
    (r'ク[アワ]シット', 'クァシット'),
    (r'ムーンストーンの仮面', 'ムーンストーン・マスク'),
    (r'エンデュアランス', 'エンデュランス'),
    (r'\[看破\]', '[洞察]'),
    (r'デュエルガー|デュエルガル', 'ドゥエルガル'),
    (r'イルファーン', 'イレファーン'),
    (r'デルヴァル', 'ダーヴァル'),
    (r'カットラス', 'カトラス'),
    (r'サフアギン', 'サハギン'),
]

# 英文にその語があるときだけ置き換える（英文の語, 訳の古い言い方, 新しい言い方）
BYEN = [
    (r'Skull and Bones', r'(頭蓋骨と骨|スカル・アンド・ボーンズ)号?', 'スカル・アンド・ボーンズ号'),
    (r'\[Influence\]', r'\[(心を動かされる|説得)\]', '[影響]'),
    (r'Mumm', r'ミイラ', 'マミー'),
    (r'Docks', r'埠頭', '波止場'),
    (r'Insight', r'看破', '洞察'),
    (r'Markius', r'マルキウス|マーカス', 'マーキウス'),
    (r'Lyen', r'(?<![ァ-ヶー])リエン', 'ライエン'),
    (r'Tarin', r'ターリン', 'タリン'),
    (r'Vhorkas', r'ヴォーカス', 'ヴォルカス'),
    (r'Rakha|Rahka', r'ラーカ(?!ル)', 'ラカ'),
    (r'Sharakhan', r'シャラカーン', 'シャラカン'),
]

_plain = [(re.compile(a), b) for a, b in PLAIN]
_byen = [(re.compile(a), re.compile(b), c) for a, b, c in BYEN]


def unify(t, e=''):
    for rx, new in _plain:
        t = rx.sub(new, t)
    for er, rx, new in _byen:
        if er.search(e):
            t = rx.sub(new, t)
    return t


JCH = r'[\u3000-\u30ff\u4e00-\u9fff\uff00-\uffef]'


def normalize(t):
    t = t.replace('...', '……').replace('…...', '……')
    t = re.sub(r'(?<=%s)!' % JCH, '！', t)
    t = re.sub(r'(?<=%s)\?' % JCH, '？', t)
    t = re.sub(r'(?<=%s) +(?=%s)' % (JCH, JCH), '', t)
    # 全角英数は半角に
    t = re.sub(r'[\uff10-\uff19\uff21-\uff3a\uff41-\uff5a]', lambda m: chr(ord(m.group()) - 0xfee0), t)
    return t


def finish(e, t):
    """英文 e と訳 t（どちらも \n などは書いたままの形）から、書き出す訳を作る"""
    from fixstart import fix_all
    return quote(e, unify(fix_all(e, normalize(t)), e))


def quote(e, t):
    """英文が丸ごと "…" の台詞なら、訳も「…」で囲む（中に鉤括弧が無いときだけ）"""
    s = e.strip()
    if len(s) > 2 and s[0] == '"' and s[-1] == '"' and '"' not in s[1:-1]:
        u = t.strip()
        if u and not re.search(r'[「」『』]', u) and not re.search('[A-Za-z]{4,}', re.sub(r'<[^<>]*>', '', u)) \
                and u[0] not in '（(*' and not u.startswith('<Start'):
            return '「' + u + '」'
    return t
