# 実験018　実行中の工程と引き継ぎ

[計画と目的](../GOAL.md) ｜ [全工程](../../catalog/queue.tsv) ｜ [実行済みの追加分](completed.tsv) ｜ [検索結果の分析](RESULTS.md) ｜ [TPUの別試行](../019/RESULTS.md)

2026年12月31日15時45分（JST）の記録。PCの工程477はQwenの再判定915枚を終えてGemmaを実行中。KaggleにはTPUバッチ1件を申請済み。後続のジョブの起動や定期監視は予約していない。

## どこまで終わったか

- **679／1,854工程が確定、残り1,175工程**。実験016までの原表で完了済み472件と、実験017・018の[追加分](completed.tsv)207件の合計。工程1102は登録内容の照合。工程477と段階認識の途中結果は残りに含む。実験019は別集計。
- 工程477のEgoViz 8動画・915枚で、QwenとGemmaの自由記述と直接生成が終了。[4系列、合計3,660件の応答記録](records/pc-477/)を保存。生成上限や無効な応答も記録している。各モデルの起動回数・所要時間は[収録別の時間表](pc-clips.tsv)にある。
- DINOの検出結果と両モデルの直接生成結果から[再判定できる入力](records/pc-477/refinement/inputs.tsv)と[統合後の候補](records/pc-477/refinement/merged.tsv)を全件分復元。再判定の出力は一部だけが確定した。公開区間より後の応答はPCの実行台帳に順次追加される。
- [実験019](../019/)の対話型TPUはv5eとv6eとも約1時間で打ち切った。バッチ版は既存の `sg019-tpu6-control-20261231-b1` の同じバージョンを照会する。[最終確認状態](../019/records/sg019-tpu6-control-20261231-b1/status.json)を参照。CPUの10枚と2枚の結果はTPUの実測に含めない。

**公開した途中記録**　[各条件の件数](paired/refinement-counts.tsv)の `frames` に保存済みの範囲を示した。Qwenの再判定は15:18:22 JSTまでの全915枚。モデルへの要求1,861件のうち正常1,852件、打ち切り9件。Gemmaは同日15:18から再判定を実行中。各モデルで同じ通し番号の画像を使用する。途中で集計した値には動画ごとの偏りがある。正常終了は形式の確認で、内容の正しさは別途検証する。

## 分析者の入口

[画像別のR6の変化](paired/refinement-r6.tsv)で、物品候補の追加と、既存の関係の維持・消失を分けて確認する。Qwenでは両方で正常な199枚において、消えた783件のうち769件は両端の物品が残っている。[集計と読み方](RESULTS.md#工程477のqwen再判定全915枚)を参照。

1. [EgoViz全80問の比較](paired/ego-direct.tsv)を `association=features` で絞る。DINOだけに候補の出た22問、Gemmaだけの11問、両方に候補があった34問を分ける。両方とも候補なしは13問。もう一つの対応付け方法も同じ質問を使う。
2. [検索元への索引](paired/k2-search.tsv)で候補の順位・時刻・経路を追う。片方だけが候補を返し、その方式が場所を確定した12問を最初の人手確認候補にできる。実際の正否は元画像や物品の時系列で確認する。
3. [DINOを併用した場合の候補の違い](RESULTS.md#再判定でdinoを組み合わせると入力は変わるか)に注意。Qwenの候補を加えてもR3とR4の両方に候補のある565枚中561枚は同じ入力になる。R6でDINOだけを追加する比較は、両方の直接生成が有効な201枚を対応させる。915枚全体での取りこぼしも別に集計する。
4. [追試手順](README.md)で、保存済みの応答、候補、検索結果までをGitのファイルから照合する。画像からの再推論は別途、動画・モデル・環境を復元して行う。生成上限・形式不備・候補なし・上流の失敗を混同しない。

## PCの作業を再開する前に

リポジトリのルートで、次の読み取り専用の確認をする。先頭のコマンドはPython 3.12の標準ライブラリで実行できる。残りは実行元PCのローカル記録を参照する。

```powershell
python -B -X utf8 experiments/018/verify.py
Get-Content .local/018/sg018-pc-477.txt
Get-Content .local/scenegraph-jobs/sg018-pc-477/events.jsonl -Tail 3
Get-Content .local/scenegraph-jobs/sg018-pc-477/000-885271d63b.log -Tail 3
Get-Content experiments/016/runs/ego-k2-v1/gpu.jsonl -Tail 1
Get-Content experiments/016/runs/ego-k2-v1/attempts.jsonl -Tail 1
Get-Content experiments/016/runs/ego-k2-v1/summary.json
```

キューには `ego ego-k2-v1 all Q G verifyQ verifyG` の1件だけがある。Qwenの再判定からGemmaの再判定へ自動で移り、終了後に工程482を起動する設定はない。実行中のモデルはGPUの `stage`、試行ID、ログの更新で確認する。`first_open` は未処理項目の一つで、実際の実行順序とは異なる場合がある。別の一括キュー `development-01` は保留中。重複を防ぐため、その保留は維持する。

## 477が終了した後の作業

1. 実行器に `done`、終了コード0、`drained` があり、`summary.json` の `first_open` が `null` であることを確認。エラーや中断があれば記録を保全し、先に原因を調べる。
2. 初回だけ実行元で以下を実行する。元のDINOアーカイブ `.local/evidence/k2-detector-ego.zip` を使用する。ZIPと台帳に秘密情報が含まれないかも検査する。

```powershell
python -B -X utf8 experiments/018/pc_archive.py --capture --offline
python -B -X utf8 experiments/018/refine_checkpoint.py --detector .local/evidence/k2-detector-ego.zip --final .local/018/pc-477/ego-k2-v1-vlm.zip
python -B -X utf8 experiments/018/verify.py --write
```

3. 検証に通った `ego-k2-v1-vlm.zip` をGitHubのリリース `evidence-018-pc-477` に置き、[検証器](pc_archive.py)と受領記録で取得・復元を確認する。ここまでの公開済み途中記録も保存する。
4. 工程478〜481はその全件版を使うCPUの検索と順位検証。[事前検査の結果](records/sg018-ego-inputs-20261230-a1/result.json)の入力索引SHA-256は `6e7ea2b0cdfc1bde3cc9ae479d33fb0bf865043d45c739fe9b7dd6237674a603`。[実行内容](rank_ego.py)と[結果の照合](rank_check.py)を参照。
5. 後続のPC候補はGPUで482の `box-gap-v1`、CPUで617の局所処理用入力の準備。Kaggle GPUの段階認識は[TUMのa3](records/sg018-stage-tum-20261231-a3/result.json)の944が23/89枚、1363が12/89枚、[EgoViz](records/sg018-stage-ego-20261230-a2/result.json)の1076が26/82枚。元の実行IDとアーカイブのハッシュを照合して残りを引き継ぐ。938、1070、1531は完了済み。
