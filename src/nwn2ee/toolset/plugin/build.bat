@echo off
rem Build NWN2JPPlugin.dll (put it in <game>\nwn2toolset\Plugins64)
rem   build.bat <game folder>
rem The toolset loads only plugins signed with its own public key, so the DLL is delay-signed
rem with ..\pub.snk, the public key taken from the toolset:  sn -e <game>\NWN2Toolset64.dll ..\pub.snk
rem The test plugin (NWN2JPTest.cs) is built the same way and is not for release.
setlocal
set G=%~1
if "%G%"=="" (echo usage: build.bat "game folder" & exit /b 1)
cd /d "%~dp0"
set CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe
"%CSC%" -nologo -target:library -platform:x64 -optimize -delaysign+ -keyfile:..\pub.snk -r:"%G%\NWN2Toolset64.dll" -r:"%G%\SandBar.dll" -r:"%G%\OEIShared64.dll" -r:System.Windows.Forms.dll -out:NWN2JPPlugin.dll NWN2JPPlugin.cs || exit /b 1
