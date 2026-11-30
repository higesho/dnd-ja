@echo off
rem Build glu32.dll (32-bit) for nwtoolset.exe (put it in bin\win32)
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars32.bat" >nul
cd /d "%~dp0"
if not exist obj mkdir obj
cl /nologo /O2 /W3 /MT /LD /utf-8 /GS- /Foobj\ tsjp.c glu_stubs.c /Fe:glu32.dll /link /DEF:glu32.def /IMPLIB:obj\glu32.lib kernel32.lib user32.lib gdi32.lib shell32.lib || exit /b 1
