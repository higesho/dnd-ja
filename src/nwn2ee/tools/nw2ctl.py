"""NWN2 EE の試験操作（ウインドウは題名で探す。前面ウインドウ・本物のマウスは使わない。試験版 DLL が要る）
  nw2ctl.py pid
  nw2ctl.py shot out.png
  nw2ctl.py cmd "click 640 300" "wait 500" "key 27" ... [--shot out.png] [--wait 秒]
命令: click x y / rclick x y / move x y / key VK / char code / wait ms / release
"""
import sys, os, time, ctypes, ctypes.wintypes as W
sys.path.insert(0, os.path.dirname(__file__))
import winctl

GAME = r"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition"
CMD = os.path.join(GAME, r"nwn2jp\cmd.txt")
TITLE = "Dungeons & Dragons Neverwinter Nights 2: Enhanced Edition"
u = ctypes.windll.user32


def find_window():
    res = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)
    def cb(h, l):
        n = u.GetWindowTextLengthW(h)
        if n:
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            if b.value == TITLE and u.IsWindowVisible(h):
                p = W.DWORD()
                u.GetWindowThreadProcessId(h, ctypes.byref(p))
                res.append((h, p.value))
        return True
    u.EnumWindows(cb, 0)
    if not res:
        sys.exit('window not found')
    return res[0]


def main():
    a = sys.argv[1:]
    h, pid = find_window()
    if a[0] == 'pid':
        print(pid)
        return
    if a[0] == 'shot':
        winctl.shot(h, a[1])
        return
    if a[0] == 'cmd':
        shot, wait, lines, i = None, 1.0, [], 1
        while i < len(a):
            if a[i] == '--shot':
                shot = a[i + 1]; i += 2; continue
            if a[i] == '--wait':
                wait = float(a[i + 1]); i += 2; continue
            lines.append(a[i]); i += 1
        with open(CMD, 'w') as f:
            f.write('\n'.join(lines) + '\n')
        for _ in range(1200):
            if not os.path.exists(CMD):
                break
            time.sleep(0.1)
        time.sleep(wait)
        if shot:
            winctl.shot(h, shot)


if __name__ == '__main__':
    main()
