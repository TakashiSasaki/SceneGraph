# 段階別R1のK2からI5の再確認へ

[adapter.py](adapter.py) は [frame_stage の実行器](../frame_stage/run_stage.py) が作る1収録・1モデルの K2 台帳を [i5_bridge/run.py](../i5_bridge/run.py) に接続する。開発用の Q-staged、G-staged だけを扱う。全景は `--view global`、局所は `--view local` で別に登録する。R5 や通常の認識結果は従来の i5_bridge を使う。

**2026年12月15日 JST の確認範囲**は入力照合と実画像を使った模擬応答テスト。確認時点で `frame_stage/runs/` の実出力は未取得。R1、I5 の実回答や検索精度は未測定。

## CPUでの確認

リポジトリ直下で実行する。最初の2つは台帳や推論結果がなくても使える。

```powershell
$python = '.local/sgg-env/Scripts/python.exe'
$dir = 'experiments/016/i5_frame'
& $python -B -X utf8 "$dir/adapter.py" catalog
& $python -B -X utf8 "$dir/adapter.py" catalog --dataset tum --clip freiburg1_desk --through-ms 9999
& $python -B -X utf8 "$dir/test_adapter.py" -v
```

|照合した入力|必要なK2|元のK2区分と共通|不足|
|---|---:|---:|---:|
|TUM 6収録、登録済み質問の締切|1,185|1,185|0|
|EgoViz 8収録、登録済み質問の締切|915|915|0|
|例として freiburg1_desk の9,999 msまで|43|41|2|

入力の予定数は各モデル共通。[質問](../queries/tum.jsonl)の締切以前で K2 を再選定し、共通のコマは ID、番号、収録、時刻、サイズ、PTS と時間単位、RGB の SHA-256 を照合した。例の不足は `freiburg1_desk:00000246` と `freiburg1_desk:00000299`。後続時刻のコマや他区分の出力で補わない。

テスト6件では実際の TUM と EgoViz の PNG を使い、[既存の模擬HTTP応答](../frame_stage/test_stage_packets.py)を基にメモリ上で箱の応答を作った。TUM の最初の1枚を使った縮小試験では q03 の近傍91コマを原動画から復元した。I5-Q、I5-G 各91件、計182件を未実行のまま一時台帳に登録し照合した。EgoViz は締切0 ms の局所条件で1コマを確認した。空の正常応答、上流失敗、モデル違い、模擬用台帳、切り出し検査値や受領記録の変更も検査した。モデル起動と重みへのアクセスはテスト内で禁止し、一時出力は当フォルダの `.local/` 内で破棄する。

## 実際のR1台帳が揃った後

`source` は `016/frame_stage/runs/` 配下の実行名。I5 の保存先は `016/i5_frame/.local/runs/` に分離する。以下は全景の例。最初の `inspect` で全景・局所それぞれの有効数、失敗、不足を表示する。短い時刻で試すときは `inspect` と `prepare` の両方に同じ `--through-ms` を付ける。

```powershell
$src = 'fs-v1-tum-freiburg1_desk-k2-Q'
$run = 'i5-fs-desk-q03-q-global-v1'
& $python -B -X utf8 "$dir/adapter.py" inspect $src
& $python -B -X utf8 "$dir/adapter.py" prepare $run $src freiburg1_desk Q-staged --question q03 --view global --dry-run
& $python -B -X utf8 "$dir/adapter.py" prepare $run $src freiburg1_desk Q-staged --question q03 --view global
& $python -B -X utf8 "$dir/adapter.py" check $run
& $python -B -X utf8 "$dir/adapter.py" status $run
```

- `prepare` の既定は締切までの全K2が有効な場合に限る。未出力だけが欠けており有効なコマが1枚以上ある場合、明示的な `--pilot` で縮小試験を許す。必要な出力に失敗を含む場合は拒否する。正常な空のグラフも記録し、候補がなければ0要求にする。
- [stage_audit](../frame_stage/stage_audit.py) で元の要求・保存応答・切り出し・最終グラフを再生し、[plan.py](../i5_bridge/plan.py) の期限内のコマだけを検索に渡す。個別の未保存PNGは元動画から復元して照合する。監査対象には締切後の台帳も含むため、検査した全件数と検索に使える件数は異なる。
- `--dry-run` は計画表示のみ。外すと新しい名前で登録し、対象の近傍画像を原動画から復号する。上流が追記・変更されると `check` が拒否するため、上流の保存が止まった状態で新しい実行名を使う。既存の台帳は上書きしない。
- 実推論を行う場合に限り `adapter.py Q $run` または `adapter.py G $run` が [requery.py](../requery.py) のGPUロック、重み照合、実行、最終順位付けを呼ぶ。ここでの Q/G は再確認するモデルで、起点の R1 モデルとは別指定。登録時の `--methods I5-Q` などで片方にも限定できる。この検証ではいずれも実行していない。
