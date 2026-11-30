"""ツールセットで最初の区域を開く  ts_openarea.py PID"""
import sys, os, time, ctypes, subprocess
sys.path.insert(0, os.path.dirname(__file__))
import tsctl
u = ctypes.windll.user32
pid = int(sys.argv[1])
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), 'ts_tvsel.py'), str(pid), 'TfrmFrame', '100', '300', 'child'])
time.sleep(1)
h = tsctl.find(pid, 'TfrmFrame'); r = tsctl.rect(h)
c = tsctl.deepest(h, r.left + 70, r.top + 108)
pt = ctypes.wintypes.POINT(r.left + 75, r.top + 108); u.ScreenToClient(c, ctypes.byref(pt)); lp = (pt.y << 16) | pt.x
for m, w in [(0x201, 1), (0x202, 0), (0x203, 1), (0x202, 0)]:
    u.PostMessageW(c, m, w, lp); time.sleep(0.05)
time.sleep(6)
