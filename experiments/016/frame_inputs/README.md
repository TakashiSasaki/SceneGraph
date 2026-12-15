# A02　TUM と EgoViz の元画質入力

開発用14動画の **16,862コマを1回ずつ元の向き・解像度で再生**し、既存フレーム台帳の時刻とRGBを検証する。K0、K1、K1_equal、K2、K3、K4 の違いは、同じ台帳の行を選ぶ条件と処理順で表す。検出器やVLMの呼出しは0回。ここで確認するのは画像と処理順までで、検索の精度や追跡の性能は別の試験で測る。

[6条件別の枚数と容量](reports/totals.tsv) ｜ [動画ごとの84行](reports/coverage.tsv) ｜ [元映像の場所と照合値](reports/videos.json) ｜ [全コマの対応表](reports/inputs.jsonl.gz) ｜ [処理順のハッシュ](reports/orders.tsv)

|選択|TUM 全数|うち保存済み|EgoViz 全数|うち保存済み|合計|要復元|
|---|---:|---:|---:|---:|---:|---:|
|K0|300|300|266|266|566|0|
|K1|941|941|697|697|1,638|0|
|K1_equal|941|144|697|131|1,638|1,363|
|K2|1,185|1,185|915|915|2,100|0|
|K3|8,903|1,185|7,959|1,425|16,862|14,252|
|K4|1,185|1,185|915|915|2,100|0|

6行は同じコマを共有する。K1_equal で要復元の1,363枚も全て K3 に含まれる。既存 PNG は合計2,610枚で、[TUMの1,185枚](../inputs/tum.jsonl)、[EgoVizの915枚](../inputs/ego.jsonl)、[EgoVizの最初の動画の補完](../complement.py)510枚。補完と K2 を合わせると `ego_7115c084e3af` の570コマを全て使える。確認用の `video-source-frame.png` は同動画の先頭とRGBが一致し、重ねて数えていない。

## どの画像を使うか

- `K0` は各動画の先頭から1秒ごとの区間の最初のコマ。`K1` は縮小グレー画像の差分、先頭・末尾、カットとその前後の鮮鋭度で選ぶ。[元の選択処理](../frames.py)を使用した。`K1_equal` は各動画で K1 と同数になるように両端を含む等間隔のフレーム番号を丸める。K1 と同じ時刻が選ばれる保証はない。
- `K2` は K0 と K1 の和集合。`K3` は各開発動画の全編。独立評価向けの診断区間や、単発検出・文字不一致で後から加える `K2_extra` は含めない。
- `K4` は K2 と同じ画像IDを使い、動画ごとにフレームIDの SHA-256 昇順で入力する。既存の `k4_order` に合うことを照合し、前後の状態を渡さず1枚ずつ処理する。結果を時刻・コマ番号順に戻す。既存の[時系列比較](../temporal_probe.py)の1動画の検出結果を複製していない。
- 保存済み PNG の実体はリポジトリ直下の `.local/data/tum016/K2/`、`.local/data/ego016/K2/` と `experiments/016/.local/complement/` にある。全コマのRGBを並べると63,217,612,800バイトになる。未保存分は常時1コマずつ復元し、全件をディスクに書かない。動画、PNG、MCAP、作業用の中間ファイルはGit管理外。
- 元データの作者・配布条件・取得元は [TUM](../tum_sources.json) と [EgoViz](../ego_attribution.json) を参照。TUM は配布された AVI、EgoViz は[頭部左カメラ](../ego_sources.json)のみ。どちらも開発用で、映像間の共通時計や現物の収納先を保証しない。

## 元の記録との照合

[scan_inputs.py](scan_inputs.py) は PyAV のデコードを1スレッドに設定し、[既存のデコーダー](../frames.py)で各動画を先頭から表示順に読む。全コマで番号、PTS、時刻単位、回転、画素寸法、RGBのハッシュ、差分、鮮鋭度と抽出結果を台帳と比較する。タイムスタンプは `offset_ms + round(1000 × (PTS × time_base − 先頭の時刻))` で再計算する。動画ごとの相対時刻を保持し、異なる収録を連続した時系列にしない。

