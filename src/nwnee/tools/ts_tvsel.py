"""ツールセットの木（TTreeView）の項目を選ぶ  ts_tvsel.py PID CLASS x y [root|last|next]
x y は木の中の一点（トップの左上から）。選んだ項目の文字を表示"""
import sys, ctypes, time
sys.path.insert(0, __import__('os').path.dirname(__file__))
import tsctl
u = ctypes.windll.user32
u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
u.SendMessageW.restype = ctypes.c_ssize_t
pid, spec, x, y = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
how = sys.argv[5] if len(sys.argv) > 5 else 'root'
h = tsctl.find(pid, spec); r = tsctl.rect(h)
tv = tsctl.deepest(h, r.left + x, r.top + y)
TVM_GETNEXTITEM, TVM_SELECTITEM, TVM_EXPAND = 0x110A, 0x110B, 0x1102
it = u.SendMessageW(tv, TVM_GETNEXTITEM, 0, 0)
if how in ('last', 'child'):
    while True:
        u.SendMessageW(tv, TVM_EXPAND, 2, it)
        c = u.SendMessageW(tv, TVM_GETNEXTITEM, 4, it)
        if not c: break
        it = c
        if how == 'child': break
u.SendMessageW(tv, TVM_SELECTITEM, 9, it)
print('tv', tv, 'item', hex(it))
