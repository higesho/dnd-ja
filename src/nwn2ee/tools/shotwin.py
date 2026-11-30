# PID の窓のうち、題名に指定の文字を含むものを撮る（前面ウインドウは使わない）
#   python shotwin.py PID 題名の一部 out.png
import sys, os, ctypes, ctypes.wintypes as W
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from winctl import shot
u = ctypes.windll.user32
pid, key, out = int(sys.argv[1]), sys.argv[2], sys.argv[3]
res = []
@ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)
def cb(h, l):
    p = W.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
    if p.value == pid and u.IsWindowVisible(h):
        b = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, b, 256)
        if key in b.value: res.append(h)
    return True
u.EnumWindows(cb, 0)
if not res: sys.exit('not found')
shot(res[0], out)
