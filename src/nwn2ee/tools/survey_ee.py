"""dialogee.tlk の中身と dialog.tlk の同じ番号を比べる"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import tlk

G = 'L:/Games/GOG/TocaRaceDriver3/NWN2 Enhanced Edition/'
_, a = tlk.read(G + 'localization/english/dialog.tlk', 'utf-8')
_, b = tlk.read(G + 'localization/english/dialogee.tlk', 'utf-8')
n = 0
for i, e in enumerate(b):
    if e['text'].strip():
        n += 1
        if n < 25 or n % 60 == 0:
            print(i, '| EE:', e['text'][:70].replace('\n', ' '), '| D:', (a[i]['text'] if i < len(a) else '-')[:50].replace('\n', ' '))
print(n, len(a), len(b))
