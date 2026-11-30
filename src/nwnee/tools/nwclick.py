"""PID の窓を前面に出し、クライアント座標 (x, y) を本物のマウスでクリックする（試験用。カーソルは元の位置に戻す）。
  nwclick.py PID x y [r]
"""
import sys, os, time, ctypes, ctypes.wintypes as W
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import winctl

u = ctypes.windll.user32
pid, x, y = map(int, sys.argv[1:4])
right = len(sys.argv) > 4 and sys.argv[4] == 'r'
h = winctl.find(pid)
os.system('python "%s" %d >nul' % (os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nwfront.py'), pid))
pt = W.POINT(x, y)
u.ClientToScreen(h, ctypes.byref(pt))
old = W.POINT()
u.GetCursorPos(ctypes.byref(old))
u.SetCursorPos(pt.x, pt.y)
time.sleep(0.15)
u.SetCursorPos(pt.x + 1, pt.y)
time.sleep(0.15)
u.SetCursorPos(pt.x, pt.y)
time.sleep(0.15)
d, up = (8, 16) if right else (2, 4)
u.mouse_event(d, 0, 0, 0, 0)
time.sleep(0.08)
u.mouse_event(up, 0, 0, 0, 0)
time.sleep(0.2)
print('clicked', pt.x, pt.y)
