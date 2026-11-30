# PID のウインドウの、クライアント座標 (x, y) にある子ウインドウへキーを送る
#   python keyat.py PID x y VK [回数]
import sys, os, ctypes, ctypes.wintypes as W, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from winctl import find
u = ctypes.windll.user32
pid, x, y = map(int, sys.argv[1:4]); vk = int(sys.argv[4], 0); n = int(sys.argv[5]) if len(sys.argv) > 5 else 1
h = find(pid)
pt = W.POINT(x, y); u.ClientToScreen(h, ctypes.byref(pt))
c = u.WindowFromPoint(pt)
for i in range(n):
    u.PostMessageW(c, 0x100, vk, 1); u.PostMessageW(c, 0x101, vk, 0xC0000001); time.sleep(0.05)
