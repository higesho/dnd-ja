# ネヴァーウィンター・ナイツ2 エンハンスド・エディション 日本語化（ソース）

ゲームのフォルダ（`nwn2.exe` があるフォルダ）に置く version.dll（システムの version.dll の代理）と、訳の表を作る道具のソースです。

- `dll/` … DLL の C ソースと組み立て用の `build.bat`（Visual Studio 2022 の x64 用 C コンパイラ）
  - ゲームが読むファイルを `nwn2jp\files` の同じ場所にある日本語の物に読み替えます（`localization\english\dialog.tlk`・`dialogee.tlk`、`tlk\westgate.tlk`、キャンペーンの `campaign.cam` など）
  - 画面のフォント（`ui\default\fonts\*.ttf`）を `nwn2jp\fonts` の日本語のフォントに読み替えます
  - 画面の XML に直接書かれた英語を、`nwn2jp\ui.tsv` の表で置き換えた写しを `nwn2jp\cache` に作って読ませます
  - 冒険（`.mod`）の中の資源を `nwn2jp\modpatch\<冒険名>` の物に差し替えた写しを `nwn2jp\cache` に作って読ませます
- `tools/` … 原作のデータから訳す元の文を取り出し、訳から TLK と差し替え用の資源を作る Python スクリプトと、試験用の道具
- 配布版と試験版: `dll/build.bat` は配布版（`dll/version.dll`）、`dll/build.bat test` は試験版（`dll/test/version.dll`、`NWN2JP_TEST` 付き）を作ります。試験の道具（`tools/nw2ctl.py`）は試験版を使います。試験版は配布しません

訳の表・フォント・原作のファイルは含みません。原作は各自で用意してください。
