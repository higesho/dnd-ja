"""ツールセット用の TLK（nwnjp/dialog_ts.tlk）を作る。
ゲーム用の dialog.tlk をもとに、ツールセットの画面に合わせた直しを当てる。
  1. translation/toolset/ts_fix.tsv（strref <TAB> 訳。\\n などは逃がし文字）の訳で置き換える
  2. 英文が "..." で終わるものは、訳の末尾の「……」を "..." にする（細いボタンに収まるように）
  3. メニューの見出しに (&X) を付ける
使い方: make_ts_tlk.py [出力先]
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import tlk

ROOT = os.path.join(os.path.dirname(__file__), '..')
GAME = os.path.join(ROOT, '..')
SRC = os.path.join(GAME, r'bin\win32\nwnjp\dialog.tlk')
EN = os.path.join(GAME, r'lang\en\data\dialog.tlk')
FIX = os.path.join(ROOT, r'translation\toolset\ts_fix.tsv')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(GAME, r'bin\win32\nwnjp\dialog_ts.tlk')

MENU = {67294: 'ファイル(&F)', 67336: '表示(&V)', 67332: 'ビルド(&B)', 67333: 'ツール(&T)',
        67309: 'ウィザード(&Z)', 67346: 'ヘルプ(&H)'}


def unesc(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == '\\' and i + 1 < len(s):
            n = s[i + 1]
            out.append({'n': '\n', 'r': '\r', 't': '\t', '\\': '\\'}.get(n, '\\' + n))
            i += 2
            continue
        out.append(c)
        i += 1
    return ''.join(out)


lang, ja = tlk.read(SRC, 'utf-8')
_, en = tlk.read(EN)
n_fix = n_dot = 0
if os.path.exists(FIX):
    for line in open(FIX, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 2 or not p[0].isdigit():
            continue
        r = int(p[0])
        ja[r]['text'] = unesc(p[1])
        n_fix += 1
for r, e in enumerate(en):
    if r >= len(ja):
        break
    t = ja[r]['text']
    if e['text'].endswith('...') and t.endswith('……'):
        ja[r]['text'] = t[:-2] + '...'
        n_dot += 1
    elif e['text'].endswith('...') and t.endswith('…'):
        ja[r]['text'] = t[:-1] + '...'
        n_dot += 1
for r, t in MENU.items():
    ja[r]['text'] = t
tlk.write(OUT, lang, ja)
print('fix %d, dots %d -> %s' % (n_fix, n_dot, OUT))
