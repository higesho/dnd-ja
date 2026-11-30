#!/bin/sh
# ツールセットで新しいモジュール（日本語の名前）と区域を作る試験。引数: PID [モジュール名] [区域名]
P=$1
MN=${2:-日本語テスト}
AN=${3:-試しの洞窟}
cd "$(dirname "$0")/.."
T="python tools/tsctl.py $P"
$T click "#32770" 152 132 2>/dev/null; sleep 2
$T click TdlgWelcome 45 162 2>/dev/null; sleep 0.5
$T click TdlgWelcome 245 402 2>/dev/null; sleep 4
$T wins | grep -q TdlgModuleWizard || { $T menu TfrmFrame 43; sleep 4; }
$T click TdlgModuleWizard 122 377; sleep 2
python tools/ts_typein.py $P TdlgModuleWizard 100 192 "$MN"
$T click TdlgModuleWizard 122 377; sleep 3
$T click TdlgModuleWizard 167 176; sleep 4
python tools/ts_typein.py $P TdlgAreaWizard 120 126 "$AN"
$T click TdlgAreaWizard 110 288; sleep 0.5
$T click TdlgAreaWizard 164 393; sleep 2
$T click TdlgAreaWizard 240 161; sleep 0.5
$T click TdlgAreaWizard 164 393; sleep 2
$T click TdlgAreaWizard 244 393; sleep 5
$T shot TdlgModuleWizard shots/wiz.png
