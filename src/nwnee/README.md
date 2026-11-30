# ネヴァーウィンター・ナイツ エンハンスド・エディション 日本語化（ソース）

ゲームの `bin\win32` に置く version.dll（システムの version.dll の代理）と、訳の表を作る道具のソースです。

- `dll/` … DLL の C ソースと組み立て用の `build.bat`（Visual Studio 2022 の x64 用 C コンパイラ）
  - 日本語の字をフォントの字の表に足し、文字の幅・折り返し・入力欄を UTF-8 の日本語向けに直します
  - `lang\en\data\dialog.tlk`、プレミアム・モジュールの文字列表 `data\tlk\ossian.tlk`、冒険の一覧（`data\nwm`・`data\mod` の `repository.json`）を `nwnjp` フォルダの日本語の物に読み替えます
  - 冒険の中に埋め込まれた文（会話・日誌・品物の名前など）と、台本が画面に出す文を、`nwnjp` の表（`emb.tsv`・`ncs.tsv`）で日本語に置き換えます
- `tools/` … 原作のデータから訳す元の文を取り出し、訳から `dialog.tlk`・`emb.tsv`・`ncs.tsv`・`ossian.tlk`・`repo_*.json` を作る Python スクリプトと、試験用の道具
  - 冒険の名前（`module.ifo` の `Mod_Name`）は置き換えません。ゲームはこの名前でセーブのファイル名を作るため、`extract_emb.py build` が `emb.tsv` から外します
  - `dumpstack.py` は落ちたときのダンプから呼び出しの流れを並べる道具です
  - `extract_dlc.py` はあとから入れたプレミアム・モジュール（ダガーフォードの闇・ソード・コーストの海賊）の文を別の番号で取り出します。`build_ossian.py` は `ossian.tlk` を書き出します
- 配布版と試験版: `dll/build.bat` は配布版（`dll/version.dll`）、`dll/build.bat test` は試験版（`dll/test/version.dll`、`NWNJP_TEST` 付き）を作ります。試験の道具（`tools/nwctl.py`）は試験版を使います。試験版は配布しません

訳の表・フォント・原作のファイルは含みません。原作は各自で用意してください。
