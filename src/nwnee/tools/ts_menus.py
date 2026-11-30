"""ツールセットのメニューを ID 付きで書き出す  ts_menus.py PID"""
import sys, ctypes
sys.path.insert(0, __import__('os').path.dirname(__file__))
import tsctl
u = ctypes.windll.user32
pid = int(sys.argv[1])
h = tsctl.find(pid, 'TfrmFrame')
def dump(m, d):
    for i in range(u.GetMenuItemCount(m)):
        b = ctypes.create_unicode_buffer(256)
        u.GetMenuStringW(m, i, b, 256, 0x400)
        sub = u.GetSubMenu(m, i)
        print('  ' * d + '%d %s' % (u.GetMenuItemID(m, i) if not sub else -1, b.value))
        if sub: dump(sub, d + 1)
dump(u.GetMenu(h), 0)
