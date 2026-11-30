#!/bin/sh
# ツールセットを開いたあと、日本語テスト.mod を開く。引数: PID
P=$1
cd "$(dirname "$0")/.."
T="python tools/tsctl.py $P"
for i in 1 2 3 4 5 6 7 8 9 10; do $T wins 2>/dev/null | grep -q "TdlgWelcome\|#32770" && break; sleep 2; done
$T click "#32770" 152 132 2>/dev/null; sleep 2
$T click TdlgWelcome 45 186; sleep 1
$T click TdlgWelcome 120 211; sleep 0.5
$T click TdlgWelcome 245 402; sleep 8
$T wins | iconv -f cp932 -t utf-8 | grep -v TApplication
