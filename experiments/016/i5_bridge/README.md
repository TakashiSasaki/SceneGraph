# 実験016　日本語の質問からI5の再確認コマを決める

[前回監査の条件表](../coverage_plan/reports/progress-01/ledger.tsv)でI5の起点未接続とした開発12行を調べた。[作業表](../coverage_plan/next.tsv)ではC03に当たる。TUMの既存6動画に各10問を適用し、**8行で縮小試験の近傍コマを固定できた。全K2の条件を満たす行は0/12**。これまでの認識結果が1動画につき1枚のため、時系列での最終目視を確定できない。GPUの回答は0件で、独立実写・現物の所在は評価していない。

## 起点と質問の内訳

[起点別](reports/pilot-v1/arms.tsv)・[720通りの内訳](reports/pilot-v1/questions.tsv)・[集計](reports/pilot-v1/summary.json)を保存した。

| 起点 | 出力なし | 上流失敗 | 縮小で根拠なし | 縮小で範囲確定 |
|---|---:|---:|---:|---:|
| R1 Q-one | 0 | 30 | 25 | 5 |
| R1 G-one | 0 | 20 | 39 | 1 |
| R1 Q-staged、G-staged | 120 | 0 | 0 | 0 |
| R3 D-Q | 0 | 0 | 50 | 10 |
| R3 D-G | 0 | 0 | 48 | 12 |
| R4 Q+D-Q | 0 | 30 | 24 | 6 |
| R4 G+D-G | 0 | 20 | 32 | 8 |
| R5 Q-D-Q、G-D-G | 120 | 0 | 0 | 0 |
| R6 Q+G | 0 | 40 | 16 | 4 |
| R6 Q+G+D | 0 | 40 | 15 | 5 |
| 合計 | 240 | 180 | 249 | 51 |

- 単位は起点×動画×質問。上流の1コマが失敗すると同じ動画の10問に影響する。51通りは15問で、質問の正答数には使えない。
- 65件の起点候補から、重なる前後3秒を統合した。原動画の異なる1,086コマを再復号し、PTS・時間単位・時刻・解像度・RGBのSHA-256を照合した。6本の各抽出範囲は181コマ。
- [質問ごとに入力が一致する起点](batches.tsv)では、画像、質問、モデル、設定を含む要求の全列を比較した。条件別の論理要求18,462件のうち、異なる要求は5,430件。`first_in_design` は固定した列挙順の先頭で、優劣は意味しない。今回の入力が同じでも別の動画や全K2では範囲が変わり得る。起点ごとの独立計測では結果や所要時間を流用しない。
- 具体例として `freiburg1_desk-q03`「箱を最後に見た場所」は、K2予定89枚のうち1枚だけが入力された。Q-oneほか計7起点で10秒に候補があり、7〜13秒のコマ番号210〜390を選んだ。候補が見つかった事実だけで箱や最後の場所を断定しない。
- [既存方式の再生対照](reports/pilot-v1/control.json)は別のEgoViz動画に対する「箱を最後に見た場所」。既存の `box-requery-v2` のR2-lowを全K2の60枚から再構築し、3根拠・150コマを含む計画全体が一致した。R2-geoは3根拠・156コマ。どちらも上の12行から除外した。

## 既存実装との接続

[plan.py](plan.py)は[既存の予測検証](../local_compare/records.py)と[R6の比較](../local_compare/paired.py)を使い、入力画像、採用試行、モデル応答、予測表、R3・R4・R6の候補IDを照合する。R6は同じ候補群を両モデルが判断できた場合の和集合とした。両者の読みと辺を保存し、属性の競合時は名称を元の候補に戻し、その他の文字・色を空欄、種別をitemとして扱う。複数の親を無理に一つに選ばない。これは今回定めた比較規則である。

