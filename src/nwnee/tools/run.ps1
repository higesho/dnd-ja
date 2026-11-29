# Build the test DLL, put it in bin\win32, start the game and print its PID
param([switch]$NoBuild)
$G = "L:\Games\GOG\TocaRaceDriver3\Neverwinter Nights Enhanced Edition"
if (-not $NoBuild) {
  cmd /c "`"$G\jp_work\dll\build.bat`" test" | Out-Null
  if ($LASTEXITCODE -ne 0) { "build failed"; exit 1 }
  Copy-Item "$G\jp_work\dll\test\version.dll" "$G\bin\win32\version.dll" -Force
}
$p = Start-Process -FilePath "$G\bin\win32\nwmain.exe" -WorkingDirectory "$G\bin\win32" -PassThru
$p.Id
