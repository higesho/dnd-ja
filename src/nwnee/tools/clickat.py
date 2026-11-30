# PID のウインドウの、クライアント座標 (x, y) にある子ウインドウへ左クリックを送る（本物のマウスは動かさない）
#   python clickat.py PID x y [dbl]
import sys, os, ctypes, ctypes.wintypes as W, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from winctl import find, lp
u = ctypes.windll.user32
pid, x, y = map(int, sys.argv[1:4]); dbl = len(sys.argv) > 4
h = find(pid)
pt = W.POINT(x, y); u.ClientToScreen(h, ctypes.byref(pt))
c = u.WindowFromPoint(pt)
cp = W.POINT(pt.x, pt.y); u.ScreenToClient(c, ctypes.byref(cp))
l = lp(cp.x, cp.y)
u.PostMessageW(c, 0x200, 0, l); time.sleep(0.1)
u.PostMessageW(c, 0x201, 1, l); time.sleep(0.05); u.PostMessageW(c, 0x202, 0, l)
if dbl:
    time.sleep(0.05); u.PostMessageW(c, 0x203, 1, l); time.sleep(0.05); u.PostMessageW(c, 0x202, 0, l)
print(hex(c), cp.x, cp.y)
