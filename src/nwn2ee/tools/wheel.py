# PID のウインドウの、クライアント座標 (x, y) にある子ウインドウへホイールを送る
#   python wheel.py PID x y 回数（負で下へ）
import sys, ctypes, ctypes.wintypes as W, time
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from winctl import find
u = ctypes.windll.user32
pid, x, y, n = map(int, sys.argv[1:5])
h = find(pid)
pt = W.POINT(x, y); u.ClientToScreen(h, ctypes.byref(pt))
c = u.WindowFromPoint(pt)
for i in range(abs(n)):
    d = 120 if n > 0 else -120
    u.PostMessageW(c, 0x20A, (d & 0xffff) << 16, (pt.y << 16) | (pt.x & 0xffff))
    time.sleep(0.05)
