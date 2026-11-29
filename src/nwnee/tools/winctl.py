# 指定したプロセス番号のウインドウだけを撮影・操作する（前面ウインドウは使わない）
# 使い方:
#   python winctl.py shot PID out.png
#   python winctl.py click PID x y      （クライアント座標）
#   python winctl.py key PID VK
import sys, ctypes, ctypes.wintypes as W
from PIL import Image

u = ctypes.windll.user32
g = ctypes.windll.gdi32
u.SetProcessDPIAware()

def find(pid):
    res = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)
    def cb(h, l):
        p = W.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h):
            r = W.RECT(); u.GetClientRect(h, ctypes.byref(r))
            res.append((r.right * r.bottom, h))
        return True
    u.EnumWindows(cb, 0)
    if not res:
        sys.exit('window not found')
    return max(res)[1]

def shot(h, out):
    r = W.RECT(); u.GetClientRect(h, ctypes.byref(r))
    w, ht = r.right, r.bottom
    hdc = u.GetDC(h); mdc = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, ht); g.SelectObject(mdc, bmp)
    u.PrintWindow(h, mdc, 3)  # PW_CLIENTONLY | PW_RENDERFULLCONTENT
    class BI(ctypes.Structure):
        _fields_ = [('biSize', W.DWORD), ('biWidth', W.LONG), ('biHeight', W.LONG), ('biPlanes', W.WORD),
                    ('biBitCount', W.WORD), ('biCompression', W.DWORD), ('biSizeImage', W.DWORD),
                    ('a', W.LONG), ('b', W.LONG), ('c', W.DWORD), ('d', W.DWORD)]
    bi = BI(ctypes.sizeof(BI), w, -ht, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * ht * 4)
    g.GetDIBits(mdc, bmp, 0, ht, buf, ctypes.byref(bi), 0)
    Image.frombuffer('RGBA', (w, ht), buf, 'raw', 'BGRA', 0, 1).convert('RGB').save(out)
    g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(h, hdc)
    print(out, w, ht)

def lp(x, y): return (y << 16) | (x & 0xffff)

if __name__ == '__main__':
    cmd, pid = sys.argv[1], int(sys.argv[2])
    h = find(pid)
    if cmd == 'shot':
        shot(h, sys.argv[3])
    elif cmd == 'click':
        x, y = int(sys.argv[3]), int(sys.argv[4])
        # 子ウインドウ（ボタン・リスト）があればそこへ送る
        pt = W.POINT(x, y)
        u.ClientToScreen(h, ctypes.byref(pt))
        c = u.WindowFromPoint(pt)
        if c and c != h and u.IsChild(h, c):
            u.ScreenToClient(c, ctypes.byref(pt))
            h, x, y = c, pt.x, pt.y
        import time
        u.PostMessageW(h, 0x200, 0, lp(x, y))
        time.sleep(0.15)
        u.PostMessageW(h, 0x201, 1, lp(x, y))
        time.sleep(0.15)
        u.PostMessageW(h, 0x202, 0, lp(x, y))
    elif cmd == 'key':
        vk = int(sys.argv[3], 0)
        u.PostMessageW(h, 0x100, vk, 0); u.PostMessageW(h, 0x101, vk, 0)
