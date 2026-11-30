"""ツールセットの入力欄に文字を打ち込む（全部選んでから WM_CHAR）
  ts_typein.py PID クラス名 欄の左上x 欄の左上y 文字列
座標はトップのウインドウの左上から。その位置の子ウインドウ（入力欄）に送る
"""
import sys, time, ctypes, ctypes.wintypes as W
sys.path.insert(0, __import__('os').path.dirname(__file__))
import tsctl

u = ctypes.windll.user32
pid, spec, x, y, s = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
h = tsctl.find(pid, spec)
r = tsctl.rect(h)
c = tsctl.deepest(h, r.left + x, r.top + y)
u.SendMessageW(c, 0xB1, 0, -1)
time.sleep(0.1)
for ch in s:
    u.PostMessageW(c, 0x102, ord(ch), 1)
    time.sleep(0.02)
time.sleep(0.3)
b = ctypes.create_unicode_buffer(1024)
u.SendMessageW(c, 0x0D, 1024, b)
print('edit', c, tsctl.cls(c), b.value.encode('unicode_escape').decode())
