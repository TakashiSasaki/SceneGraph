# 分析担当者への引き継ぎ

**[実験022　処理速度の比較](../022/RESULTS.md)**　写真全体からの生成16件と物体ペアの判定128件を分けた。[要求ごとの対応表](../022/records/sg022-fixed-20270101-a3/pairs.tsv)の `mode` が `direct` と `serial` の行を使う。`warmup` は除外する。写真の重複は `image`、出力変化は [変化した項目](../022/records/sg022-fixed-20270101-a3/direct-fields.tsv) を参照。[実験021](../021/README.md)のColab継続分は工程018と同じ母数に含む。

**[実験019　TPUの割り当てとGemma 4の画像推論](../019/)**　CPUとTPUの実機および開始待ちの確認用。登録済みの1,854工程と区別する。[入力・判定方法](../019/README.md)と[各出力の採点と生成時間](../019/predictions.tsv)を参照。BF16版の試行であり、018のGGUF量子化版とは条件が異なる。

**[実験018　PCとKaggleで追加した実験](../018/)**　12月30日に並列実行を開始。原表の472工程を基準にして、[完了した追加分](../018/completed.tsv)だけを加算する。以下の一時停止時点の記述は当時の記録。実行順序と工程番号順は異なる。

- 同じ画像に対する検出の安定性は [収録・フレーム・質問別の表](../018/paired/) と [比較手順](../018/RESULTS.md) から確認する。K2とK4は同じ画像で、処理順と計算環境も異なる。順序やGPUだけの効果に分けられない。
- [検索の再計算](../018/replay_search.py)では、14本の140問を条件ごとに繰り返す。候補数や時刻の一致は正解率と区別する。検索結果の引用には `frame_mix/reports/収録名/D/` の回答・出典と質問時刻を残す。対照の箱60枚はEgoVizに含まれ、別の独立標本に数えない。
- Qwen・Gemma・DINOで候補、時刻、収納経路の違いを比較するには、[K2の質問別一覧](../018/paired/k2-search.tsv)で同じ `dataset`・`clip`・`query_id`・`association` の行を取り出す。比較対象の全方式がそろう質問に限定する。未実施の組み合わせは欠測で、候補0件の行と区別する。`source` に元の回答と出典、`save_job` と `replay_job` にその保存・再計算の工程を記録した。
- [段階認識の計測](../018/stage-times.tsv)では継続実行の前後で同じ試行を足さない。`new_` 列だけが新規分。`new_at_limit`、`new_context_limit`、`new_prompt_overflow` はそれぞれ生成上限、入力と生成の総長制限、入力長だけでの超過。実際の生応答と原因を探す場合は[実例](../018/RESULTS.md)から工程番号と該当のZIPを確認する。
- [PCとKaggleの時間の重なり](../018/parallel.tsv)では同時に動いた仕事量をPCの処理時間へ換算した。倍率の前提は[再計算手順](../018/README.md)にある。実際に両機で同じ全工程を測った値ではない。
- DINOで検索候補を補えるかは[質問別の重なり](../018/paired/k2-overlap.tsv)で `dino_only` と `vlm_only` を調べる。動画と設問の繰り返しに注意する。両方に候補がある場合も対象物が一致するかは別途確認し、上位の収納先と証拠の時刻まで照合する。
- 段階認識で時間が延びる原因は[同じ画像での要求数と生成時間](../018/paired/staged-frames.tsv)で追う。両モデルの全景・局所が確定した画像を使い、上限到達の頻度、占有時間、末尾の反復を切り分ける。入力長の制約は `context-工程番号.json` も見る。
- [箱60枚での2回の比較](../018/RESULTS.md) は再現性の対照。PCの直接生成では、空の配列を返した正常応答、生成上限、ラベル空欄による無効化を区別する。 `pc-clips.tsv` の `R1_blank_label`、`R1_duplicate_id`、`R1_unknown_kind` は同じエラー文に含まれ得る原因別の件数で、1件に複数の原因があり得る。
- 計算費用の比較には [PCの収録別の生成・GPU記録](../018/pc-clips.tsv) と [Kaggleの検出時間](../018/throughput.tsv) を使う。R0とR1の同一画像、全景と局所、並行処理中の経過時間を単純に合算しない。DGX Sparkの[所要時間](../018/forecast/)は実機での測定前の試算。

**[実験017　Kaggleでの後続実験](../017/README.md)**　保存グラフの再採点、静止画8枚の再推論、同じ入力に対する2モデルの処理速度、TUMの検索を扱う。PC側の第472工程までを固定し、Kaggleの結果を別に記録する。開発画像の再推論は独立評価の母数に加えない。

