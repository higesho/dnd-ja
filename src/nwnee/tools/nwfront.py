"""プロセス番号で NWN の窓を探して前面に出す（SDL は前面でない窓の入力を捨てるため）。
  nwfront.py <PID>
"""
import sys, ctypes, ctypes.wintypes as W
sys.path.insert(0, __import__('os').path.dirname(__file__))
import winctl

u = ctypes.windll.user32
k = ctypes.windll.kernel32
pid = int(sys.argv[1])
h = winctl.find(pid)
if isinstance(h, (list, tuple)):
    h = h[0]
fg = u.GetForegroundWindow()
t1 = u.GetWindowThreadProcessId(fg, None)
t2 = u.GetWindowThreadProcessId(h, None)
me = k.GetCurrentThreadId()
u.AttachThreadInput(me, t1, True)
u.AttachThreadInput(me, t2, True)
u.keybd_event(0x12, 0, 0, 0)          # Alt を押して離すと前面に出す許可が得られる
u.keybd_event(0x12, 0, 2, 0)
u.ShowWindow(h, 9)
u.BringWindowToTop(h)
ok = u.SetForegroundWindow(h)
u.AttachThreadInput(me, t1, False)
u.AttachThreadInput(me, t2, False)
print('front', ok, u.GetForegroundWindow() == h)