[登録済みの質問](../queries/tum.jsonl)だけを使う。[find_history.py](../find_history.py)で質問の種類を照合し、検索には[従来の履歴索引](../history.py)と[検索処理](../bridge.py)を使った。期限内だけのK2再選定、上位3件の直接根拠、前後3秒と締切による切断、原動画復号、モデル入力、試行台帳・最終順位は[requery.py](../requery.py)を呼ぶ。VLMに過去の順位・他モデルの説明や正解を渡さない。

[起点](reports/pilot-v1/sources.jsonl)は元の要求と応答参照、欠落コマ、R6の判断を保持する。[検索結果と近傍](reports/pilot-v1/windows.jsonl)の `source` で起点を参照し、`frame_ids` を[原動画の照合表](reports/pilot-v1/frames.jsonl)で引ける。[未実行要求](reports/pilot-v1/requests.jsonl.gz)は各論理要求に起点、質問、モデル、コマ、要求ハッシュを記録した。`state=not_run` はこの表を作成した時点の状態である。

## CPUの確認

リポジトリのルートから実行する。`check` は保存版のみ、`replay` は実際の動画、応答原本、索引、リクエストを再構築して全ファイルをバイト比較する。新しい版を作る場合は `survey.py create 未使用の英数字名` とする。

```powershell
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/i5_bridge/survey.py check pilot-v1
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/i5_bridge/survey.py replay pilot-v1
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/i5_bridge/batches.py
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/i5_bridge/test_i5.py --live
```

CPUテスト6件で縮小試験の明示、起点不足、不正な時刻、R6の相反する親、同一質問の重複拒否、実画像と保存台帳の照合、改変検知などを確認した。`--live` を省くと保存データで確認できる4件のみを実行する。

## 追加の起動

[run.py](run.py)は新しい台帳をこのフォルダーの `.local/runs/` に限って作る。`prepare` はCPUで計画を作り、`--dry-run` を外すと質問とI4を記録し、全対象コマを復号してI5の未実行依頼を登録する。既存名は拒否する。

```powershell
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/i5_bridge/run.py prepare example-v1 tum-pilot-v1 freiburg1_desk Q-one --question "箱を最後に見た場所" --pilot --dry-run
```

同じ例では `i5-tum-q03-v1` の準備を完了した。Qwen、Gemma各181件が対象。次のコマンドのうち `Q` と `G` のみがモデルを起動する。別プロセスとして順に使い、最初の数件で止めるときは `--budget 5` を付ける。`check` は上流の不変性・期限・対象コマと要求集合を照合する。

```powershell
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/i5_bridge/run.py check i5-tum-q03-v1
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/i5_bridge/run.py Q i5-tum-q03-v1
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/i5_bridge/run.py G i5-tum-q03-v1
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/i5_bridge/run.py status i5-tum-q03-v1
```

- `--pilot` は欠けたK2を明示して縮小試験を許す。失敗や部分的な両モデルの出力を有効な根拠にしない。元のK2が欠けた場合は再確認が終わっても最終状態を `incomplete` とする。根拠がなければ0要求を保持し、画像全体への別検索には進まない。
- 12条件を本来の形で比べるには、同じ動画のK2全コマを揃えて新しい実行名で `--pilot` を外す。R1段階別とR5は[段階別の記録](../STAGED.md)をまずTUMまたはEgoVizで用意する。実コマでの接続は未検証。既定は全景で、段階別R1とR5だけ `--view local` も選べる。`--through-ms` を指定した場合はその期限で選び直したK2が必要になる。
- R2の単独方式は[従来のCLI](../REQUERY.md)で実行する。既存の別試験の順位や回答を上書きしない。

## 2026年12月26日の追記

冒頭の0件は起点を登録した時点の値。以後、[机の動画の1問で362要求](../../../reproduce/inventory/requery/desk/RESULTS.md)を処理した。両方が13秒のコマを返したが、そこでの候補枠は重ならない。全 K2 が必要な条件は依然として未達。
