"""bin/win32/nwnjp/dialog.tlk から translation/ja.tsv を書き戻す（collect.py の出力が崩れたときの復旧用）"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import tlk

ROOT = os.path.join(os.path.dirname(__file__), '..')
_, ja = tlk.read(os.path.join(ROOT, r'..\bin\win32\nwnjp\dialog.tlk'), 'utf-8')
_, en = tlk.read(os.path.join(ROOT, r'..\lang\en\data\dialog.tlk'))
n = 0
with open(os.path.join(ROOT, r'translation\ja.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for r, e in enumerate(ja):
        if r >= len(en) or not en[r]['text'] or not e['text']:
            continue
        t = e['text']
        f.write('%d\t%s\n' % (r, t.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r')))
        n += 1
print(n)
