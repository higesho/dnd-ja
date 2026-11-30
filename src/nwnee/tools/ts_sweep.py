"""ツールセットのメニュー項目を順に開いて、開いた窓を閉じる（TLK の使用箇所を集めるため）
  ts_sweep.py PID id...   各窓の画面を shots/sweep/ に撮る"""
import sys, os, time, ctypes
sys.path.insert(0, os.path.dirname(__file__))
import tsctl
u = ctypes.windll.user32
pid = int(sys.argv[1])
frame = tsctl.find(pid, 'TfrmFrame')
os.makedirs('shots/sweep', exist_ok=True)
base = set(tsctl.tops(pid))
for a in sys.argv[2:]:
    i = int(a)
    u.PostMessageW(frame, 0x111, i, 0)
    time.sleep(3)
    for round_ in range(4):
        new = [h for h in tsctl.tops(pid) if h not in base and u.IsWindowVisible(h)]
        if not new:
            break
        for h in new:
            b = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, b, 256)
            print(i, tsctl.cls(h), b.value.encode('utf-8', 'replace').decode('utf-8'), flush=True)
            try:
                tsctl.shot(h, 'shots/sweep/%d_%s.png' % (i, tsctl.cls(h).strip('#')))
            except Exception as e:
                print('shot fail', e)
            u.PostMessageW(h, 0x10, 0, 0)
        time.sleep(2)
