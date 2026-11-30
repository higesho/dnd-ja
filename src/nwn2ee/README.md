# ネヴァーウィンター・ナイツ2 エンハンスド・エディション 日本語化（ソース）

ゲームのフォルダ（`nwn2.exe` があるフォルダ）に置く version.dll（システムの version.dll の代理）と winmm.dll（ツールセット用、システムの winmm.dll の代理）、ツールセットのプラグイン、訳の表を作る道具のソースです。

- `dll/` … ゲーム用の DLL の C ソースと組み立て用の `build.bat`（Visual Studio 2022 の x64 用 C コンパイラ）
  - ゲームが読むファイルを `nwn2jp\files` の同じ場所にある日本語の物に読み替えます（`localization\english\dialog.tlk`・`dialogee.tlk`、`tlk\westgate.tlk`、キャンペーンの `campaign.cam` など）
  - 画面のフォント（`ui\default\fonts\*.ttf`）を `nwn2jp\fonts` の日本語のフォントに読み替えます
  - 画面の XML に直接書かれた英語を、`nwn2jp\ui.tsv` の表で置き換えた写しを `nwn2jp\cache` に作って読ませます
  - 冒険（`.mod`）の中の資源を `nwn2jp\modpatch\<冒険名>` の物に差し替えた写しを `nwn2jp\cache` に作って読ませます
  - 冒険の名前などの UTF-8 の文字列を広い文字に直すところを UTF-8 として扱い、日本語の名前のモジュールを開けるようにします
  - 台本の命令のうち画面に文を出すもの（SpeakString・SendMessageToPC・FloatingTextStringOnCreature・SetCustomToken など）が呼ばれる直前に、引数の文を `nwn2jp
cs.tsv` の表で置き換えます（命令の呼び出し口 RunCommand の仮想関数表の欄を差し替え。`nwn2.exe` の版が違えば何もしません）
- `tsdll/` … ツールセット（`NWN2ToolsetLauncher64.exe`）用の winmm.dll の C ソースと `build.bat`。ゲーム本体など他のプログラムでは何もしません
  - ツールセットが読む `dialog.tlk` を `nwn2jp` の日本語の TLK に読み替えます
  - スクリプトのコンパイラなどが使う `wcstombs` を ANSI で直すものに差し替え、日本語の名前のモジュールでもスクリプトをコンパイルできるようにします
  - `gen_proxy.py` はシステムの winmm.dll から転送用の `winmm.def`・`proxy.asm`・`proxy_names.h` を作ります
- `toolset/` … ツールセットの画面の訳を入れる道具
  - `restool.cs`（`restool.exe`）は .NET の DLL の文字列資源を書き出し（`dump`）、訳の表から `.resources` を作ります（`build`）
  - `collect_ts.py` はツールセットの DLL から訳す文字列を集め、`build_sat.py` は訳から言語資源 DLL（`ja\*.resources.dll`、`nwn2toolset\Plugins64\ja\*.resources.dll`）を作ります。ツールセットと同じ公開鍵（`sn -e <ゲーム>\NWN2Toolset64.dll pub.snk` で取り出す）で遅延署名します
  - `propkeys.cs` はプロパティの名前・説明の資源のうち、元の DLL に無いキーを書き出します
  - `make_classif.py` は設計図のパレットの分類の表（`nwn2jp\ts_classif.tsv`）を作ります
  - `plugin/NWN2JPPlugin.cs` はツールセットのプラグインです。パレットの分類を日本語にそろえ、プロパティの窓の題を日本語にし、`.mod` に書くモジュールの説明を UTF-8 で書くようにします。`plugin/build.bat <ゲームのフォルダ>` で組み立てます
  - `plugin/NWN2JPTest.cs` と `tests/*.cs` は試験専用のプラグインと、それに読ませる試験の手順です。配布しません
  - `ilscan.cs`・`uia.cs` は調べもの・試験用の道具です
- `tools/` … 原作のデータから訳す元の文を取り出し、訳から TLK と差し替え用の資源を作る Python スクリプト、英語のまま残る文を探す道具（`check_*.py`・`ncs_cands.py`）と、試験用の道具（`nw2ctl.py` はゲーム、`tscmd.sh`・`clickat.py`・`keyat.py`・`shotwin.py` などはツールセットを窓の名前や番号で操作します）
- 配布版と試験版: `dll/build.bat` は配布版（`dll/version.dll`）、`dll/build.bat test` は試験版（`dll/test/version.dll`、`NWN2JP_TEST` 付き）を作ります。試験の道具（`tools/nw2ctl.py`）は試験版を使います。試験版は配布しません

訳の表・フォント・原作のファイル・ツールセットの公開鍵は含みません。原作は各自で用意してください。