[frame_catalog.py](frame_catalog.py) は元映像のファイルハッシュを検証し、EgoViz については[既存のカメラ読取処理](../ego_video.py)を通して元 MCAP のカメラ時刻、ログ時刻、H.264パケット番号と個数をMP4の時刻表に突き合わせる。MP4のPTSは先頭との差をマイクロ秒に丸めた値。対応表の `timestamp_ns` と `log_time_ns` は丸める前の値で、`h264_sha256` はMCAPの1メッセージ中の映像データに対する値。ほかのセンサー値や動作ラベルは渡さない。

`inputs.jsonl.gz` は1行1フレーム。`clip_id` で `videos.json` の元動画を、`number` で表示順の0始まりのコマを特定できる。`selected` は対象となる選択法。`storage` が `K2` と `gap` なら `path` はリポジトリ直下からの相対パス、`stream` は `path=null` で復元する。`sha256` は入力用PNGのバイト列、`rgb_sha256` は画像を展開したRGBのバイト列の照合値。PNGは同じ画素でも圧縮の設定でハッシュが変わる。

- 保存済み全件はファイルのハッシュと画素を照合した。欠けた場合はTUMで圧縮レベル6、EgoVizで1を使い、元のPNGと同じハッシュになった場合のみ返す。改変を検知した既存ファイルは置き換えず停止する。
- 未保存分は原画と同じRGB8のPNGをインメモリで組み立てる。フィルター0、圧縮レベル0。全コマで入力PNGのハッシュを計算し、元のRGBハッシュと台帳を照合する。生成PNGを再度開いてRGBへ戻す検査は動画ごとの最初の復元分、コマ番号が100の倍数の復元分、末尾が復元の場合の末尾に行う。再生時の `--pixels` は対象PNGを全て開いてRGBを検証する。
- [追加の再生対照](reports/replay.json)では、各動画の先頭と最初のK2外を元動画から強制復元した。28枚（K2の14枚、補完1枚、未保存13枚）全てでPNGとRGBのハッシュが一致した。
- K4はモデルの代わりにPNGハッシュを返す関数で全件を再生した。TUMの1,185枚中1,177枚、EgoVizの915枚中905枚は時刻順から位置が変わり、残りの18枚は並べ替えた後も偶然同じ位置だった。時刻順に戻すと2,100枚全てでK2とID・時刻・画像が一致した。この関数は物体認識や追跡を行わない。

## 実行方法

リポジトリのルートと既存の016用環境を使う。保存表の再集計とテストには元画像の再取得は要らない。既存の PyAV、NumPy、Pillow と同じバージョンを推奨する。処理スレッドを制限するためCLIを独立したPythonプロセスとして起動する。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/frame_inputs'
& $p -B -X utf8 "$d/frame_catalog.py" check
& $p -B -X utf8 "$d/test_frame_inputs.py" -v
~~~

元動画がある作業コピーでの再生例。1枚を指定する場合のみ `--export` で `frame_inputs/.local/exports/` に出力できる。指定しなければ照合だけで画像を保存しない。既存の画像を使わず元動画から復元するには `--original` を加える。

~~~powershell
& $p -B -X utf8 "$d/replay_inputs.py" tum K3 --frame-id freiburg1_desk:00000001 --pixels
& $p -B -X utf8 "$d/replay_inputs.py" ego K4 --clip ego_7115c084e3af
& $p -B -X utf8 "$d/replay_inputs.py" ego K1_equal --pixels
& $p -B -X utf8 "$d/replay_controls.py"
~~~

[再生API](replay_inputs.py) の `iter_inputs(dataset, method, clip=None)` は `(metadata, png_bytes)` を1枚ずつ返す。画像ファイルがない場合は返されたバイト列を直接使う。`independent(dataset, predict, clip=None)` は各呼出しにPNGのバイト列だけを与え、動画単位で時刻順に戻す。呼出し側も前回の出力や追跡状態を持ち越さないこと。K4の保存済みファイルが欠けている場合に限り、表示順で復元したPNGを1動画単位で一時保存して指定順に読み出す。5GBに達する場合はこの一時保存を拒否する。

最初から対応表を作る場合には既存の元動画・K2画像・補完記録、EgoVizのMCAPと時刻表を使用する。初回の全件走査には数分かかる。中断後は完了済みの動画を `.local/verified/` から再利用する。`scan_inputs.py` は `tum` または `ego` と `--clip` で限定できる。保存済みの表と違った場合は停止する。

~~~powershell
& $p -B -X utf8 "$d/scan_inputs.py" all
& $p -B -X utf8 "$d/frame_catalog.py" build
& $p -B -X utf8 "$d/replay_controls.py" --save
~~~
