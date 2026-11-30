"""ツールセット（nwtoolset.exe）の試験操作。ウインドウはプロセス番号とクラス名で探す（前面ウインドウは使わない）
  tsctl.py PID wins                      見えているトップのウインドウ
  tsctl.py PID tree CLASS                子ウインドウの一覧
  tsctl.py PID shot CLASS out.png        撮影（ウインドウ全体）
  tsctl.py PID click CLASS x y [r|d]     ウインドウ内の座標を押す（r=右、d=二度押し）
  tsctl.py PID key CLASS vk [ctrl]       キー（focus の子へ）
  tsctl.py PID text CLASS 文字列          WM_CHAR で文字を送る（focus の子へ）
  tsctl.py PID menu CLASS id             WM_COMMAND を送る
CLASS は クラス名 か クラス名:番号（同じクラスが複数あるとき）
"""
import sys, time, ctypes, ctypes.wintypes as W
from PIL import Image

u = ctypes.windll.user32
g = ctypes.windll.gdi32
u.SetProcessDPIAware()


def tops(pid, visible=True):
    res = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)
    def cb(h, l):
        p = W.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and (u.IsWindowVisible(h) or not visible):
            res.append(h)
        return True
    u.EnumWindows(cb, 0)
    return res


def cls(h):
    b = ctypes.create_unicode_buffer(256)
    u.GetClassNameW(h, b, 256)
    return b.value


def title(h):
    b = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(h, b, 512)
    return b.value


def find(pid, spec):
    name, _, idx = spec.partition(':')
    hs = [h for h in tops(pid) if cls(h) == name]
    if not hs:
        sys.exit('window not found: ' + spec)
    return hs[int(idx) if idx else 0]


def rect(h):
    r = W.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return r


def shot(h, out):
    r = rect(h)
    w, ht = r.right - r.left, r.bottom - r.top
    hdc = u.GetDC(h)
    mdc = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, ht)
    g.SelectObject(mdc, bmp)
    u.PrintWindow(h, mdc, 2)  # PW_RENDERFULLCONTENT（窓枠ごと）

    class BI(ctypes.Structure):
        _fields_ = [('biSize', W.DWORD), ('biWidth', W.LONG), ('biHeight', W.LONG), ('biPlanes', W.WORD),
                    ('biBitCount', W.WORD), ('biCompression', W.DWORD), ('biSizeImage', W.DWORD),
                    ('a', W.LONG), ('b', W.LONG), ('c', W.DWORD), ('d', W.DWORD)]
    bi = BI(ctypes.sizeof(BI), w, -ht, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * ht * 4)
    g.GetDIBits(mdc, bmp, 0, ht, buf, ctypes.byref(bi), 0)
    Image.frombuffer('RGBA', (w, ht), buf, 'raw', 'BGRA', 0, 1).convert('RGB').save(out)
    g.DeleteObject(bmp)
    g.DeleteDC(mdc)
    u.ReleaseDC(h, hdc)
    print(out, w, ht)


def deepest(h, sx, sy):
    """画面座標 (sx, sy) にある一番奥の子ウインドウ（重なりは見ない）"""
    while True:
        pt = W.POINT(sx, sy)
        u.ScreenToClient(h, ctypes.byref(pt))
        c = u.ChildWindowFromPointEx(h, pt, 1 | 2 | 4)  # 見えない・無効・透明は飛ばす
        if not c or c == h:
            return h
        h = c


def lp(x, y):
    return ((y & 0xffff) << 16) | (x & 0xffff)


def focus_child(h):
    tid = u.GetWindowThreadProcessId(h, None)

    class GTI(ctypes.Structure):
        _fields_ = [('cbSize', W.DWORD), ('flags', W.DWORD), ('hwndActive', W.HWND), ('hwndFocus', W.HWND),
                    ('hwndCapture', W.HWND), ('hwndMenuOwner', W.HWND), ('hwndMoveSize', W.HWND),
                    ('hwndCaret', W.HWND), ('rcCaret', W.RECT)]
    gi = GTI()
    gi.cbSize = ctypes.sizeof(GTI)
    u.GetGUIThreadInfo(tid, ctypes.byref(gi))
    return gi.hwndFocus or h


def main():
    pid, cmd = int(sys.argv[1]), sys.argv[2]
    a = sys.argv[3:]
    if cmd == 'wins':
        for h in tops(pid):
            r = rect(h)
            print(h, cls(h), repr(title(h)), (r.left, r.top, r.right - r.left, r.bottom - r.top))
        return
    h = find(pid, a[0])
    if cmd == 'tree':
        def walk(p, d):
            @ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)
            def cb(c, l):
                if u.GetParent(c) == p:
                    r = rect(c)
                    r0 = rect(h)
                    print('  ' * d, c, cls(c), repr(title(c)[:40]), (r.left - r0.left, r.top - r0.top, r.right - r.left, r.bottom - r.top),
                          'vis' if u.IsWindowVisible(c) else '')
                    walk(c, d + 1)
                return True
            u.EnumChildWindows(p, cb, 0)
        walk(h, 0)
    elif cmd == 'shot':
        shot(h, a[1])
    elif cmd == 'click':
        r = rect(h)
        sx, sy = r.left + int(a[1]), r.top + int(a[2])
        c = deepest(h, sx, sy)
        pt = W.POINT(sx, sy)
        u.ScreenToClient(c, ctypes.byref(pt))
        mode = a[3] if len(a) > 3 else ''
        dn, up, mk = (0x204, 0x205, 2) if mode == 'r' else (0x201, 0x202, 1)
        u.PostMessageW(c, 0x200, 0, lp(pt.x, pt.y))
        time.sleep(0.1)
        u.PostMessageW(c, dn, mk, lp(pt.x, pt.y))
        time.sleep(0.1)
        u.PostMessageW(c, up, 0, lp(pt.x, pt.y))
        if mode == 'd':
            time.sleep(0.05)
            u.PostMessageW(c, 0x203, 1, lp(pt.x, pt.y))
            time.sleep(0.05)
            u.PostMessageW(c, 0x202, 0, lp(pt.x, pt.y))
        print('click', c, cls(c), pt.x, pt.y)
    elif cmd == 'key':
        f = focus_child(h)
        vk = int(a[1], 0)
        u.PostMessageW(f, 0x100, vk, 1)
        u.PostMessageW(f, 0x101, vk, 0xC0000001)
        print('key', f, cls(f))
    elif cmd == 'text':
        f = focus_child(h)
        for ch in a[1]:
            u.PostMessageW(f, 0x102, ord(ch), 1)
        print('text', f, cls(f))
    elif cmd == 'menu':
        u.PostMessageW(h, 0x111, int(a[1]), 0)


if __name__ == '__main__':
    main()
