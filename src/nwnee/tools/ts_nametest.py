"""区域の特性の「名前」に文字列を入れて OK し、開き直して読み戻す（壊れ方を調べる）
  ts_nametest.py PID 文字列...
"""
import sys, time, ctypes
sys.path.insert(0, __import__('os').path.dirname(__file__))
import tsctl

u = ctypes.windll.user32
pid = int(sys.argv[1])


def dlg():
    for _ in range(30):
        hs = [h for h in tsctl.tops(pid) if tsctl.cls(h) == 'TdlgAreaProperties']
        if hs:
            return hs[0]
        time.sleep(0.2)
    sys.exit('no dialog')


def name_edit(h):
    r = tsctl.rect(h)
    return tsctl.deepest(h, r.left + 300, r.top + 69)


frame = tsctl.find(pid, 'TfrmFrame')
for s in sys.argv[2:]:
    u.PostMessageW(frame, 0x111, 69, 0)
    h = dlg()
    time.sleep(0.5)
    e = name_edit(h)
    u.SendMessageW(e, 0xB1, 0, -1)
    for ch in s:
        u.PostMessageW(e, 0x102, ord(ch), 1)
        time.sleep(0.02)
    time.sleep(0.3)
    r = tsctl.rect(h)
    ok = tsctl.deepest(h, r.left + 419, r.top + 520)
    u.PostMessageW(ok, 0x201, 1, 0)
    u.PostMessageW(ok, 0x202, 0, 0)
    time.sleep(1.0)
    u.PostMessageW(frame, 0x111, 69, 0)
    h = dlg()
    time.sleep(0.5)
    e = name_edit(h)
    b = ctypes.create_unicode_buffer(512)
    u.SendMessageW(e, 0x0D, 512, b)
    got = b.value
    print(s, '->', got.encode('unicode_escape').decode(), '| in', s.encode('utf-8').hex(' '),
          '| out', got.encode('cp1252', 'replace').hex(' ') if all(ord(c) < 256 for c in got) else got.encode('utf-8', 'replace').hex(' '))
    r = tsctl.rect(h)
    cancel = tsctl.deepest(h, r.left + 497, r.top + 520)
    u.PostMessageW(cancel, 0x201, 1, 0)
    u.PostMessageW(cancel, 0x202, 0, 0)
    time.sleep(0.8)
