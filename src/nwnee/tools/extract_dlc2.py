"""v1.6 で足したプレミアムモジュール 5 本（フリアエの暗い夢・アイスウィンド・デイルの破滅・無限のダンジョン・
ムーンシーの暴君たち・コーミアのワイバーンの王冠）の文を、前の束と別の番号で集める。
  extract_dlc2.py names   名前の束 translation/chunks/TF*.tsv
  extract_dlc2.py         埋め込みの文 F501〜（pool/emb_dlc2.tsv、番号 200001〜）、台本の文 U501〜（pool/ncs_dlc2.tsv）、
                          独自の TLK P101〜（dla.tlk）・P201〜（tyrants.tlk）
前の pool/emb.tsv・emb_dlc.tsv・ncs.tsv・ncs_dlc.tsv にある英文、dialog.tlk と同じ英文は入れない。
"""
import os, sys, re, glob, json
sys.path.insert(0, os.path.dirname(__file__))
from common import *
import keybif, tlk
import extract_dlc as X

G = keybif.GAME
X.BASEID = 200000
M = {'ddf': 'フリアエの暗い夢', 'doiwd': 'アイスウィンド・デイルの破滅', 'id': '無限のダンジョン',
     'tm': 'ムーンシーの暴君たち', 'wc': 'コーミアのワイバーンの王冠'}
FILES = [(r'data\nwm\Neverwinter Nights - Dark Dreams of Furiae.nwm', 'ddf'), (r'data\hk\ddf.hak', 'ddf'),
         (r'data\nwm\Neverwinter Nights - Doom of Icewind Dale.nwm', 'doiwd'), (r'data\hk\doiwd.hak', 'doiwd'),
         (r'data\nwm\Neverwinter Nights - Infinite Dungeons.nwm', 'id'), (r'data\hk\id_resources.hak', 'id'),
         (r'data\nwm\Neverwinter Nights - Tyrants of the Moonsea.nwm', 'tm')]
FILES += [(r'data\hk\%s.hak' % h, 'tm') for h in ('tm_hf0_lib', 'tm_race_2da', 'tm_artpack', 'tm_sound_icon', 'tm_tile_bw',
                                                  'tm_hf0_zzz')]
FILES += [(r'data\nwm\Neverwinter Nights - Wyvern Crown of Cormyr.nwm', 'wc')]
FILES += [(r'data\hk\%s.hak' % h, 'wc') for h in ('wc_top', 'wc_2da_shared', 'wc_creatures', 'wc_misc', 'wc_placeables',
                                                  'wc_sound', 'wc_tilesets')]
X.FILES = [f for f, _ in FILES]
X.SHORT = {os.path.splitext(os.path.basename(f))[0]: M[k] for f, k in FILES}
TLKS = [('dla', 'P', 101, 'コーミアのワイバーンの王冠'), ('tyrants', 'P', 201, 'ムーンシーの暴君たち')]


def write_simple(name, head, rows, ref):
    with open(os.path.join(CHUNKS, name + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(head + '\n')
        for r in rows:
            f.write('\t'.join(str(x) for x in r) + '\n')
    write_gloss(name, ' '.join(str(r[-1]) for r in rows), ref)


if __name__ == '__main__':
    emb, ncs = X.collect()
    en = load_en()
    tlk_texts = set(en.values())
    ref = load_ref_gloss()
    if len(sys.argv) > 1 and sys.argv[1] == 'names':
        rows, seen = [], set()
        for head, rs in emb:
            for kind, t in rs:
                k = tuple(kind.split(':', 1))
                if (k in X.NAMEKEYS or kind == '日誌:クエスト名') and len(t) <= 60 and '\n' not in t:
                    if t in seen or t in ref:
                        continue
                    seen.add(t)
                    rows.append((kind, t))
        N = 600
        for p in glob.glob(os.path.join(CHUNKS, 'TF*.tsv')):
            os.remove(p)
        for bi in range(0, len(rows), N):
            name = 'TF%02d' % (bi // N + 1)
            part = rows[bi:bi + N]
            write_simple(name, '# 用語・名前の束（プレミアムモジュール 5 本）。種類の欄は出どころ'
                               '（人物:人物名 は人や生き物の名、地域:名前 は場所の名、店:名前 は店の名）',
                         [(bi + i + 1, k, t) for i, (k, t) in enumerate(part)], ref)
        print('names', len(rows))
        sys.exit()

    skip = X.old_texts('emb.tsv') | X.old_texts('emb_dlc.tsv') | tlk_texts
    same = set(json.load(open(os.path.join(POOL, 'emb_tlk.json'), encoding='utf-8')))
    for head, rs in emb:
        for kind, t in rs:
            if X.esc(t) in tlk_texts:
                same.add(X.esc(t))
    seen, cb = X.number(emb, skip)
    ch = X.chunkify(cb)
    X.write_chunks('F', 501, ch, ref)
    with open(os.path.join(POOL, 'emb_dlc2.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for k, i in seen.items():
            f.write('%d\t%s\n' % (i, k))
    json.dump(sorted(same), open(os.path.join(POOL, 'emb_tlk.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('emb chunks', len(ch), 'texts', len(seen), 'words', sum(len(t.split()) for t in seen))

    skip = X.old_texts('ncs.tsv') | X.old_texts('ncs_dlc.tsv')
    X.BASEID = 250000
    seen, cb = X.number(ncs, skip)
    ch = X.chunkify(cb)
    note = ('# 台本の中の文字列。前後の文字列や数値とつなげて表示されることがある（先頭・末尾の空白や句読点は残す）。'
            '人に見せない内部の印・デバッグ用の文は英語のまま写す')
    X.write_chunks('U', 501, ch, ref, note)
    with open(os.path.join(POOL, 'ncs_dlc2.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for k, i in seen.items():
            f.write('%d\t%s\n' % (i, k))
    print('ncs chunks', len(ch), 'texts', len(seen), 'words', sum(len(t.split()) for t in seen))

    for p in glob.glob(os.path.join(CHUNKS, 'P*.tsv')):
        os.remove(p)
    for nm, pre, start, title in TLKS:
        lang, ents = tlk.read(os.path.join(G, 'data', 'tlk', nm + '.tlk'))
        rows = [(i, '%s.tlk' % nm, X.esc(e['text'])) for i, e in enumerate(ents)
                if e['text'].strip() and re.search('[A-Za-z]', e['text'])]
        # 1 束 3000 語ほどに分ける
        part, w, k = [], 0, start
        for r in rows + [None]:
            if r is None or (part and w + len(r[2].split()) > 3000):
                if part:
                    write_simple('%s%03d' % (pre, k), '# プレミアムモジュール「%s」の追加の文字列表（品物・生き物・特技の名前や説明など）' % title,
                                 part, ref)
                    k += 1
                part, w = [], 0
                if r is None:
                    break
            part.append(r)
            w += len(r[2].split())
        print('tlk', nm, len(rows), 'chunks', k - start)
