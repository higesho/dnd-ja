"""ツールセットのツールバーのボタンを調べる／押す（32 ビットの相手の記憶を読む）
  ts_tb.py PID CLASS x y            ボタンの一覧（番号 ID 状態 位置）
  ts_tb.py PID CLASS x y press N    N 番目のボタンを WM_COMMAND で押す"""
import sys, ctypes, ctypes.wintypes as W
sys.path.insert(0, __import__('os').path.dirname(__file__))
import tsctl
u = ctypes.windll.user32; k = ctypes.windll.kernel32
u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
u.SendMessageW.restype = ctypes.c_ssize_t
k.VirtualAllocEx.restype = ctypes.c_void_p
k.VirtualAllocEx.argtypes = [W.HANDLE, ctypes.c_void_p, ctypes.c_size_t, W.DWORD, W.DWORD]
k.ReadProcessMemory.argtypes = [W.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
k.VirtualFreeEx.argtypes = [W.HANDLE, ctypes.c_void_p, ctypes.c_size_t, W.DWORD]
pid, spec, x, y = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
h = tsctl.find(pid, spec); r = tsctl.rect(h)
tb = tsctl.deepest(h, r.left + x, r.top + y)
ph = k.OpenProcess(0x0438, False, pid)
mem = k.VirtualAllocEx(ph, None, 64, 0x3000, 4)
n = u.SendMessageW(tb, 0x418, 0, 0)  # TB_BUTTONCOUNT
btns = []
for i in range(n):
    u.SendMessageW(tb, 0x417, i, mem)  # TB_GETBUTTON (TBBUTTON 32bit = 20 bytes)
    b = (ctypes.c_ubyte * 20)()
    k.ReadProcessMemory(ph, mem, b, 20, None)
    idc = int.from_bytes(bytes(b[4:8]), 'little', signed=True); st = b[8]
    u.SendMessageW(tb, 0x41D, i, mem)  # TB_GETITEMRECT
    rc = (ctypes.c_int * 4)(); k.ReadProcessMemory(ph, mem, rc, 16, None)
    btns.append((i, idc, st, list(rc)))
k.VirtualFreeEx(ph, mem, 0, 0x8000)
if len(sys.argv) > 6 and sys.argv[5] == 'press':
    i = int(sys.argv[6]); idc = btns[i][1]
    u.SendMessageW(u.GetParent(tb), 0x111, idc & 0xFFFF, tb)
    print('pressed', btns[i])
else:
    print('toolbar', tb)
    for b in btns: print(*b)