**2026-12-30 05:07:07 JST　PCの実験を一旦終了**　[共通リスト](../../catalog/queue.md)の第472工程が終了し、次の第473工程の開始前に停止した。残り1,382工程は保留。[TUMの最終記録](../../reproduce/inventory/direct-replies/tum/closed/README.md)を含め、保存済みの資料を対象に分析を進める。以前のゴール文や未実施の条件を理由に推論を再開しない。

**保存済みの結果で分析を始められる。** 目的は、静止画または連続撮影した写真・映像から日本語で探し物をし、その時点の収納経路と根拠画像に戻れること。ロボット制御とリアルタイム応答は評価しない。本人が候補を見て探す場合と、システムが所在を断定する場合を分ける。

## 最初の10分で読む資料

|必要なもの|まず開く場所|そこから分かること|
|---|---|---|
|自分の担当と仮説|[分析計画](PLAN.md)|比較相手、反例、母数、報告の形。新しい推論の実行は不要|
|実験の流れ|[001〜016の目的と観測](EXPERIMENTS.md)|初期の検出・関係から8場面の収納、動画検索、TUMまで。番号と方式の対応|
|保存した入力と応答を検算|[試行原本の一覧](artifacts.tsv)・[抽出ツール](archive_outputs.py)|公開ZIPの299設定。約149 kBの小さな例で[1件を取り出す](RECORDS.md#小さいzipで試す)|
|研究での利用可否|[追試の記録と欠測](RECORDS.md)|設定・時間・結果の照合範囲、再計算と再推論の違い。未完・中断・未計時の扱い|
|問いから原表を引く|[目標](../../catalog/targets.md) → [問いと分母](../../catalog/basis.tsv) → [原典行](../../catalog/observations.tsv)|問いIDから抽出コマンド、判定根拠、原文の行、固定コミットを確認|
|同じ標本を使った比較|[画像](../../catalog/images.md)・[関係の向き](../../catalog/graphs.md)・[重複](../../catalog/cohorts.md)・[再利用](../../catalog/inferences.md)|同じ写真で得た差と別々の画像での結果、追加で必要だった推論の数|
|保存資料の取得|[軽量の手順](../../reproduce/MINIMAL.md)・[配布ZIP](../../reproduce/ARCHIVES.md)・[全ファイルの検算](../../catalog/METHOD.md)|必要な資料だけで再採点し、生応答や画像が必要な例だけ復元できる|

## 先に押さえる三つの比較

- **物体と関係**　[独立60枚](../015/replication/INDEPENDENT.md)でQwenにDINOを足すと、指定した両物体の検出は52→57枚、方向も正しい関係は14→14枚。どこで差が失われたか。
- **候補と案内**　[収納の実写16問](../016/still_storage/search/README.md)では対象を上位3件に含めても、親まで合うとは限らない。候補を人が見て探せるか、誤った箱を案内するか。
- **出力と正しさ**　[実写連続撮影の再判定](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)は反復や欠落を減らすかを調べる資料。物品名や収納先の正誤には独立した根拠が必要。

## 最小限の操作

Python 3.12を使い、リポジトリのルートで実行。ここではGitに含まれる表を読むだけで、GPU、外部API、追加モデルを使わない。大きな応答をまとめて読む前に、問いを1つ選んで必要な行を抽出する。

```powershell
git rev-parse HEAD
python -B -X utf8 -S experiments/analysis/guide.py
python -B -X utf8 -S experiments/analysis/guide.py --topic storage
python -B -X utf8 -S experiments/analysis/guide.py --study test
python -B -X utf8 catalog/query.py --guide add
python -B -X utf8 catalog/query.py --example add --limit 4
python -B -X utf8 catalog/query.py --example tum-verified-qwen-cut --limit 3
python -B -X utf8 -S experiments/analysis/audit.py
```

[テーマ表](topics.tsv)では基準版の214項目を10テーマにひとつずつ割り当てた。問いはテーマ間で共有できる。[検索画面](../../catalog/index.html)は保存してブラウザーで開く。情報源の版は `git rev-parse HEAD`、`catalog/observations.tsv` の `url`、[設定ごとの公開版](../../catalog/versions.md)を記録する。

## 判断を保留する範囲

- 開発で何度も使った写真は独立した検証例に足さない。選定した関係1件の回収から全辺の適合率を推定しない。未注釈と誤りを分ける。
- 画像から物体を拾ったこと、向きの正しい辺を得たこと、設問の正しい収納経路、最後の時刻まで合うことは異なる。処理が成功していても空のことがある。
- [当初の実用目標](../ROADMAP.md)に対する独立実写の検証、未使用240問と独立審査は不足している。合成の240問や既知の開発例は代わりにならない。
- 第473〜476工程の順序対照と順位検証、第477工程以降のEgoVizなどが計画表に残る。これらを未達の性能や処理失敗として数えない。追加実験は分析後に必要性を判断する。
