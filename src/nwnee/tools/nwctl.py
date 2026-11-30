"""NWN EE の試験操作（ウインドウは題名で探す。前面ウインドウは使わない）
  nwctl.py shot out.png
  nwctl.py cmd "click 511 350" "wait 500" "key 41 27" ... [--shot out.png] [--wait 秒]
  nwctl.py pid
キーは「key <SDL scancode> <SDL keycode>」。Esc=41 27, Enter=40 13, Space=44 32
"""
import sys, os, time, ctypes, ctypes.wintypes as W
sys.path.insert(0, os.path.dirname(__file__))
import winctl

GAME = r"L:\Games\GOG\TocaRaceDriver3\Neverwinter Nights Enhanced Edition"
CMD = os.path.join(GAME, r"bin\win32\nwnjp\cmd.txt")
TITLE = "Neverwinter Nights: Enhanced Edition"
u = ctypes.windll.user32


def find_window():
    res = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)
    def cb(h, l):
        n = u.GetWindowTextLengthW(h)
        if n:
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            if b.value.startswith(TITLE) and u.IsWindowVisible(h):
                p = W.DWORD()
                u.GetWindowThreadProcessId(h, ctypes.byref(p))
                res.append((h, p.value, b.value))
        return True
    u.EnumWindows(cb, 0)
    if not res:
        sys.exit('window not found')
    return res[0]


def main():
    a = sys.argv[1:]
    h, pid, title = find_window()
    if a[0] == 'pid':
        print(pid, title)
        return
    if a[0] == 'shot':
        winctl.shot(h, a[1])
        return
    if a[0] == 'cmd':
        shot = None
        wait = 1.0
        lines = []
        i = 1
        while i < len(a):
            if a[i] == '--shot':
                shot = a[i + 1]; i += 2; continue
            if a[i] == '--wait':
                wait = float(a[i + 1]); i += 2; continue
            lines.append(a[i]); i += 1
        with open(CMD, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
        for _ in range(600):
            if not os.path.exists(CMD):
                break
            time.sleep(0.1)
        time.sleep(wait)
        if shot:
            winctl.shot(h, shot)


if __name__ == '__main__':
    main()
