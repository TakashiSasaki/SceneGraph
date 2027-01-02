# 実験018　PCとKaggleの並列実行

段階認識の途中結果を引き継いだ[Colabでの実行](../021/)も同じ台帳で集計する。KaggleとPCの並行時間の表は従来どおりKaggle分だけを対象にする。

2026年12月31日以降、新規の段階認識とDINOのGPU選択ではT4を優先し、L4とA100も使える。準備用 `prepare.py` は該当する処理の `--shape` を省略すると `NvidiaTeslaT4`、CPU作業は `None` を使う。実機と要求が異なる場合は記録する。既存のL4限定の速度比較と過去の再現用コードは当時の機種指定を維持する。

[実測した機器と所要時間](RESULTS.md) ｜ [DINO実行時間の集計表](throughput.tsv) ｜ [PCとKaggleが並行した時間と推定処理量](parallel.tsv)

[実験017の区切り](../017/) ｜ [追加工程の一覧](completed.tsv) ｜ [各試行の入力・出力・時間](records/) ｜ [所要時間とDGX Sparkの試算](forecast/) ｜ [開発動画と出典](../016/MATERIALS.md) ｜ [全1,854工程の原表](../../catalog/queue.tsv)

## 残りの工程を調べる

```sh
python -B -S -X utf8 experiments/018/remaining.py
python -B -S -X utf8 experiments/018/remaining.py --list
python -B -S -X utf8 experiments/018/remaining.py --json
```

[原表](../../catalog/queue.tsv)の先頭472工程と[追加分](completed.tsv)を工程番号とコマンドで突き合わせる。標準ライブラリだけで使える。`--list` は実行中を含む未確定の一覧で、実行キューには使わない。再開前には[引き継ぎ](HANDOFF.md)、稼働中のジョブ、保存済みの区間を確認する。証拠の内容まで照合する場合は `verify.py` を実行する。

- `inference` は画像の推論を含み得る工程。R5の `stage_v2.py verify` はモデルで再判定する。一方、段階方式・併用方式の `run_stage.py verify` と `run_mix.py verify` は記録の照合に入る。上流の失敗や候補の有無によって実際の推論回数は変わる。
- `frame_slots` は直接生成・段階認識・併用の3種類だけを対象に、モデル、収録、区分ごとに入力枚数を数えたもの。同じ画像の重複を含む。段階認識では[区間別の台帳](stage-times.tsv)から全景と局所の両方が確定した枚数を引く。`saved_pairs_in_open_jobs` がその内訳。途中の画像や未公開の進捗は差し引かない。画像単位の失敗も記録が揃えば処理済みになる。
- 工程の割合から所要時間や検索の正解率は推定できない。たとえば1工程に数千回の生成を含む処理も、保存結果の照合だけで終わる処理もある。

## 公開ZIPを1件だけ取り直して検証する

[release_check.py](release_check.py) は今回取得するファイルだけを一時フォルダーに置き、サイズ、SHA-256、個々の要求と回答、グラフ、時刻と台帳を検証する。手元にある同じ名前のZIPは変更しない。PCでの全景・局所比較と、ColabやKaggleの段階処理に対応。下の2件は公開原本で検証済み。

```sh
python -B -S -X utf8 experiments/018/release_check.py 610 --reserve-mib 256
python -B -S -X utf8 experiments/018/release_check.py 944 --run sg021-tum-g-20270101-l2 --reserve-mib 256
```

検証完了後は今回の一時ファイルだけが消える。ZIPを残したい場合や再生成したJPEGまで調べる場合は従来の `local_archive.py`、`stage_archive.py` を使う。ダウンロード用の領域は圧縮後のサイズとファイルの割当用4 KiBで見積もる。`--reserve-mib` は他の処理のために残したい空き容量の指定で、上の例では256 MiBを指定した。

## 同じ質問を方式別に調べる

箱の動画の全フレームは [box-direct.tsv](paired/box-direct.tsv) を時刻順に確認する。QwenとGemmaで `outcome` が `ok` の場合に `nodes`、`kept`、`self_edges` を掲載する。順に物体数、検査後に残った関係数、提案された自己参照数。`-` は未評価で、実際に確認した0件と分けて扱う。Git上では `python -B -S -X utf8 experiments/018/box_direct.py` で集計と対応を再計算できる。実験016のPNG一式とPillowがある環境では `-S` を外し、末尾に `--images` を付けると全入力のファイル内容とRGB画素の双方を照合できる。

