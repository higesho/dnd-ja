@echo off
rem Build winmm.dll for the toolset (put it next to NWN2ToolsetLauncher64.exe)
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d "%~dp0"
if not exist obj mkdir obj
ml64 /nologo /c /Foobj\proxy.obj proxy.asm || exit /b 1
rc /nologo /fo obj\tsjp.res tsjp.rc || exit /b 1
cl /nologo /O2 /W3 /MT /LD /utf-8 /GS- /Foobj\ tsjp.c obj\proxy.obj obj\tsjp.res /Fe:winmm.dll /link /DEF:winmm.def /IMPLIB:obj\winmm.lib kernel32.lib user32.lib || exit /b 1
