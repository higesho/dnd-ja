# System の winmm.dll の関数一覧から、転送用の winmm.def と proxy.asm と proxy_names.h を作る
import pefile, os

here = os.path.dirname(os.path.abspath(__file__))
pe = pefile.PE(os.path.join(os.environ['SystemRoot'], 'System32', 'winmm.dll'))
syms = pe.DIRECTORY_ENTRY_EXPORT.symbols
named = [(s.ordinal, s.name.decode()) for s in syms if s.name]
noname = [s.ordinal for s in syms if not s.name]

with open(os.path.join(here, 'winmm.def'), 'w', encoding='utf-8', newline='\r\n') as f:
    f.write('LIBRARY winmm\nEXPORTS\n')
    for i, (o, n) in enumerate(named):
        f.write(f'    {n}=p_{n} @{o}\n')
    for o in noname:
        f.write(f'    ord{o}=p_ord{o} @{o} NONAME\n')

with open(os.path.join(here, 'proxy.asm'), 'w', encoding='utf-8', newline='\r\n') as f:
    f.write('; winmm.dll の関数を System の winmm.dll へ渡す（gen_proxy.py が作る）\nEXTERN g_mm:QWORD\n\n.code\n')
    f.write('FWD MACRO name, idx\nPUBLIC name\nname PROC\n    jmp qword ptr [g_mm + idx*8]\nname ENDP\nENDM\n\n')
    k = 0
    for o, n in named:
        f.write(f'FWD p_{n}, {k}\n'); k += 1
    for o in noname:
        f.write(f'FWD p_ord{o}, {k}\n'); k += 1
    f.write('END\n')

with open(os.path.join(here, 'proxy_names.h'), 'w', encoding='utf-8', newline='\r\n') as f:
    f.write('/* gen_proxy.py が作る: 転送する関数（名前のないものは序数） */\n')
    f.write(f'#define MM_N {len(named) + len(noname)}\n')
    f.write('static const char *g_mmnames[MM_N] = {\n')
    for o, n in named:
        f.write(f'    "{n}",\n')
    for o in noname:
        f.write(f'    (const char *)(ULONG_PTR){o},\n')
    f.write('};\n')
print(len(named), 'named,', noname, 'noname')