最初に[EgoViz全80問の3方式比較](paired/ego-direct.tsv)を開き、`association` を `features` または `independent` に限定する。2設定で扱う質問は同じ。`D` はDINOのR2-D、`Q` と `G` は直接生成のR1-QとR1-G。各方式の候補数・回答状態・最上位の時刻・注意点を横に並べた。`returned_by` は候補を返した方式、`confirmed_by` は確定と判断した方式を示す。該当なしは `-`。`DG_top_time_equal` は両方に候補がある場合だけ時刻の一致を1、不一致を0で示す。時刻が同じでも同じ物品かどうかは別に調べる。[方式別集計](paired/ego-direct-totals.tsv)と[読み方](RESULTS.md#egovizの80問で方式によって候補が変わるか)も参照。

[K2の質問別一覧](paired/k2-search.tsv)に、保存と再計算の両方が完了した回答をまとめた。`python -B -X utf8 experiments/018/search_index.py` で元の回答、質問時刻、候補がある質問の件数を再照合できる。未完了の方式は行を作らない。

[DINOとの重なり](paired/k2-overlap.tsv) は同じ動画・対応付け方式・質問文・質問時刻で、R2-Dと各方式に候補が出たかを比較する。`both` は両方、`dino_only` はDINOだけ、`vlm_only` は比較するVLMだけ、`neither` はどちらにも候補がなかった件数。`either` は少なくとも一方が返した件数。候補の同一性や併用時の正解率は測っていない。

- `dataset`、`clip`、`query_id`、`association` が同じ行で `arm` を比較する。比較したい方式が全てある質問に絞る。観測の対応付けに特徴を使う `features` と、各フレームを独立に見る `independent` は同じ質問を使う。
- `candidates` は候補の数。`state` は検索プログラムによる判定で、`confirmed` でも人手で正解を確認したとは限らない。`unknown` の回答にも候補がある。`top_last_seen_ms` は1位候補の最後の観測時刻。`top_path_depth` は同じ候補の上位の収納先の数。0は候補があり経路が空、ハイフンは候補がないことを表す。
- `source` から順位、根拠、位置、経路をたどれる。DINOは回答ファイル中で `arm`・`method=K2`・`mode` を選び、直接生成と段階認識は `K2/features` または `K2/independent` を選ぶ。いずれも `query_id` で照合する。`save_job` と `replay_job` は追補台帳の工程番号。K2以外の標本の採り方を比べるときは元ファイルを使う。

### 同一画像でモデル別の所要時間を比較する

[段階認識の時間表](stage-times.tsv)の `new_calls` は、区間内の新しい試行の延べ数。タイムアウトなどで `failed` と記録された試行を `new_failed`、その所要秒数を `new_failed_s` に示す。これらの時間は `new_request_s` に含まれる。HTTPエラー応答や生成上限は別の列に記録する。`new_retries` は試行番号が2以上の件数であり、正常・打ち切りなどの結果区分と重複する。実要求の件数に足さない。複数区間にまたがる再試行も先行記録を含む全台帳で番号と入力ハッシュの一致を確認してから、その区間の分だけを計上する。

[画像ごとの応答数と時間](paired/staged-frames.tsv) と [区分別の平均・中央値](paired/staged-timing.tsv) は、段階認識でQwenとGemmaが同じ画像をどこまで処理できたかを比較する。両モデルの全景・局所が確定し、フレームID、画像ハッシュ、動画、時刻が一致した画像だけを含める。判定に失敗しても両方の結果が確定していれば含める。処理順の先頭に偏る途中結果は、全画像の代表とは限らない。

`python -B -X utf8 experiments/018/stage_pairs.py` で照合する。1枚に関係する全てのモデル呼び出しを合計し、再開前の呼び出しを重複して数えない。`ok` は成功した出力数で上限は画像数の2倍。`nonempty` はそのうち物体が1件以上ある出力数。`at_limit_pct` は4,096トークンに達した要求が占める処理時間の割合。モデルの起動・検査・ジョブの待機は集計外で、別途 [stage-times.tsv](stage-times.tsv) と各実行の `result.json` を使う。

## GitHubから検索だけを追試する

まず箱の映像570枚分の対照条件を試せる。このブランチのGit管理ファイルに、物体と関係の記録、時刻、質問、出典と比較先の回答を含めた。検索の再計算には動画、モデル、GPU、大容量のReleaseのダウンロードは不要。リポジトリのルートで実行する。

```powershell
git switch experiment-018-parallel
python -m pip install numpy==2.5.4 Pillow==13.0.0 requests==2.34.2 av==19.1.0
python -B -X utf8 experiments/018/replay_search.py control
```

Python 3.12で確認。016の依存関係が既に揃っていればインストールは省略できる。PyAVは既存のフレーム処理モジュールが読み込む。検証に使う[グラフ2ファイル](records/graphs/ego/)は合計約427 KiBで、公開当時の `016-inventory.zip` の予測ファイルと展開後のSHA-256が一致する。画像の識別情報と出力元を照合し、016の検索コードを呼び出して、[対照実験](../016/frame_mix/reports/control/D/)の20条件×10問を再計算する。候補、順位、時刻、根拠を含む回答と集計が一致すると `answers 200 verified` と表示される。この200件は正解数ではない。

全収録の検索結果を再計算するには、引数を `tum` または `ego` に替える。`--clip freiburg1_desk` のように収録単位でも指定できる。こちらはK4を含む22条件で、K2との対応表も再計算する。元の画像からの検出の追試は下記のZIP・動画・モデルを使う手順に従う。

```powershell
python -B -X utf8 experiments/018/replay_search.py tum
python -B -X utf8 experiments/018/replay_search.py ego
```

|対象|映像数|時刻順の画像|K4で再検出|質問数|照合した回答数|
|---|---:|---:|---:|---:|---:|
|[TUM](records/graphs/tum/)|6|8,903|1,185|60|1,320|
|[EgoViz](records/graphs/ego/)|8|7,959|915|80|1,760|

実験用の[照合表](paired/)と[結果の読み方](RESULTS.md)も参照。K4の画像や箱の対照条件を独立標本として重ねて数えない。対応付けの計算と圧縮ファイルの比較手順のテストは `python -B -X utf8 experiments/018/test_search_checks.py` で実行する。

## 実験の範囲

2026年12月30日、依頼により実験を再開。工程472までのPC記録、[473〜476のKaggle実行](../017/records/sg017-rank-20261230-a2/result.json)を保持し、依存するデータが確定した工程を空いている計算機に割り当てる。元の一括実行器の保留は維持する。同じ工程を両方で実行すると二重計上になる。

## 集計の読み方

原表で完了記録のある472件に `completed.tsv` の行数を足す。各行には工程番号・コマンド・経過秒・証拠ファイルとSHA-256を記録する。連続した通し番号ではない。開始のみ、部分出力、失敗、資材準備などの登録外の仕事は未加算。推論の正常終了と正解率は別に評価する。各処理の経過秒を足すと、並行区間が重なるため実時間を上回る。

最初のPC追加分は48工程。017までを合わせ524件、残り1,330件で並列実行を開始した。この時点では477のEgoViz全915枚のVLM処理は進行中。後続分は追補台帳を優先する。

### 並列実行の計算を再現する

```powershell
python -B -X utf8 experiments/018/parallel.py
python -B -X utf8 experiments/018/test_parallel.py
```

集計行の時間帯は、照合の済んだKaggleスクリプトの最初の開始から最後の終了まで。待ち時間が途中にあれば含め、同時に走った時間を重複して足さない。各スクリプトの行は内訳である。グループ間で重なる時間もある。`pc_requests_ended` はこの間に終了したPCの要求数。`pc_request_s` は要求と時間帯の重なりを計算し、境界の要求は秒数を比例配分する。PCの保存済み範囲で全時間帯をカバーできなければ倍率を表示しない。

`combined_equivalent` は、PCの要求秒数とKaggle側のPC換算秒数の合計を経過時間で割る。検出器は過去の同一要求の平均、段階認識は[PCで計測したモデル別生成速度](forecast/calls.tsv)で実際の生成トークン数を割り、要求ごとにPCの生成以外の平均秒数を加える。継続実行で再収録された以前の呼び出しは除く。`alternative_equivalent` は検出器で準備を含む元の工程別予測、段階認識で生成時間のみを使う。T4とPCの出力長が同じになる保証はない。アーカイブの転送や分析時間、検索結果の正解率は比較対象外。

Kaggle CPUで元動画から[TUM](records/sg018-tum-inputs-20261230-a1/result.json)と[EgoViz](records/sg018-ego-inputs-20261230-a1/result.json)の16,862枚を再生成し、登録済みの時刻とPNGハッシュが全件一致した。実行時間はそれぞれ約4分11秒、23分04秒。元動画の取得と展開、復号、照合を含む。起動待ち、PCへの結果転送、モデル推論は含まない。

|何を確認するか|処理と読み方|
|---|---|
|同じ画像・順序を使えているか|483・484で[DINO](../016/frame_dino/plan/)と[検索](../016/frame_mix/plan/)の計画を照合。Kaggleでは元動画を展開し、TUM 8,903枚・EgoViz 7,959枚を個々の画像ハッシュと時刻で検査する。|
|既存のDINO出力を信頼して使えるか|485〜498・539・578で2,610枚、13,050照会の保存配列を深く検査。K2の2,100枚と箱の補足510枚。再推論は含まない。|
|撮影順、等間隔、全コマで検出と検索がどう変わるか|[DINOの登録表](../016/frame_dino/plan/runs.tsv)の新規40区分、延べ16,352枚。K4の2,100枚はK2と同一画像を並べ替えて再推論する。重複画像を独立標本扱いしない。各画像に5照会、通常と幾何条件の2グラフ。|
|QwenとGemmaの直接生成で検索候補が残るか|622〜649。[箱1本とTUM 6本の各R1-Q、R1-G](../016/frame_one/reports/) の base フォルダーにK0・K1・K2別の集計、時刻、回答、出典を保存して再照合。検索候補は人手確認済みの正解を意味しない。|
|R3とR4の局所再判定の規模はどう違うか|609・612。[準備時の候補と依頼](records/pc-base-a1/)を番号別に保存。呼び出し数は分割前の見込み。後続のGPU実行時間や成績には算入しない。|

## 画像の選び方ごとに直接生成・段階生成・DINOを対応付ける

[工程の対応表](paired/frame-jobs.tsv)は14動画 × 4区分 × Qwen・Gemmaの112行。入力の予定と検索の依存関係を示す。実行済みかどうかは[最初の472工程](../../catalog/queue.tsv)と[追加分](completed.tsv)で確認する。

- `direct` が直接生成、`staged` が段階生成の実行番号。段階生成は次の番号が検証。共通の `dino_verify` はDINOの検証番号で、QwenとGemmaの行で同じ結果を参照する。
- `part` は追加する画像の区分。`k2` はK0とK1の和集合、`equal` は等間隔選択のうちK2の外側、`rest` は残り、`shuffle` はK2と同じ画像を別の順序で新たに推論するK4。各行の `frames` はその区分だけの枚数で、検索に必要な全枚数とは異なる。直接生成の新しい実行80件は両モデル合わせて32,704枚分。この枚数には両モデルでの同じ画像の使用とK4での再実行を含む。
- `direct_search`、`global_search`、`local_search` がそれぞれ直接生成・段階生成の全景・局所の検索保存番号。続く番号が再計算。`direct_needs` と `staged_needs` に必要な認識工程を列挙。段階生成では各検証も必要になる。
- `ordered_ids` は同じ区分の3方式の登録IDを順序込みで照合した値。`ordered_png` は直接生成の登録画像ハッシュをその順序でまとめた値。実際に送った画像の確認には各実行の原本を使う。

```powershell
python -B -S -X utf8 experiments/018/frame_jobs.py --ready
python -B -S -X utf8 experiments/018/test_frame_jobs.py
```

1行目は認識・検証の記録があり、検索保存と再計算がどちらも未記録の組だけを表示する。実行中の処理や手元の未回収ファイルは判定しない。処理を開始する前に別の実行者との重複がないか確認する。

### 直接生成の記録と照合

[one_archive.py](one_archive.py) は `frame_one/run_one.py` が新規に生成する80区分を対象とする。工程678・681では箱の同じ60枚を別順序で入力する。K2の回答を転用すると順序変更の影響を測れないので、初めから処理したことを要求台帳から照合する。工程の完了は[完了表](completed.tsv)で判断する。テスト用の2画像の模擬台帳は一時フォルダー内だけに作成し、工程数に含めない。

- 原本は実行設定、入力の並び、各試行、サーバーログ、モデル応答、予測、失敗を収録したZIP。Git側の `records/pc-one-番号/` には工程の開始・終了、呼び出しごとの時刻と長さ、画像別グラフ、ファイルのダイジェストを保存する。画像と重みは対応する配布元から取得する。
- 維持担当者は同じ実行単位の全コマンドが終了して `drained` が記録されてから `one_archive.py 工程番号 --capture 実行名` を使う。GPUジョブを新たに起動する操作は含まない。ローカル原本との照合後、Gitの記録とZIPはそれぞれ検査して公開する。
- 公開された区分の追試は `python -B -S -X utf8 experiments/018/release_check.py 工程番号` で一時フォルダーに取得して検証する。手元にZIPがある場合は `one_archive.py 工程番号 --offline --cache ZIPのあるディレクトリ` を使う。記録のない時点でも `python -B -X utf8 experiments/018/test_one_archive.py` で模擬台帳に対する検査は実行できる。

### 直接生成から物品検索までをGitだけで検証する

[replay_one.py](replay_one.py) は、保存済みの予測、画像の識別子、時刻、画像ハッシュ、応答への参照を照合し、検索順位・最後の観測時刻・集計表を再計算する。K4のある条件では物品と関係がK2と一致するかも確認する。実験016のPython環境でリポジトリ直下から実行する。動画、重み、GPU、公開ZIPの取得は不要。応答原本のバイト列まで検査する場合は、上記の原本照合を併用する。

```powershell
python -B -X utf8 experiments/018/replay_one.py 622 624 762 764
python -B -X utf8 experiments/018/replay_one.py
python -B -X utf8 experiments/018/test_one_assess.py
```

最初の行では箱のK0・K1・K2と等間隔選択をQwen・Gemmaで確認する。指定するのは対応表の `direct_search`（検索の保存工程）。2行目は完了表にある全組が対象。初回の検証では、14動画×2モデルの28組で1,680件、箱の等間隔を含む2組で160件、計1,840件が一致した。同じ質問を複数の条件で使うため、独立した質問数や正解数には使わない。

維持担当者は `python -B -S -X utf8 experiments/018/one_assess.py` で、直接生成の新しい区分を含み、入力の検証を終えた保存・再計算の組だけを列挙できる。原本があるPCで `-S` を外し、`--record` の後ろに先頭の保存番号を指定して実行する。記録時には元の検索コードで2回実行し、さらにGit用の予測から回答を照合する。全件が一致した場合だけ検証記録を作成する。

## 箱の動画からそれぞれ45枚を選ぶ方法と検索結果

工程762〜765で変化点45枚と等間隔45枚を比較した。選ばれた画像のうち共通なのは8枚。検索対象は同じ10問。実験016のPython環境でリポジトリのルートから以下を実行すると、Gitで管理している予測からQwenとGemmaの検索をやり直せる。モデルと動画のダウンロードは不要。

```powershell
python -B -X utf8 experiments/018/replay_box_equal.py
```

[60枚の記録](../../reproduce/inventory/box-history/predictions.jsonl.gz)と[残り510枚の記録](records/pc-482/closed/predictions.jsonl.gz)を読み、今回使った各97枚の出典、時刻、選択した応答を照合する。K0・K1・K1_equal・K2、物品の対応付け2方式を組み合わせ、モデルごとに80回答、先頭候補の時刻と各条件の集計を再計算する。保存時と再計算時のコマンドと秒数は[実行台帳](records/pc-box-equal-a1/events.jsonl)を参照。K4は別途新規推論が必要なので今回の集計に含めない。

## 工程1102　R5の登録の照合

[R5の計画](../016/stage_lookup/registered.json)では、QwenまたはGemmaで物品名を出し、Grounding DINOで再探索してから同じ言語モデルで全景・局所を判定する。工程1102の `register` は既に作成された計画を元の画像やスクリプトと照合する。今回の[実行ログと入力](records/pc-r5-a1/)では、EgoViz 8本915枚とTUM 6本1,185枚が対象だった。2モデルと2方式を掛けて予定は8,400件。照合にかかった88.96秒は推論時間に加えない。

リポジトリ直下で `python -B -X utf8 experiments/018/verify.py` を実行すると、保存した4組のマニフェスト、画像リスト、条件、要求のハッシュと件数、実行器のコマンド・終了状態を照合する。入力ファイルは [1102](records/pc-r5-a1/1102/) の各実行名の下にgzip圧縮してある。元の登録照合を繰り返す場合は、[実験016の復元手順](../016/)で画像、先行実行、実行時コードの写しも用意し、`python -B -X utf8 experiments/016/stage_lookup/lookup.py register` を使う。

## 工程478〜481の検索検証

[実行記録](records/sg018-rank-ego-20261231-a1/)と[集計結果](RESULTS.md#工程478から481までの検索と収納先の比較)を参照。[質問別の表](paired/ego-r6-queries.tsv)は1行につき質問・再判定モデルが同じ1組。列の `noD` と `withD` がDINOの有無、`change_*` は両方で出た・ありでだけ出た・なしでだけ出た・どちらも出なかったという区分。回答の判定は人手で採点していない。

Gitのファイルだけで `python -B -X utf8 experiments/018/verify.py` を実行すると原表と集計の一致を検査できる。Kaggle原本の[3本のZIP](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-018-rank-ego-20261231-a1)も含める場合は次を実行する。検査に必要なパッケージは[実験017](../017/)と共通。

```powershell
python -B -X utf8 experiments/018/rank_check.py sg018-rank-ego-20261231-a1
```

`index.zip` は索引と回答、`rank.zip` は候補と順位、`evidence.zip` は特徴量の計算と試行台帳を収める。全体の実行からやり直す場合は、[実際のコード](records/sg018-rank-ego-20261231-a1/source.py.gz) と[投入時の設定](records/sg018-rank-ego-20261231-a1/submission.json)、工程477の全件版、[EgoViz入力の用意](records/sg018-ego-inputs-20261230-a1/)を使う。

## 工程477の実行記録

[全件版の記録](records/pc-477/closed/)は2026年12月31日19時56分（JST）までの処理を含む。直接生成、再判定ともにQwenとGemmaで全915枚の記録を確定した。モデル呼び出しがなかった画像や無効な応答も分母に残す。[モデル間の比較](RESULTS.md#工程477のgemma再判定とモデル間の比較)を参照。

現在の実行状態、公開済みの範囲、次回の確認手順は[引き継ぎ](HANDOFF.md)を参照。[候補の変化と比較できる件数](RESULTS.md#再判定でdinoを組み合わせると入力は変わるか)は全915枚の前段の結果から算出した。

### 箱の中の物品と二段以上の経路を調べる

[箱の対応表](paired/box-refinement.tsv)の1行は1フレーム・1モデル。動画の先頭が `frame=0`、時刻は `t_ms`。同じ番号のQとGで同じ画像を見ている。DINOだけを候補にするR3、自分の直接生成とDINOを混ぜるR4、両モデルを使うR6で、`input` は前段の結果による呼び出し可否、`outcome` は実際の結果。上流失敗、候補なし、未保存、正常だが関係0本を区別する。画像の正否は元映像で別途確認する。

[関係が残った画像数](paired/box-refinement-counts.tsv)の `sealed` は再判定の結果が確定した画像数で、前段失敗による省略も含む。各行の `direct_linked` と `guided_linked` はその同じ画像に絞って数える。`guided_only` は再判定だけに1本以上の関係が残った枚数で、直接生成の結果によって `after_ok`、`after_invalid`、`after_truncated` に分解できる。`both_linked` は両方に何らかの関係があるという意味で、同じ物品・関係の一致は検査していない。

[収納経路の候補](paired/box-paths.tsv)は、正常なグラフだけを対象に `history.py` の4種の親関係（on、inside、located_in、part_of）をたどる。[集計](paired/box-path-counts.tsv)の `sealed`、`ok`、`with_inside` は順に結果確定、正常、insideが1本以上ある画像の数。`two_hops` は異なる3ノードを順に結ぶ組数、`nested` はそのうち2本ともinsideの組数。同じ3ノードを複数の述語でつないでも一度だけ数える。`multi_parent` は異なる複数の親を持つ物品数、`cycle` は親関係に循環があれば1。複数の親が妥当な場合もある。循環を含む画像も表に残す。集計の `with_` で始まる列はその特徴がある画像数。

R2-Dは検出のみ。座標から `inside` を推定するのはR2-geoだけで、R2-Dと物体候補が同一であることを確認した。R2-lowは閾値0.20、R2-cap12は閾値0.30で上位12件まで。R2は `detector/box-detector.jsonl.gz` の記録を使う。EgoVizの検出ZIPと実験016の原本がある環境で `box_paths.py --cache .local/evidence` を実行すると、4条件の予測を元の2つのZIPと照合できる。座標の規則も保存済みの検出枠から再計算する。

元のグラフを開くには `job` が477なら [pc-477](records/pc-477/)、482なら [pc-482](records/pc-482/) を選ぶ。R1は直下、R2は `detector/`、R3・R4・R6は `refinement/` の `checkpoint` を展開する。`frame_id` のコロンを下線に変えたIDと `arm` を照合する。工程482は `refine_pairs.py --number 482` で `box-gap-refinement-*.tsv` を検査できる。比較できる画像がまだない表は列名だけを残す。

```powershell
python -B -S -X utf8 experiments/018/box_direct.py
python -B -S -X utf8 experiments/018/box_refinement.py
python -B -S -X utf8 experiments/018/box_paths.py
```

### 再判定の入力と応答を検査する

両モデルを同じ画像にそろえるには[動画別の共通範囲](paired/refinement-common.tsv)を使う。`observed` はR6の4通りに実要求がある枚数、`own_pair_ok` はそのうち当該モデルでDINOなし・ありが双方正常、`four_ok` は両モデルとも双方正常な枚数。ノード・関係の合計とその増減は `four_ok` の画像だけを使う。前段の失敗でR6を呼べない画像は[条件別の集計](paired/refinement-counts.tsv)から確認できる。

[形式が無効だった応答](paired/refinement-invalid.tsv)を調べるには、`checkpoint` 列のファイルを[区間別の記録](records/pc-477/refinement/)で開き、`attempt` 列の試行IDを探す。まとめて記録されたエラー `duplicate id or malformed label` を元のノードから調べ直し、空の物品名・ID重複・不明な種別をそれぞれ1件ずつ数える。1応答で複数の理由が成立し得る。どれにも分類できない場合は `unclassified_invalid` に記録する。出力の書き換えや部分的な採用は行わない。

保存済みの出力を `python -B -X utf8 experiments/018/refine_pairs.py` で再集計する。[条件別](paired/refinement-counts.tsv)の `frames` は各モデルの確定範囲、`calls` はモデルへの実要求数。正常応答だけを対象に、候補数とそのうちDINO由来の数を `input_ok` と `input_D_ok`、1個以上の物品・関係がある枚数を `nonempty` と `linked` に記録した。`D_nodes` は残ったDINO由来のノード数、`D_edges` は片端以上がそのノードである関係数。

[対比較](paired/refinement-pairs.tsv)は同じ画像で両方のモデル呼び出しがあった場合のみ。画像・モデル・指示文・設定・スキーマの一致で行を分け、応答本文の一致数を `same_reply` に記録する。打ち切り・無効な応答も比較件数に含み、物品や関係の計数は両方正常なペアに限る。[R6の各画像](paired/refinement-r6.tsv)では、既存候補の由来とIDが変わらないことを確認してから、有向の三つ組で比較する。`lost_*` と `gained_*` はDINO以外の候補に限る。消えた関係のうち端点が消えた数が `lost_endpoint`、両端が残った数が `lost_kept_endpoints`、後者のうち同じ子からDINOの親への関係が出た数が `lost_kept_to_D`。評価できない欄は `-` で示す。

[入力表](records/pc-477/refinement/inputs.tsv)の `frame` は1始まりの通し番号。`eligible` は候補あり、`no_candidates` は候補が空でモデルを呼ばない処理、`upstream_failed` は前段の結果を使えない処理を示す。後二者は区別して扱う。R1のノード数の `-` は出力が使えなかった場合で、0は正常な空の配列。R2-Dは[既存の検出記録](../../reproduce/assets.json)の `k2-detector-ego` から対象条件だけを抜き出した [DINO.jsonl.gz](records/pc-477/refinement/DINO.jsonl.gz)を使用する。

[統合表](records/pc-477/refinement/merged.tsv) の `_nodes` は統合後の候補数、`_from_D` はそのうちDINO由来の数。`same_` で始まる列は同一画像で両方に候補があるとき、モデルが見るID・ラベル・座標が順序も含めて一致すれば1、異なれば0、それ以外は `-`。各行は入力表と同じ `frame`、`clip`、`id` で対応する。R3とR6は判定モデルを変えても候補を集める方法が同じなので、統合表では各1列にまとめた。

```powershell
python -B -X utf8 experiments/018/refine_checkpoint.py
python -B -X utf8 experiments/018/test_refine_checkpoint.py
python -B -X utf8 experiments/018/refine_inputs.py
```

最初の2本は標準ライブラリで動く。最後の1本は上記の検索用Python環境で、実験時のソースをハッシュ照合し、実験016の候補統合と指示文生成をやり直す。画像は保存済みのSHA-256を用い、指示文、出力スキーマ、生成設定、候補の由来と統合履歴を含む要求全体を公開した各要求と比較する。モデルのダウンロード・起動は行わない。

[再判定の記録](records/pc-477/refinement/)は `verifyQ-開始番号-終了番号.jsonl.gz` とGemma用の `verifyG` に分ける。番号は1始まりで両端を含む。先頭行はモデル・サーバー・対象範囲・時刻・検出の親試行ID、以降は1枚につきR3、R4、R6-noD、R6-withDの順に4行。各行の `task`、`prediction`、`events`、`artifacts` を照合する。モデルを呼ばなかった理由も行を省かず残した。同名の `.sha256` は展開後のハッシュ。手元に検出のZIPがあれば `refine_checkpoint.py --detector .local/evidence/k2-detector-ego.zip` で出典も検査できる。

### 自由記述と直接生成の時間・応答を調べる

[収録別の時間とGPUの記録](pc-clips.tsv)は `telemetry.py` で再計算できる。各モデル・収録ごとに、両方の出力が確定した画像だけを集計する。`TOTAL` は収録を合わせた値。所要秒は最初の要求から最後の台帳記入まで。`loads` と `startup_s` は同じサーバーが最初に現れた収録でのみ数え、初回の準備は最初の要求より前に終えている。起動回数は応答が記録したサーバーIDに基づく。

GPUの値は約5秒おきの `nvidia-smi` の観測で、PC全体で使ったGPUメモリ量、利用率、温度を記録した。平均と中央値は有効な観測点の集計。ほかのプロセスも含む。欠測を稼働時間やアイドル時間として補完しない。`gpu_below_10_pct` は利用率10%未満の観測回数。各応答の `seconds` は最終試行の所要秒、`decode` はモデルが報告した生成秒。生成上限で反復している間もGPUの利用率は高くなりうる。

[EgoVizの応答](records/pc-477/)は入力順で区切って保存する。ファイル名の範囲はクリップ内のフレーム番号とは異なり、K2全915枚のうち何枚目かを1から数えたもの。R0は自由記述、R1はグラフの直接生成。同じ画像について2つの最終記録が確定するまで保存しない。区間ファイルには試行の開始・終了時刻、設定、要求、モデルの生応答、デコード結果と各ファイルのハッシュがある。各 `artifacts[].text` をUTF-8に戻すと `metadata.path` のファイルになる。入力画像は `manifest.json.gz` の `config.sources` と[動画の復元手順](../016/frame_inputs/)から特定できる。

最初の25枚（箱1本の一部）のQwenは4096トークンに達したのがR0で10件、R1で23件。出力末尾で、長さ1〜256文字の同じ並びが4回以上、かつ512文字以上にわたって完全に繰り返されたものはそれぞれ3件と23件。末尾だけを検出した結果であり、すべての反復や原因を説明する指標ではない。関係の正解率とも異なる。

```powershell
python -B -X utf8 experiments/018/direct.py --model Q
```

公開された範囲のハッシュと試行の紐付けを再検査し、状態・生成時間・上限・反復件数を再集計する。工程477全体にはGemmaと両モデルの再判定も含む。途中の保存件数だけでは工程全体を完了と扱わない。

### 正常終了した画像に関係がいくつ残ったか

[直接生成の件数表](paired/direct-graph-counts.tsv)では、`frames` が保存済みの全画像数、`r1_ok` が正常終了した数、`with_nodes` が物品などのノードを持つ数、`with_edges` が少なくとも1本の関係を保持した画像数。関係が正しいかどうかは別の評価が必要。

[画像単位の表](paired/direct-graphs.tsv)は正常終了した画像だけを対象とし、原本の相対パスと試行IDを併記した。`raw_edges` は生成された関係数、`rejected` は元のデコーダが除いた数、`self_edges` は生成時の自己参照数、`kept` は残った数。`self_only=1` は提案が1本以上あり、すべて自己参照だった場合に限る。関係を1つも提案しなかった画像と区別する。追試はリポジトリ直下で `python -B -S -X utf8 experiments/018/direct_graphs.py` を実行する。

### 生成打ち切りと反復を確認する

`python -B -X utf8 experiments/018/edge_repetition.py` で[応答ごとの確認表](paired/edge-repetition.tsv)と[件数](paired/edge-repetition-counts.tsv)を再現できる。[分析例と検出条件](RESULTS.md#生成上限に達する前に同じ関係を繰り返していたか)も参照。集計対象は公開区間のグラフ生成の最終試行。R0、前段失敗、候補なしでモデルを呼ばなかった処理は含めない。

確認表は打ち切りか、いずれかの検査で反復が見つかった要求に絞る。`source` の圧縮ファイルを開き、`attempt` のIDを探す。`input_sha256` はモデル・画像ハッシュ・プロンプト・スキーマ・生成設定、`content_sha256` は応答本文のハッシュ。入力の統合過程だけに使う `trace` と `source_scope` はハッシュの対象外。`old_period_chars` は従来の文字列の周期、`period_edges` は最も長く繰り返した末尾区間での1周の関係数、`self_in_cycle` はそのうち両端が同じIDの数。`edge_array` が `closed` の場合もグラフ全体が完成したとは限らない。

終了理由が `length` の場合に限り、`limit_reason` は出力上限のみなら `max_tokens`、入力と出力の合計がコンテキスト上限だけに達した場合は `context_limit`、同時なら `both_limits`、どちらにも当てはまらないものは `other_length` とする。サーバーの観測値は `records/pc-477/server-サーバーID.json` に保存した。指定した上限、応答の長さ、反復パターンを区別して解釈する。[具体例](RESULTS.md#先頭825枚までに観測した生成上限とコンテキスト上限)も参照。

### 映像単位でQwen・Gemmaの直接生成から検索を追試する

工程650〜677は、箱以外のEgoVizの各映像について、K0・K1・K2で直接生成したグラフを検索する。各映像で片方のモデルの対象画像がすべて確定すると保存と再計算を行える。最初の箱の評価は工程622〜625の別記録を参照。実行には冒頭のPython環境とGitを使用する。

```powershell
python -B -X utf8 experiments/018/direct_assess.py
python -B -X utf8 experiments/018/direct_assess.py 650
python -B -X utf8 experiments/018/test_direct_assess.py
```

引数なしの一覧で `recorded` と表示された保存側の番号を指定する。650なら[168枚分の出力](records/pc-477/assessment-0650.json)から、登録済みの評価プログラムを独立した一時ディレクトリで2回実行する。再現時はGitに含まれる情報だけを使用し、実行中の台帳や動画・モデルは読まない。初回の記録時には、保存済みの応答から組み立てた全フレームの予測を、元の推論器による出力とも照合している。`--record` は原本がある環境での初回記録専用。

直接生成と段階認識の検索は、同一環境で2回の実行結果をファイル単位で比べる。公開結果との比較では、公開元と追試側でそれぞれの圧縮ファイルのハッシュを検査し、圧縮ライブラリによる差があり得る回答・出典を解凍した状態で1バイトずつ比べる。集計値、コード、質問、映像識別情報も照合する。

`pc-clips.tsv` の `R1_raw_empty` は正常終了した応答で元の物体配列が空だった件数、`R1_empty` と `R1_nonempty` は解釈後にノードがなかった件数とあった件数。`R1_edges_without_nodes` は4,096トークンの応答本文で `"edges": [` に相当する文字列があり `"nodes": [` がなかった件数。空白の有無は問わない。`cap_seconds` は上限に達した要求の処理秒数の合計で、純粋な生成時間とは区別する。

### EgoVizの全件検索に向けた入力検査

工程478〜481では、477で作ったグラフを使って、8動画に対する80問の検索結果と順位を調べる。全てCPUで実行し、索引を比較する200条件で計16,000回答、候補の順位を比較する32条件で計2,560件の記録が得られた。語句、E5、SigLIP、統合の4方式が同じ候補を使ったか、質問より後の証拠が紛れ込んでいないかも調べる。この数は条件と質問の組み合わせで、独立した質問数や正解数とは区別する。

元動画と016のPython環境がある場合は、次のコマンドで入力だけを照合できる。Gitの元のコミットが手元に必要。作業ツリーとは別の一時ディレクトリで実行し、生成したPNGを終了時に破棄する。元動画の保存先を変えた場合は `--media` で8本が置かれたディレクトリを指定する。

```powershell
$env:PYTHONPATH = (Resolve-Path experiments/016/.local/video).Path
python -B -X utf8 experiments/018/preflight_ego.py
python -B -X utf8 experiments/018/test_pc_archive.py
python -B -X utf8 experiments/018/test_rank_ego.py
```

初回の試行では元動画のRGBと時刻が一致しても、PNGを標準の圧縮設定で再保存するとファイルの照合に失敗した。EgoVizの保存済みK2は圧縮レベル1なので、[元の入力復元処理](../016/frame_inputs/replay_inputs.py)で強制的に復号・再圧縮し、画像ファイルのSHA-256まで照合する。[入力検査の記録](records/pc-477/input-check.json)は検査専用で、推論や検索の完了件数に含めない。8枚の過去の試行を使ったテストは、復元済みのデータがあるときだけ行う。

工程477の[全件版のZIP](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-018-pc-477)を公開し、[pc_archive.py](pc_archive.py) で元のDINO検出21,045ファイルと合わせて42,566ファイルを照合した。2026年12月31日20時04分（JST）にGitHubから別フォルダーに2本のZIPを取得し直し、全ファイル・試行・予測・区間記録が一致した。検索と順位付けには [rank_check.py](rank_check.py) を使う。実施済みの工程は [completed.tsv](completed.tsv) を参照。

[工程477の受領記録](records/pc-477/closed/receipt.json)の `attempts=15415` には前からあったDINO検出8,235試行が含まれる。`model_attempts=7180` は言語モデル側で試行を記録した数で、このうち51件は空の候補を受け取ってモデルの実行を省略している。[要求ごとの時間](records/pc-477/closed/calls.tsv.gz)から `finish=no_candidates` を除いた7,129件が実要求数。さらに前段で失敗して試行自体がなかった3,800枠も含めると全19,215枠になる。

### PCの工程477と482の原本を復元する

工程482の[反復の確認表](paired/box-gap-edge-repetition.tsv)と[件数](paired/box-gap-edge-repetition-counts.tsv)は `python -B -X utf8 experiments/018/edge_repetition.py --number 482` で再集計できる。表の範囲は[公開済み区間](records/pc-482/)に限る。途中の区間ファイル、サーバー、グラフの入力、モデルの応答のハッシュを工程477と分けた。

再判定の途中記録は、該当工程の直接生成が両モデルとも全枚数そろってから扱う。`refine_checkpoint.py` と `refine_inputs.py` の `--number` は既定が477、箱の追加510枚は482を指定する。実行元で区間を作る際は各工程で初回に限り `refine_checkpoint.py --number 482 --extract` と `refine_inputs.py --number 482 --write` で検出応答と候補表を固定する。検証は同じコマンドから `--extract` と `--write` を外して実行する。工程名・画像・検出記録・設定のハッシュが異なる組み合わせは拒否する。

途中の記録を検査するには、`python -B -X utf8 experiments/018/direct.py --number 482 --model Q` のように工程番号とモデル（QかG）を指定する。チェック済みの自由記述と直接生成の対だけが集計される。未収録のモデルには集計を表示しない。工程ごとに対象画像の集合・実行名・設定のハッシュを照合する。ファイル名の番号はその工程内で1から数えた位置で、動画内のフレーム番号ではない。運用側で `--through` を付けると、指定枚数まで確定している場合に限り前回からの差分を保存する。全件版の検査では途中記録の入力と応答原本が一致することを確認する。

完了後に公開するZIPは、変更のない検出結果を再収録せず、VLMの生応答・要求・実行環境・時間・全予測を収める。前段の検出記録はそれぞれ別のアーカイブにある。[完了台帳](completed.tsv)に対象番号があり、`records/pc-番号/closed/receipt.json` がある場合だけ次の手順を使える。

|工程|実行名|対象|以前のZIP|再利用する検出関連ファイル数|
|---|---|---|---|---:|
|477|ego-k2-v1|EgoViz 8動画のK2、915枚|k2-detector-ego.zip|21,045|
|482|box-gap-v1|箱の動画でK2の60枚を除いた510枚|016-inventory.zip|11,730|

```powershell
python -B -X utf8 experiments/018/pc_archive.py --number 477
python -B -X utf8 experiments/018/pc_archive.py --number 482
```

各コマンドは2つのZIPを取得してハッシュとタスクの対応を照合する。必要なZIPが揃っているディレクトリを `--cache` で指定し、`--offline` を加えると通信を行わない。ファイルの復元には既存ディレクトリの下にある未作成の出力先を `--restore` で指定する。末尾の名前は表の実行名と一致させる。工程477の途中記録は範囲ごとに連続しており、同じ試行の完成版に含まれる。完成版と途中記録は重ねて集計しない。

## 局所画像の処理量と空き容量を見積もる

[初期の入力計画](paired/local-plans.tsv)の全景・局所の組を、[JPEGの実測値](paired/local-storage.tsv)と工程番号で結ぶ。
同じ矩形でも別の判定に渡すときはその都度バイト数を数えた。画像内で重複を除いた矩形数は `unique_rectangles` にある。

|工程|対象|局所JPEG数|合計バイト数|局所指定で全景になる回数|
|---:|---|---:|---:|---:|
|610|箱の60枚|114|25,584,832|28|
|613|TUMの1,185枚|14,591|1,051,064,874|667|
|618|EgoVizの915枚|7,415|2,179,289,772|852|

610の一部は618と同じ入力なので独立の標本として合算しない。表は初期の局所画像をメモリ内で生成して測定したもの。全景の参照、再分割後の画像、応答、ファイルシステムの割り当て単位、原本の圧縮・展開に必要な容量は含まない。

### 全景と局所のペアを追試する

公開済みの比較は `python -B -S -X utf8 experiments/018/local_pairs.py` で全景・局所の両側の出力から再計算できる。集計の単位は画像と方式の組。処理が完了した工程だけを対象にする。

- `paired/local-pairs.tsv` は同じ候補と画像での判定結果。全景は対象をグループに分けた `global-group` を使う。グループ分け前の一括判定 `all` との比較は原本の報告書を参照する。
- `paired/local-pair-counts.tsv` の `group_images` は、局所側の最終グループがすべて切り出し画像の `all_cropped`、一部が全景の `mixed`、すべて全景の `all_full`、上流失敗、候補なしを区別する。同列の `all` はこれらを合わせた総計。切り出しが効いたかは `all_cropped` から確認する。
- 各区分の試行数と所要秒数は、失敗・再分割を含む全試行の合計。関係の比較は両側ともモデルを呼び、グラフが正常な画像 `paired_ok` に限る。比較対象がなければ `-`。同一候補ID・述語・方向で共有する本数を `shared_edges`、両側が空でも同じなら `same_edge_set`、1本以上ありすべて同じなら `same_nonempty_edge_set` に数える。正解率を測るには別途、正解の所在や画像と照合する。

関係判定の応答が無効になった原因を調べるには `python -B -S -X utf8 experiments/018/local_failures.py 613` を使う。`--rows` を付けると、正常終了以外の試行ごとに画像、条件、試行ID、終了理由、該当ノードの位置をTSV出力する。同じエラー文でも、IDの重複、空白だけの物品名、未定義の種類を元の応答に戻って区別する。同じ要求に複数の問題がある場合も1行で、ノード位置は1から数える。対象は公開済みの中間記録で、全画像の成績を求めるときは別に最終記録も確認する。

生成が打ち切られた行は生のHTTP応答と突き合わせ、`limit_evidence`、入出力トークン数、`period_chars`、実測秒数、分割位置を含むタスク名も出力する。`max_tokens` は指定した4,096トークンに到達。`period_chars` は末尾512文字以上かつ4周期以上で完全に反復した1〜256文字の最短周期。0はこの基準で反復なし、空欄は判定対象外。中間記録だけでは実行サーバーのコンテキスト長を確認できないので、上限未満での打ち切りは `other_truncation` とする。

工程613の[13,516〜13,778試行目](records/pc-613/prefix/013516-013778.jsonl.gz)では、Gemmaが同じ画像 `freiburg1_desk_00000444` のグループ4と分割後の4.0でそれぞれ4,096トークンを出力した。入力は643と544トークン、末尾の反復周期は61文字と11文字。2回だけで136.95秒を費やした。これらは同一画像の関連する試行なので、2枚の失敗として数えない。

長時間の実行を途中で確認するときは `python -B -S -X utf8 experiments/018/local_prefix.py 610` を使う。工程613と618は末尾の番号を替える。実行中のPCでは `--capture` で完了したモデル要求だけを順に最大500件ずつ保存する。入力JSON、応答のHTTP本文、処理後の出力、試行ID、時刻、所要時間が `records/pc-<工程番号>/prefix/` に入る。静止画の切り出しや途中書き込み中の行は含めない。処理済みの要求数には再分割や失敗分も含まれる。これは全景・局所の両方がそろった画像数や工程の完了数とは別に扱う。

途中記録と終了後の全件を照合する。以下の `local_archive.py` は各区間の要求・出力・応答のバイト列と計時表を完成版と照合する。Gitのみの検査ではリクエスト・応答のハッシュ、実行条件、区間が先頭から連続することを確認し、終了後は完成版の計時表とも照合する。TUMの試行158要求を41件と117件に分けた試験で、完成版との一致と、区間の順序や記録の変更を検出できることを確認した。

工程610と611、613と614、618と619は前者が推論、後者が集計。両方に終了コード0が記録され、実行器がキューの終了を報告した後に [local_archive.py](local_archive.py) で保存する。[完了台帳](completed.tsv) に未掲載の番号は実行前または処理中。この手順とテストの存在は工程完了を示さない。

1. 例として610が掲載済みなら、`records/pc-610/closed/` にある `receipt.json` の時刻、原本のサイズとハッシュ、`calls.tsv.gz` の要求別時間、`predictions.jsonl.gz` の出力、`report.json.gz` のフレーム別比較を参照する。`python -B -S -X utf8 experiments/018/verify.py` でGitだけから件数と時間、対応する関係の一致数を照合できる。
2. `python -B -S -X utf8 experiments/018/local_archive.py 610` で対応するGitHub ReleaseのZIPを取得して、計画、原応答、実行ログ、全景・局所の候補範囲、分割結果も検査する。取得後は `--offline` を付けられる。ZIPには切り出し画像を含めず、画像ごとのサイズとSHA-256、座標、切り出しコードを残す。
3. 画像を含めた再集計には、元画像、元の認識記録と実験016のPython環境を用意する。`--restore` で未作成のディレクトリを指定する。末尾は順に `box-k2-local-v1`、`tum-k2-local-v1`、`ego-k2-local-v1`。原画像と再生成した切り出しを照合し、元の集計処理をCPUで実行する。報告JSONの全バイトが一致した場合だけ復元先を確定する。

元の完了済みフォルダーが残っている場合は `python -B -X utf8 experiments/018/local_archive.py 610 --offline --compare-existing` で、復元用の空き容量を使わずに照合できる。ローカルに検証用ZIP、元画像、親工程、実験016の環境が必要。ZIPの各ファイルを原本と順番に比較し、切り出し画像も1枚ずつ再生成して、サイズ・SHA-256・元のJPEGの全バイトを検査する。最後に元のフォルダーで報告JSONを作り直し、公開記録との一致を確かめる。元ファイルが壊れていた場合も上書きしない。`--restore` は別フォルダーに一式を復元したいときに使う。工程610で1,608ファイルと114枚の再生成JPEG、報告JSONを照合済み。工程613と618でも完了記録の作成後に同じオプションを使える。

保存側では元のPCで `python -B -X utf8 experiments/018/local_archive.py 610 --capture --offline` を使う。公開前にリリース用ZIPの内容と機密情報を別途確認する。試験用の `tum-local-v1` では、158回のモデル呼び出し、48グラフ分の処理結果、再生成した68個のJPEGを含む722ファイルと報告JSONが一致した。この12枚は工程610以降の測定値に加えない。試験方法は [test_local_archive.py](test_local_archive.py) を参照。

`python -B -X utf8 experiments/018/local_storage.py` は保存した設定IDと計画件数を照合する。
元のK2のPNG、実験016の環境と表のPillowの版を用意して `--compute` を付けると、入力ファイルと生成コードを確認し、JPEGをディスクに書かずに全件を作り直す。件数、バイト数、順序付きのダイジェストが記録と一致するか確認できる。実測時間は一致判定から除く。

## 全景・局所の検索を元の入力から追試する

工程615〜616（TUM）と620〜621（EgoViz）は、工程613〜614と618〜619がそれぞれ終了した後に実行する。表の有無や進捗は [完了台帳](completed.tsv) と照合する。準備確認や以前の試験例 `tum-v1` の再計算は完了数に含めない。

下記では作業場所をリポジトリのルートとし、元の実験016のPython環境、K2の入力、元の物品認識と再判定の記録、全景・局所の出力、[固定したエンコーダー](../016/encoder_assets.json) を用いる。ローカルの予測とモデルを復元する前に、Gitの記録だけを調べる場合は `python -B -S -X utf8 experiments/018/verify.py` を使う。

```sh
python -B -X utf8 experiments/018/local_rank.py 615
python -B -X utf8 experiments/018/local_rank.py 615 --run
python -B -S -X utf8 experiments/018/local_rank_evidence.py 615 --capture
```

- 1行目は登録コマンドとモデルファイルを照合する。`verified local inputs False` なら前段の受領記録が未確定。2行目は入力が確定し、同じ名前の出力がない場合にCPUで順位計算と `replay --original` を実行する。EgoVizは3行とも `620` を指定する。既に順位がある場合は生成し直さず、実験016の `k2_rank/run_rank.py replay tum-local-all-v1 --original` または `replay ego-local-all-v1 --original` で照合する。
- 3行目は元の実行者用。実行時間、終了記録、順位と設定を `experiments/018/records/pc-615/` または `pc-620/` に、ベクトル、要求、出力を含むZIPを `.local/018/pc-615/` または `pc-620/` に保存する。独立した追試時は公開済みの原記録を上書きしない。
- 工程615・616または620・621の台帳とZIPが公開された後は、`python -B -S -X utf8 experiments/018/release_check.py 615`（EgoVizは `620`）で一時フォルダーにダウンロードして検査できる。Git内の設定、入力由来・時刻・順位、ZIP全体、内部の報告書、要求・応答と生ベクトルの各ファイルを照合する。GPUや重みは不要。順位を再計算するには上記の元の入力が必要で、記録が未確定の場合はダウンロード前に停止する。
- R3-Q、R3-G、R4-Q、R4-Gの各方式に元の全景、候補を分割した全景、同じ分割での局所切り出しがある。各質問につき物品と所在の2粒度、計24行を検査する。各行には語彙、E5、SigLIP、融合の順位が入る。問い合わせ時点より後の画像を最上位とする行や、質問の重複・欠落は受け付けない。検索候補が出た割合と実際に正しい物品を見つけた割合は区別する。

## PCで記録を点検する

リポジトリのルートでPython 3.12を使う。次の検査は標準ライブラリだけで動く。推論やダウンロードは行わない。

```powershell
python -B -X utf8 experiments/018/verify.py
```

原表とのコマンドとハッシュの一致、ログの終了状態、保存した回答のハッシュ、登録した分割と割当、Kaggleに送ったソースと返却JSONのダイジェストを検査する。公開リストを再生成するときだけ `--write` を付ける。Kaggleの状態照会、重みのダウンロード、全配列の再計算は別作業。

- PCの生の標準出力は番号別の `*.stdout`、時刻・終了コード・ハッシュは `events.jsonl` にある。UTCで記録。492〜498の初回は一時コピーに015の条件表がなく、インポート時に失敗。失敗記録には時刻、原因、元ログのハッシュを残し、ローカル固有のパスを含むスタックトレースは収録しない。修正した第2試行が全件成功。
- [復元の入口](../../reproduce/MINIMAL.md)に従って元のモデル、動画、K2の推論記録、016のPython環境を用意する。実行時のファイルは[配布資材](../../reproduce/assets.json)のハッシュで識別する。原データが揃った独立作業ツリーで `cpu.py .local/018/replay-checks checks` と `cpu.py .local/018/replay-base base` を実行できる。後者は準備用の新規出力先を使う。再実行時に既存の推論台帳を上書きしないこと。
- 477との競合を避けるため、492〜498は `frozen_ego.py .local/018/replay-frozen` で[既存の検出記録](../../reproduce/assets.json)の `k2-detector-ego` を使用した。配布ZIPを `.local/evidence/k2-detector-ego.zip`、展開物を索引指定先に置く。ZIPのハッシュと索引の21,057ファイルのサイズとハッシュを照合する。作業用の同一ボリュームに一時ハードリンクを作成する。

## Kaggleで再実行する

1. [017の手順](../017/README.md#新しい環境で追試する)で `assets` を作成。モデルは配布元からダウンロードし内容を検査する。ノートブックは非公開。第三者は自分のアカウントの資材を用意できる。
2. [各バッチ](records/)の `source.py.gz` が当時送信したスクリプト。展開したバイト列を同じフォルダーの `submission.json` の `code_sha256` で照合し、スクリプト形式で実行する。これは後から改訂した生成器でも当時の版を特定するための記録。チェックアウト先は[固定のコミット](https://github.com/TakashiSasaki/SceneGraph/tree/89ca9dfaa62dc8f3375539816b03364e0fa189ae)。ネットワークが必要。
3. 先にデータセットごとの `inputs` をCPUで実行する。DINOには017の資材と対応する `inputs` の成功版を添付する。GPU版には実際に認識されたT4またはL4が必要。選択画面と `enable_gpu` の記録だけでは判定しない。最初のL4限定試行ではT4が2基割り当てられ、計測前に意図どおり失敗した。L4の実測値は得ていない。
4. 新しいIDで作成する場合は `prepare.py` を使用する。下の例では `USER`、2つの入力のスラッグ、版番号、`HASH` を自分のものに置き換える。HASHはCPU実行結果の `outputs.index_sha256`。この生成器は送信せず `.local/018/<ID>/` にコードとリクエストを作る。EgoVizは `media-ego`、`ego-dino-sample`、`ego-dino-rest` を使う。

```powershell
python -B -X utf8 experiments/018/prepare.py media sg018-tum-inputs-replay --owner USER --shape None
python -B -X utf8 experiments/018/prepare.py dino-sample sg018-tum-sample-replay --owner USER --shape NvidiaL4X1 --parent USER/ASSETS/1 --parent USER/INPUTS/1 --media-run sg018-tum-inputs-replay --media-sha256 HASH
```

GPUごとに独立した作業領域を用意し、同じモデルを保持して収録ごとに実行する。検査プロセスにGPUは見せない。処理時間には最初のモデル読込が含まれ、別の区分と検査が並行する。1台あたりの速度、2台合計、バッチ全体の経過秒を区別する。異なるGPU・OS間の出力が常にビット一致するという前提は置かない。

## DINOの推論記録と検索の照合

保存した区分ごとの情報は `records/<実行ID>/job-XXXX.json`。生成済みのZIPは `archives.py` で一覧と検査ができる。引数には推論側の工程番号を選ぶ。オフラインの検査は `--offline --cache ディレクトリ`、新しい作業ツリーで原台帳を戻すには `--install` を付ける。インストール先に既存ファイルがあれば停止する。モデルの重みは同梱しない。

```powershell
python -B -X utf8 experiments/018/archives.py
```

DINOの検索は各コマの入力・出力を検査してから、同一収録のK2・equal・rest・shuffleをまとめて `frame_mix/lookup.py` の保存と再読込を行う。K4は順序を変えた新規推論。使用した台帳を合流後のVLM記録と取り違えないこと。

検索用CPUバッチは `lookup-tum` または `lookup-ego`。対応する動画の準備バッチと、同じデータセットのDINOの2バッチ（sample、rest）の出力を添付する。後者の指定にはそれぞれ `--detector 実行ID=結果JSONのSHA256` を使う。K2は配布時点の検出専用ZIPを使う。結果は `experiments/016/frame_mix/reports/<収録名>/D/`。各収録22行の `metrics.tsv` と `answers.json.gz` が検索集計と個別回答、`origins.json.gz` は出典、`repeat.tsv` は同一画像のK2とK4の照合。K4は時間に沿った追跡を行わない。K2とK4で順序の効果だけを調べるときは双方で `independent` を比較する。K2とK4の実行環境の違いも記録する。

**箱の対照実験を再現するには**　[元の20条件](../016/frame_mix/reports/control/D/)に使ったファイルは `016-inventory.zip` 内の `box-k2-v1` と `box-gap-v1`。016の環境で次の2行を実行する。Gitの索引に登録済みのコードと公開ZIPから一時ディレクトリを作り、GPUを使わず照合する。

```powershell
python -B -X utf8 reproduce/restore.py --download-only --cache .local/evidence 016-inventory
python -B -X utf8 experiments/018/control.py
```

2026年12月30日の追試で、現行の `box-k2-v1` では各集計・回答・由来が一致した後、`proof.json` だけが不一致。後日追記した4つのログ（artifacts、attempts、predictions、tasks）が原因。公開時点の2台帳、計13,135ファイルに戻した結果、集計と証拠がすべて一致した。確認したダイジェストは `7d472481f57d66e8aabb820554aaf1835f0c61a7b724aa07235959e2c6ca159e`。この確認は追加の完了工程には数えない。

## 段階認識の準備と再開

[R1の段階認識](../016/frame_stage/)は候補を抽出し、同じ候補から全景と局所の2条件を検査する。最初の比較はTUMの同じ机を撮ったK2の89枚、工程938と944を予定。QwenとGemmaで、時間が提案・領域・関係のどこにかかるか、領域の分割回数と生成上限への到達がどの程度影響するかを比較する。2台なら別のGPUへ割り当てる。生成上限4,096、コンテキスト8,192、温度0、シード20261208、入力順序、再利用禁止と判定処理を維持する。Linux用に実行バイナリとライブラリを変更し、アーカイブとバイナリのハッシュを確認する。PC版と同一実行環境とはみなさない。

時間制限をまたぐ区分は、先に処理したコマと試行台帳を保持し、前回のZIPで完了したコマを飛ばす。新規コマの受付を止め、実行中のコマのための時間を確保する。さらに時間が必要ならモデル問い合わせの間で中断する。部分結果は検証されても全体の工程数には足さない。

同じ1枚の処理中に2回以上の中断があった場合も、1組以上の確定済み画像があり、今回のサーバーで新しい応答を保存した場合に限り、その進捗を引き継げる。再開前後の台帳を突き合わせて追加の呼び出し件数を確認する。この区間では「新たな完了画像ペアが0、モデル呼び出しが1件以上」となり得る。全景と局所の両方が確定するまで完了画像数は増えない。

2026年12月30日、元のCPUテスト10件に加えて、以下の追加テストを用意した。再開のテストでは14条件の登録を照合し、2枚のうち1枚を処理した後と、2枚目の処理途中で中断・圧縮・復元・再開する経路を2モデルで確認。過去の試行ログを保持し、ZIPへの1バイトの追記を拒否した。検索用テストは112区分と448工程の対応を検査し、89枚分の模擬応答を使って全景・局所ごとに保存と再集計を試す。模擬応答を使ったテストを実GPUでの速度・品質の証拠には含めない。

```powershell
$env:PYTHONPATH = (Resolve-Path experiments/016/.local/video).Path
python -B -X utf8 experiments/016/frame_stage/test_stage_packets.py
python -B -X utf8 experiments/018/test_stage_resume.py
python -B -X utf8 experiments/018/test_stage_assess.py
python -B -X utf8 experiments/018/test_stage_limits.py
```

### 残りのGPU枠で途中から再開する場合

`prepare.py` の `--short-resume` は検証済みの未完了の工程を1〜2件だけ指定した場合に使う。通常時の時間設定は変更しない。各工程で少なくとも1枚の全景・局所の対が保存済みであること、同じ動画と前回の実行ID・出力ハッシュを確認する。新規の実験や完了済みの工程は対象外。

実行上限は1,200秒。データの準備を含めて480秒に達したら新しい画像の開始を止め、600秒に達したら個々の処理の区切りで中断する。残る時間で進行中の応答、整合性の検査、保存を終える。キューでの待ち時間は別。途中の画像で止まった場合は、新しく記録された応答があるかを照合し、全景・局所の両方が揃うまで完了画像に加えない。

残り時間がさらに短い場合の `--tail-resume` は、検証済みの未完了工程1つとその継続元1つに限定した。上限630秒、画像を新たに始める期限は準備開始から290秒、個々の処理を始める期限は360秒。最後の応答と検証、保存に充てる時間には起動時のチェックアウト分も影響する。先行した記録は保持し、新しい応答が1件も無ければ進捗として採用しない。

### 段階認識の追試

#### 保存したグラフから検索結果を再計算する

[replay_staged.py](replay_staged.py) は Git に収めたグラフ、質問、時刻を使い、016の検索処理で回答の全文、1位候補の最終観測時刻、集計値を照合する。投入順の実験では同じ画像の K2 と K4 を別々の推論から読み、ノードと関係の一致表も検査する。016の Python 環境を使う。GPU・動画・モデル・追加の ZIP は不要。

```sh
python -B -X utf8 experiments/018/replay_staged.py 938 1363
python -B -X utf8 experiments/018/replay_staged.py
```

最初の例はTUM机のQwenで、通常順と順不同を含む計180件の回答を確認する。引数を省略すると、[完了表](completed.tsv)に検索と再計算が登録された段階認識の全区分が対象になる。回答数には同一質問への複数の方式・条件の回答が含まれる。再計算で一致しても、現物の場所が正しいことまでは分からない。

元の応答のハッシュ値は各検索の `sources.json.gz` から読み、フレーム、観測時刻、画像ハッシュ、実行名、タスク、保存先、成否をグラフと照合する。元の応答データからハッシュを計算し直す場合は、次の ZIP の検証を使う。

#### 元の推論記録から検証する

公開後のZIP一覧と検索可能な区分は以下で確認する。結果が未公開の区分は一覧に出ない。

```powershell
python -B -X utf8 experiments/018/stage_archive.py
python -B -X utf8 experiments/018/stage_assess.py
```

一覧の工程番号を引数に加える。たとえば938の全件が公開された後は `stage_archive.py 938` が対応するZIPを1個取得し、モデル識別情報、実際のGPU転送層数、試行、HTTP応答、出力グラフとハッシュを検査する。部分出力には `--run 実行ID` を指定する。同じ区分の再開前・再開後のZIPは累積データである。保存先は実行IDごとに分ける。`--offline` は取得済みのファイルだけを使用する。

段階認識の検証で、ほかの実行に残す空き容量を指定できる。従来の既定値は5,120 MiBで維持した。必要に応じて `stage_archive.py` と `stage_assess.py` に `--reserve-mib` を指定する。新規ZIPの受け取りと検索用ファイルの展開を別々に見積もり、その時点の空き容量を調べる。ZIP取得時には圧縮後のサイズ、展開時には対象ファイルの展開後のサイズを用い、ファイルごとに4 KiBを加え、さらに指定した余裕を確保する。ほかの処理による使用量の変動や、後から生成する報告書の分も考慮して値を選ぶ。既にZIPを持っている場合は `--offline` を加える。

```sh
python -B -X utf8 experiments/018/stage_assess.py 1070 --reserve-mib 256
```

この例を新規の一時キャッシュで検証した。EgoViz工程1070の公開ZIPから2,362試行と164件の記録を確認し、工程1072〜1075の検索4件について、元の報告書と照合できた。元の推論をやり直した回数には含めない。空き容量が不足した場合に、展開前に検査が止まるテストは [test_stage_assess.py](test_stage_assess.py) にある。

検索結果の公開後に `stage_assess.py 938` を実行すると、CPUで940〜943の4工程を独立した作業ディレクトリに再現する。016のPython環境とGitが必要。保存済みの回答、最後の観測時刻、出力元、集計値を照合する。検索で上位候補が得られた件数は、正解場所を確認した件数とは区別する。

### 画像の投入順を変えたときに応答は一致するか

[stage_repeat.py](stage_repeat.py) はK2と、同じ画像を順不同で新たに推論したK4を、フレームID、処理段階、タスクID、試行番号で対応させる。同じ時刻、画像SHA-256、モデル、条件であることを検査する。1画像から複数回の要求が派生するため、応答数と独立な画像数は異なる。

両工程が完了したら `python -B -S -X utf8 experiments/018/stage_repeat.py 938 1363` で累積ZIPを取得し、入力JSON、送信データ、生成本文、終了理由、トークン数、成否、HTTP応答全体を別々に照合する。取得後は `--offline` が使える。全件記録の生成には保存側で `--record` を指定する。Gitでの検証は試行ごとの対応と集計まで。生成本文の一致を第三者が確かめる場合は元のZIPを使う。

途中経過は `--k4-run sg021-tum-q-20270101-f1` で再現できる。K4で処理済みの75枚、1,422要求はすべてK2と同じ生成本文だった。時刻などを含むHTTP応答全体の一致は0件。K2側だけの316要求はこの段階では未比較。片側の出力がない場合や本文を取得できない場合を一致として数えない。両側の失敗が同じ場合もあるため、正答数や認識できた件数には置き換えられない。

時間を分析する場合は `stage-times.tsv` の `new_` 列を使う。前回分の応答とグラフが変更されていないことを確認し、新たなモデル呼び出しだけを集計する。途中の1コマで呼び出しを終えた場合、コマの完了と一部の処理時間が異なる行に載る。個々の呼び出しは `records/実行ID/calls-工程番号.tsv.gz`、グラフは `graphs-工程番号.jsonl.gz` に累積で記録する。完了台帳では推論に継続分を含む全実行秒数、検証に全件を再検査した最後の時間を記録する。部分検証・準備・待機は別に扱う。

打ち切りを区別するため、`context-工程番号.json` に実際のサーバーのコンテキスト上限とHTTPエラーの識別情報を保存する。`new_at_limit` は4,096トークンを出した件数で、`new_repeated` はそのうち周期的な末尾があった件数。`new_context_limit` は4,096未満で長さによる終了となり、入力と生成の合計がコンテキスト上限に一致した件数。`new_prompt_overflow` はHTTP 400かつ入力長が記録された上限を超えていた件数。判別できない打ち切りとその他のHTTPエラーは別列に残す。実例は[段階認識での速度と打ち切りの内訳](RESULTS.md)に記載。
