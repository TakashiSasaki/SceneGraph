# 実験018　実行中の工程と引き継ぎ

[計画と目的](../GOAL.md) ｜ [全工程](../../catalog/queue.tsv) ｜ [実行済みの追加分](completed.tsv) ｜ [検索結果の分析](RESULTS.md) ｜ [TPUの別試行](../019/RESULTS.md)

2027年1月1日8時05分（JST）。PCで工程482の直接生成が終わり、Qwenの候補再判定を実行中。ColabではT4の工程944を26枚と次の画像の22応答まで回収した。[区間記録](../021/continuations.tsv)を確認する。重複実行を防ぐため、`development-01` の保留は維持する。

## どこまで終わったか

- **691／1,854工程が確定、残り1,163工程**。実験016までに完了した472件と[追加分](completed.tsv)219件。Colabで引き継いだ実験021も同じ工程番号で集計し、実験019・020の動作確認は含めない。
- [工程1363〜1368の順序比較](RESULTS.md#工程1363から1368までの順序比較)はK2とK4の全1,738件の本文、検索結果、失敗の一致を確認した。同じ入力を2回使うので、正解率の分析では標本数を2倍にしない。
- 工程477は8動画915枚の全件でQwen・Gemmaの自由記述、直接生成、候補再判定を終了。実行器の経過時間は30時間27分51秒。前段が失敗して省略した3,800枠も記録されている。各条件の実要求数は[直接生成の時間表](pc-clips.tsv)と[再判定の集計](paired/refinement-counts.tsv)で確認する。
- [工程477の記録](records/pc-477/closed/)で試行15,415件とファイル42,566点を照合。過去のDINO検出8,235試行を含む。ZIPの取得と復元は[追試手順](README.md#pcの工程477と482の原本を復元する)を参照。
- [工程617](records/pc-ego-local-a1/)は局所比較用の入力準備を135.97秒で終了。候補集合3,660件、要求台帳7,320行、分割前の予定16,534呼び出し。これらは新規の推論回数に加えない。
- [実験019](../019/)の対話型TPUはv5eとv6eとも約1時間で打ち切った。バッチは既存の `sg019-tpu6-control-20261231-b1` 第1版の[照会履歴](../019/records/sg019-tpu6-control-20261231-b1/status.json)を確認する。CPU対照はTPUの実測に含めない。

## 分析者の入口

[箱の570枚の関係](paired/box-path-counts.tsv)は `selection=all` で直接生成とDINOを比較できる。Qwen、Gemma、DINOと座標規則（R2-geo）の順に `inside` が1本以上ある画像は0、13、373枚。R2-Dは検出のみで、座標規則は使わない。いずれも正解率とは異なる。[再判定の表](paired/box-refinement-counts.tsv)では `sealed` がそろうまでは共通の画像に限定し、先行の60枚に限る場合は `selection=K2` を使う。R3の候補は570枚にあり、R6でDINOの有無を両方とも呼べるのは71枚。空名や途中終了の影響を含めた比較でも母数を明記する。

箱の1動画を通して調べるときは、[全570枚の対応表](paired/box-direct.tsv)を使う。工程477の選択60枚と工程482の補完510枚を撮影時刻で接続した。動画内の各時点で物品が残るか、関係をたどれるかは別々に調べる。集計方法と限界は[箱の直接生成](RESULTS.md#箱の動画570枚での直接生成)を参照。

直接生成の成功数は[検査後のグラフ集計](paired/direct-graph-counts.tsv)と併読する。工程477の915枚で、関係が1本以上残るのはQwenが1枚、Gemmaが307枚。これは構造検査を通った画像数で、正答数ではない。工程482の途中経過は[画像別の表](paired/direct-graphs.tsv)で確認できる。未処理の画像は失敗に数えない。

全景と局所の入力比較は[工程610・613・618の準備表](paired/local-plans.tsv)を参照。箱の60枚はEgoVizのR4に重なる。全景を再び使う組、前段の失敗で候補集合を作れなかった画像、候補が空だった画像は[分析の注意点](RESULTS.md#全景と局所の比較で分母をどう決めるか)のとおり区別する。

検索の検証は[80問の比較](paired/ego-r6-queries.tsv)から始める。`change_item=gained` の各14問で `change_parent=gained` はQwenが3問、Gemmaが1問。逆に `change_parent=lost` はQwenが7問、Gemmaが5問。候補の消失と親だけの消失を区別する。[順位計算の検証記録](records/sg018-rank-ego-20261231-a1/verified.json) と[結果の読み方](RESULTS.md#工程478から481までの検索と収納先の比較)を参照。

[画像別のR6の変化](paired/refinement-r6.tsv)で、物品候補の追加と、既存の関係の維持・消失を分けて確認する。Qwenでは両方で正常な199枚において、消えた783件のうち769件は両端の物品が残っている。[集計と読み方](RESULTS.md#工程477のqwen再判定全915枚)を参照。

1. [EgoViz全80問の比較](paired/ego-direct.tsv)を `association=features` で絞る。DINOだけに候補の出た22問、Gemmaだけの11問、両方に候補があった34問を分ける。両方とも候補なしは13問。もう一つの対応付け方法も同じ質問を使う。
2. [検索元への索引](paired/k2-search.tsv)で候補の順位・時刻・経路を追う。片方だけが候補を返し、その方式が場所を確定した12問を最初の人手確認候補にできる。実際の正否は元画像や物品の時系列で確認する。
3. [DINOを併用した場合の候補の違い](RESULTS.md#再判定でdinoを組み合わせると入力は変わるか)に注意。Qwenの候補を加えてもR3とR4の両方に候補のある565枚中561枚は同じ入力になる。R6でDINOだけを追加する比較は、両方の直接生成が有効な201枚を対応させる。915枚全体での取りこぼしも別に集計する。
4. [追試手順](README.md)で、保存済みの応答、候補、検索結果までをGitのファイルから照合する。画像からの再推論は別途、動画・モデル・環境を復元して行う。生成上限・形式不備・候補なし・上流の失敗を混同しない。

5. QwenとGemmaを条件をそろえて比較するには[R6の共通192枚](paired/refinement-common.tsv)を参照。採用枚数の動画ごとの偏りと、前段の失敗も報告する。[形式不備](paired/refinement-invalid.tsv)は空欄ラベルとIDの重複を区別した。

## 工程482の再開前に確認するもの

箱の動画570枚のうち、先行のK2と重ならない510枚が対象。先行の60枚は[工程477の最初の動画](pc-clips.tsv)と照合済み。次の読み取り専用コマンドで実行状態を確かめる。最初のコマンドはGitだけのコピーで動作し、残りは実行元のPCの記録を使う。

```powershell
python -B -X utf8 experiments/018/verify.py
Get-Content .local/scenegraph-jobs/sg018-pc-482/events.jsonl -Tail 3
Get-Content .local/scenegraph-jobs/sg018-pc-482/000-b5c4403c1c.log -Tail 3
Get-Content experiments/016/runs/box-gap-v1/gpu.jsonl -Tail 1
Get-Content experiments/016/runs/box-gap-v1/attempts.jsonl -Tail 1
Get-Content experiments/016/runs/box-gap-v1/summary.json
```

キューの内容は `016/complement.py box-gap-v1 Q G verifyQ verifyG` の1件。最後に `done`、終了コード0、`drained`、`first_open` が `null` であることを確認する。処理中の推論を改めて起動しない。途中記録を両モデルそれぞれ510枚まで保存した上で `python -B -X utf8 experiments/018/pc_archive.py --number 482 --capture --offline` を使い、元の `016-inventory.zip` と最終の記録を照合する。

工程482の[保存区間](records/pc-482/)と[直接生成の反復集計](paired/box-gap-edge-repetition-counts.tsv)で最新の分母を確認する。先頭200枚では直接生成の197件で自己参照の反復が生じ、生成上限に達した。応答本文が5種類に集中したため[内訳と追試方法](RESULTS.md#工程482の先頭200枚で反復の集中を確認する)を参照。生成中に設定は変更しない。

## クラウドでの再開順

T4を優先し、L4・A100も許容する。再開前に[継続表](../021/continuations.tsv)で、該当工程の最終行とそのZIPのハッシュを確認する。同じ工程を複数のGPUで重ねて走らせない。

|工程|最後に検査した区間|次の作業|
|---|---|---|
|1363 Qwen|[Colab g1](records/sg021-tum-q-20270101-g1/)で89/89枚。検証と検索も終了。|再実行は不要。照合は `stage_repeat.py 938 1363` と `stage_assess.py 1363` で行う。|
|944 Gemma|[Kaggle a4](records/sg018-stage-tum-20261231-a4/)の23枚と24枚目の6応答を引き継いだ。|実行中のジョブを先に確認し、[区間別の記録](../021/continuations.tsv)で944の最終行を選ぶ。枚数が同じでも応答数が増えるので、最新の実行IDを `--prior` に指定する。完了後は945の検証と946〜949の検索を確認する。|
|1076 Gemma|[Kaggle EgoViz](records/sg018-stage-ego-20261230-a2/)、26/82枚|同じ動画の別区分との取り違えを防ぐため、番号とアーカイブ名を照合する。|

[GPUの実測時間](../021/timing.tsv)のうち最短の区間では、2基中1基で6応答を追加した。PCとの重なりは[時間表](parallel.tsv)で確認できる。Colabはその表の推定倍率に含まない。

## 以前の区間

23時46分（JST）に同じT4で `sg021-tum-q-20261231-c2` を開始した。先行するc1は[入力準備での失敗](../021/failures/sg021-tum-q-20261231-c1/)で、新しい推論はない。c2の引き継ぎ元はb1の23枚。

12月31日23時43分（JST）。工程1363は[23/89枚まで回収・検証済み](records/sg021-tum-q-20261231-b1/)。同じColabのT4へ実行ID `sg021-tum-q-20261231-c1` で残り66枚を渡した。ここから先は前回の出力を含む。検証記録を確認するまで完了件数に含めない。

2026年12月31日22時58分（JST）から、[実験021](../021/)で1363の続きをColabのT4に割り当てた。専用VMのIDは `sg021-tum-q-20261231-a1`、実行IDは `sg021-tum-q-20261231-b1`。下記はKaggle側で確定した区間の記録。再開時は[区間別の実測](stage-times.tsv)と実行中のジョブを先に確認する。

工程478〜481は477の全件版を使うCPUの検索と順位検証。[入力の事前確認](records/sg018-ego-inputs-20261230-a1/result.json)の索引SHA-256は `6e7ea2b0cdfc1bde3cc9ae479d33fb0bf865043d45c739fe9b7dd6237674a603`。[実行内容](rank_ego.py)と[結果の照合](rank_check.py)を参照。

Kaggle GPUの段階認識は[TUMのa3](records/sg018-stage-tum-20261231-a3/result.json)の944が23/89枚、1363が12/89枚、[EgoViz](records/sg018-stage-ego-20261230-a2/result.json)の1076が26/82枚。元の実行IDとアーカイブのハッシュを照合して残りを引き継ぐ。938、1070、1531は完了済み。
