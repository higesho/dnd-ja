#!/bin/sh
# ツールセットの試験プラグインに命令を送り、結果を待って表示する
#   tscmd.sh "命令" [待つ秒]
J="/l/Games/GOG/TocaRaceDriver3/NWN2 Enhanced Edition/nwn2jp"
n=$(wc -l < "$J/tstest.log" 2>/dev/null || echo 0)
printf '%s\n' "$1" > "$J/tscmd.txt"
sleep ${2:-2}
tail -n +$((n+1)) "$J/tstest.log"
