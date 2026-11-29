@echo off
rem Build version.dll (put it in bin\win32 next to nwmain.exe)
rem   build.bat       = release build -> version.dll
rem   build.bat test  = test build with /DNWNJP_TEST, not for release -> test\version.dll
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d "%~dp0"
set O=obj
set OUT=version.dll
set DEF=
if "%1"=="test" (
  set O=obj\test
  set OUT=test\version.dll
  set DEF=/DNWNJP_TEST
)
if not exist obj mkdir obj
if not exist %O% mkdir %O%
if not exist test mkdir test
ml64 /nologo /c /Fo%O%\proxy.obj proxy.asm || exit /b 1
rc /nologo /fo %O%\nwnjp.res nwnjp.rc || exit /b 1
cl /nologo /O2 /W3 /MT /LD /utf-8 /GS- %DEF% /Fo%O%\ nwnjp.c %O%\proxy.obj %O%\nwnjp.res /Fe:%OUT% /link /DEF:version.def /IMPLIB:%O%\version.lib kernel32.lib user32.lib gdi32.lib || exit /b 1
