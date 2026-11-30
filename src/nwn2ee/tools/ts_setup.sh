#!/bin/sh
# ツールセット（PID $1）で試験用の区域 jp_area・会話・スクリプトを作る
cd "/l/Games/GOG/TocaRaceDriver3/NWN2 Enhanced Edition/jp_work"
U=toolset/uia.exe; P=$1
$U max $P
tools/tscmd.sh "menu ファイル/新規/区域" 4 >/dev/null
$U settext $P id:textBoxAreaName jp_area; $U invoke $P id:_buttonNext; sleep 1; $U invoke $P id:_buttonFinish; sleep 10
tools/tscmd.sh "menu ファイル/新規/会話" 4
tools/tscmd.sh "menu ファイル/新規/スクリプト" 4
