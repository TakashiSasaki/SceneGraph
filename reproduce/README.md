# 公開版の追試

[直接生成3,088件を本文で比較](inventory/direct-replies/README.md) ／ [同じ応答を画像や要求に照らして再検算する](DIRECT_REPLIES.md)

[Qwen・Gemma・DINOのグラフを同じ画像で比較する](inventory/response-time/GRAPHS.md) ｜ [17実行の時間を調べる](inventory/response-time/README.md) ｜ [上限到達を検知する](inventory/response-time/PREFIX.md)。原画を復元する前でも、方式ごとの枠や関係と生成結果を確認できます。

[合成図288枚で物品を拾う](inventory/diagram-series/README.md) ｜ [収納先との関係](inventory/diagram-series/LINKS.md) ｜ [どこで名前や経路が欠けるか](inventory/diagram-series/SEARCH.md)。公開した検出配列から再計算でき、画像を含む比較画面をオフラインでも開けます。

[箱の動画で収録時の1枚・8枚・60枚を比較する](inventory/box-history/control/README.md)と、同じ検出結果から残す枚数を変えた差を調べられます。検索応答と保存した順位はGitだけで再集計できます。元の実行記録と写真60枚を照合する手順もあります。

**[初回は必要なファイルだけ取得する](MINIMAL.md)**。静止画100枚と入れ子収納の再採点、写真2枚の例、1枚の生データの復元とCPUでの再推論を順に試せます。

**[過去の画像、検出配列、生応答、実行ログの復元と動画の検算](ARCHIVES.md)** ｜ [必要なファイルのサイズ・SHA-256](assets.json) ｜ [出典と加工内容](RELEASE.md)

このページではGitだけで試せる再採点、2枚の推論例、CPUとGPUでモデルを動かす手順を説明します。実験用PCのフォルダーや認証情報は必要ありません。

[静止画40枚の出力順とDINOの比較](order/README.md)もGitの記録だけで再採点できます。44通りで指定した関係の向き、獲得・喪失した画像、同じ試行の再利用を照合します。

[公開動画の検出と最終目撃](../experiments/016/perception_valid/RESULTS.md)と[出し入れの6条件](../experiments/016/perception_eval/individual/RESULTS.md)の明細は、標準ライブラリだけで集計を確認できます。軽量クローンでは `Get-Content -Encoding ascii reproduce/sparse-video-pairs.txt | git sparse-checkout add --stdin` で明細を追加し、`py -3.12 -B -X utf8 -S reproduce/video_pairs.py` を実行します。

[動画50本の再採点](PERCEPTION.md)では、動作の6条件、最終目撃の順位、時刻表と参照注釈もGitから照合できます。

## 予測した物体と関係をCPUで採点し直す

Gitに含めた[予測グラフ](graphs/)から検出した物体、関係、向きを採点し、1件ごとに[015の記録](../experiments/015/measurements/)と[016の記録](../experiments/016/scope_grid/reports/)に照合します。Python 3.12で実行します。依存ライブラリの導入後、この検算はオフラインで動作します。GPU、モデル、元の実験を実行したPCのフォルダーは不要です。

```powershell
git clone https://github.com/TakashiSasaki/SceneGraph.git
cd SceneGraph
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r reproduce/requirements.txt
.venv\Scripts\python.exe -B -X utf8 reproduce/check.py
```

macOSやLinuxでは、仮想環境を `python3.12 -m venv .venv` で作成し、最後の2行の実行ファイルを `.venv/bin/python` に置き換えます。動作を検証した環境はWindows x64、CPython 3.12.16です。

|対象|採点を確認する単位|2026年12月21日時点の期待値|
|---|---|---|
|[015 開発用](../experiments/015/RESULTS.md)|40枚 × 36方式|1,440件一致|
|[015 独立画像](../experiments/015/replication/INDEPENDENT.md)|60枚 × 36方式|2,160件一致。B-JGD-PQで指定した関係17枚、うち逆向きも出た4枚|
|[016 入れ子収納](../experiments/016/scope_grid/RESULTS.md)|1配置6枚、検算済み24実行|432/432グラフ、完成44、種類・位置・向きが合う直接の関係0|

[check.py](check.py) は引数 `015`、`016` で片方だけを実行できます。不一致では終了コードが0以外になります。端末への表示は015の5方式に絞り、全36方式で物体の回収数、両端、正方向、逆方向、辺の数を検査します。015は画像ごとに指定した一つの正例を用いており、出力した全関係の適合率は分かりません。016は未完成のグラフも分母に残しています。

[中身の観測を1件ずつ比較する](CONTENTS.md)場合は `python -B -X utf8 -S reproduce/check_items.py --pairs` が使えます。候補、途中出力、正式採点の各段階で、単体とDINO併用の両方、片方だけ、どちらも一致しない観測を数えます。この集計は標準ライブラリだけで動きます。

## 元の記録との対応

[書き出しコード](export_graphs.py)は015で元の試行台帳から採用された候補集合と各方式の辺を取り出します。016は推論の最終出力を元の順序で格納し、解凍した内容のSHA-256を採点時の記録と照合します。再利用した2実行に含まれるOCR等は[登録した範囲](../experiments/016/scope_grid/registration/units.tsv)に従って除外します。参照物体は可視マスクを用いて抽出しています。

ここでの一致は、**保存した予測から得点を再現できたこと**を示します。モデルの推論をもう一度行った場合の一致、動画の追跡、実物の所在の正しさ、人手審査の完了を表すものではありません。

## 生の応答から2枚の例を再現する

最初の手順の仮想環境に、検出枠を選別するためのCPU版PyTorchとtorchvisionを追加します。モデルの重みと追加の実験データは不要です。

~~~powershell
.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
.venv\Scripts\python.exe -B -X utf8 reproduce/examples.py
~~~

[2枚の例](examples/)に画像ごとに10個の検出配列と4回のモデル応答を収録しました。[出典](../experiments/003/ATTRIBUTION.md)に対応する元画像、入力指示、要求のSHA-256、検出スコアと枠、関係、評価を照合します。最初の例には推論後に比較出力の処理を追加しました。2枚目は比較処理を含む版で実行しました。

|開発用画像|確認した内容|
|---|---|
|[1d8e4b82ae2b7cf6](examples/1d8e4b82ae2b7cf6/comparison.json)|GPUとCPUで関係0件が一致。Gemma単独で指定した両端のうち検出できた数はGPUで0、CPUで1|
|[86463a5a7dcb1a69](examples/86463a5a7dcb1a69/comparison.json)|Gemma単独は両環境で「人が帽子をかぶる」を回収。DINO＋Gemmaは両環境で人と帽子を検出し、この関係を回収したのはGPU実行だけ|

## 元の写真からCPUで推論し直す

以下は Windows x64、Python 3.12 用です。リポジトリ直下で実行します。最小の例では、Gitに含めた[実験003の写真](../experiments/003/images.jsonl)を1枚、[元の重みと同じ8ファイル](../experiments/001/results/dino-smoke/model.json)を約0.64 GiB使います。初回はPyTorchなどのダウンロードもあります。

~~~powershell
py -3.12 -m venv .venv
$p = ".\.venv\Scripts\python.exe"
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -m pip install -r reproduce/inference.txt
& $p -B -X utf8 reproduce/models.py D
& $p -B -X utf8 reproduce/cpu_probe.py D --threads 3
~~~

Qwen3-VL-4B-Instruct と Gemma 4 E4B の単独推論、DINOが検出した物体間の関係判定も実行できます。Qwen本体と画像用プロジェクターが計約3.10 GiB、Gemmaが計約5.56 GiBです。両方を使用する場合も1モデルずつ実行します。

~~~powershell
& $p -B -X utf8 reproduce/models.py Q G cpu
& $p -B -X utf8 reproduce/models.py D Q G cpu --verify
& $p -B -X utf8 reproduce/cpu_probe.py D Q G --threads 4
~~~

- Qwenだけなら取得は `Q cpu`、推論は `Q`。Gemmaだけなら取得は `G cpu`、推論は `G`。併用条件は推論に `D Q` または `D G` を指定します。DINOが2個以上の候補を出したときだけ、併用条件の関係判定を呼び出します。
- [取得用コード](models.py)は[Qwen](../experiments/001/results/qwen-4b/model.json)、[Gemma](../experiments/013/model.json)、Grounding DINO Tiny の配布元と固定した版を使用します。llama.cpp b13056のCPU版は[実行ファイル別](cpu-files.json)にも検証します。取得途中は `.partial` に保存し、再実行時に再開を試みます。検証に失敗した既存ファイルを上書きしません。モデル等にはそれぞれの配布元の条件が適用されます。
- [実行コード](cpu_probe.py)は[元の指示と構造化出力](../experiments/015/vision.py)、[候補集合からの関係判定](../experiments/015/graphs.py)、[D00の候補選択](../experiments/015/detector.py)を呼び出します。CPU版は画像符号化用の待ち時間を延長します。ローカルサーバーは空いているループバックポートにだけ開き、実行後に終了します。
- 出力先は `.local/cpu-probe/<新規ID>/` です。画像ID・SHA-256、入力、応答バイト列、サーバー設定とログ、DINOの生配列、評価前の `predictions.json` を保存します。続いて `comparison.json` に元のGPU実行と今回の物体数・関係数・指定した両端と向きの評価を記録します。DINO単独は物体検出までです。
- 既定の写真は `1d8e4b82ae2b7cf6` です。検証時のCPU実行ではDINO 12物体、Qwen単独12物体、Gemma単独5物体を検出しました。単独と併用の4方式とも出力した関係は0件でした。以前のGPU実行と件数は同じでも、Qwenのラベル列やGemmaの参照物体との一致数に差がありました。ハードウェア、計算精度、実行順によって推論結果は変わり得ます。
- 関係も確認しやすい例は `--image 86463a5a7dcb1a69` です。元の開発用40枚でGemma単独とDINO＋Gemmaが指定の関係をともに出した画像を、動作説明のため採点後に選びました。精度の推定には40枚と独立60枚の全件を使います。

## 015の全36方式をCPUで実行する

[CPUで36方式を実行・再開・検査する手順](CPU.md)を用意しました。初期の1枚は元の実験でDINOへの照会10件、Qwen・Gemmaへの要求972件がありました。短い動作例より時間がかかります。検出対象や候補数が変わると、生成する要求数も変わります。[GPU実行時の候補と切り出しを固定して関係判定を比較する方法](CPU.md#gpu試行の物体候補切り出し質問文を固定する)もあります。

## 015の全36方式を別のGPU試行として実行する

Windows x64、NVIDIA GPU、`nvidia-smi`、Gitを使います。GPU用は別の仮想環境にします。CPU診断で取得済みの重みを共用できます。b13056のCUDA 12.4用バイナリと同梱ライブラリも[SHA-256](runtime-files.json)で照合します。

~~~powershell
py -3.12 -m venv .local/gpu-venv
$gpu = ".\.local\gpu-venv\Scripts\python.exe"
& $gpu -m pip install --index-url https://download.pytorch.org/whl/cu124 torch==2.6.0+cu124 torchvision==0.21.0+cu124
& $gpu -m pip install -r reproduce/inference.txt -r reproduce/replay.txt
& $gpu -B -X utf8 reproduce/models.py D Q G runtime
& $gpu -B -X utf8 reproduce/infer.py 015 first --phase smoke --prepare-only
& $gpu -B -X utf8 reproduce/infer.py 015 first --phase smoke
~~~

[実行入口](infer.py)は実験に使ったPC固有のモデルパスをクローン内の検証済みファイルに差し替えます。元の[実験コード](../experiments/015/run_core.py)と同じ実行順を使用し、DINOの処理後にプロセスを分けてGPUメモリを解放します。この例では `experiments/015/runs/repeat-first/` に記録し、完了後 `repeat-score.json` を作ります。過去の採点ファイルは更新しません。

`--prepare-only` は入力の照合と試行の登録までです。推論時は他のGPUジョブの終了後に実行してください。再開は同じ引数、別条件ややり直しは別のラベルを使います。`--phase dev8` は開発8枚、`--phase dev40` は40枚です。1枚でも全組み合わせは多数のペア判定を伴います。推論中の上限到達なども記録されます。Windows上で確認した範囲は、CPUでの実推論とGPU用の設定・入力登録までです。公開用の新しい入口からGPUで全試行を完走した結果は未確認です。

## 箱を撮影した60枚でQwen・Gemma・DINOを比べる

[16方式の比較](inventory/box-history/README.md) ／ [1,280通りの順位](inventory/box-history/SEARCH.md) ／ [応答と前段失敗](inventory/box-history/service/README.md) ／ [元の動画から照合・再推論する](BOX_HISTORY.md)

## 連写の合成図288枚での物品と名前、関係と所在を調べる

[収録済みの条件と比較画面](inventory/diagram-trials/README.md) ／ [推論応答の照合と別の試行](DIAGRAM_TRIALS.md)

## 3D画像の8場面で14方式の検索・撮影角度・収納先の特定を比較する

[画像144枚と日本語240問](inventory/render-v1/refine/README.md) ／ [追加の54枚](inventory/render-v1/refine/views/README.md) ／ [公開ファイルの検算と新しい実行](RENDER_REFINEMENT.md)

## 連写した合成図288枚での出力、関係、検索を追試する

[グラフ14方式の比較](inventory/diagram-trials/verifyG/README.md) ／ [QwenとGemmaに同じ候補を渡した結果](inventory/diagram-trials/verifyG/same-candidates.tsv) ／ [採点・入力の検算と別名の再試行](DIAGRAM_TRIALS.md)

## 静止画38枚でDINOの候補をQwen・Gemmaで再判定する

[8条件での候補の採否](inventory/public-stills/refine/README.md) ／ [23方式の比較](inventory/public-stills/refine/PAIRS.md) ／ [処理時間](inventory/public-stills/refine/service/README.md) ／ [元画像から照合・再推論する](REFINED_STILLS.md)

## 撮影途中の質問を再現する

[全14本・98試行の比較](inventory/deadlines/README.md)では、途中の延べ420問を比較し、終端を含む15,680件の順位を再現できます。[追試手順](DEADLINE_ALL.md)には、同じ切り出しの再計算と順位の関係も含めました。

[先行した机2本と箱1本](inventory/deadlines/first/README.md)から、時点ごとのコマ、先頭の時刻、同点の違いを確認できます。[追試手順](DEADLINES.md)は保存済みの全順位の照合、画像の復元、E5とSigLIPの再計算に分けました。

## 中央の1枚、毎秒の記録、変化周辺を足した履歴を比べる

[動画14本の検出記録と検索](K2.md)で、同じ質問について候補が増えた回数と時刻が新しくなった回数を区別できます。[比較画面](inventory/k2-detection/view.html)は単独で開けます。

## 物品と収納先の向き・検索順位・過去の記録を照合する

[各8枚の3試行](PILOTS.md)で、合成図194物品の親子関係、実写8収録の80問、1収録の過去のフレームを調べられます。[合成図の比較画面](inventory/diagrams/view.html)は単独で開けます。

## 静止画38枚の中から1枚を指定して「どこ」を調べる

[原画で比較する手順](inventory/public-stills/README.md)では、Qwen・Gemmaの記述と直接生成、DINOの全景・単語別・分割を含む15方式を比較できます。検出できた物が同点で下位に残る例、検索で名寄せされた例、正常に生成を終えても空だった例を分けています。Git のみの採点、配列からの復元、GPUでの新しい推論に対応します。

## 収納の静止画24枚と、写真をまたぐ検索の追試

[DINOの検出456件から物体と辺を再構成する手順](cases/location/detector/README.md)を用意しました。24枚を使ったこの検算に必要な配布資料は約32.6 MiBです。[軽量な手順7](MINIMAL.md#7-写真を指定せずに24枚から探す)を使うと、写真をまたぐ検索の再集計と、根拠の画像・物品の枠を確かめる2画面も利用できます。

[収納物の検索](../experiments/016/still_storage/search/across/README.md)はGit内の保存結果だけで再計算できます。実写16枚と合成8枚を使い、指定の物体・収納先・経路が合うかを判定します。54方式×24枚の1,296グラフのうち、正常951、前段失敗313、形式不適合17、途中終了15件です。検索範囲4通り、手掛かり3通り、並べ方3通りで、計46,656件の対象ごとの評価と集計を比較します。実写の一部は仮注釈で、照合できなかった経路の人手確認が残っています。

~~~powershell
.venv\Scripts\python.exe -m pip install -r reproduce/requirements.txt
.venv\Scripts\python.exe -B -X utf8 reproduce/storage.py
~~~

## 001から014の記録を確認する

[初期の監査と集計](early.py)は、実験001の保存ログを実験002で監査し直し、003〜013の検証または集計と、014の[全方式の集計](../experiments/014/RESULTS_v2.md)を実行します。元のスクリプトが出力するJSONやMarkdownをメモリ上で既存ファイルと比較するため、公開済みの記録は変わりません。Python標準ライブラリで動きます。特定の実験だけを選ぶ場合は `014` などを末尾に追加します。001のモデルを再び動かす手順は[当時の記録](../experiments/001/REPRODUCE.md)にあります。

~~~powershell
.venv\Scripts\python.exe -B -X utf8 reproduce/early.py
~~~

## 015の開発40枚で出力の順序を変えて再推論する

[項目順を変える44通りの試行手順](order/REPEAT.md)では、元の条件で使った物体候補と切り出しを復元し、モデルを起動する前に全27,309件の要求台帳を照合できます。新しい推論の記録先は元の実験と分けます。

## 014の候補ペア、015の独立60枚、016の入れ子収納を別試行として推論する

上のGPU用仮想環境とモデル、[復元手順](ARCHIVES.md)を用意し、各試験を個別に選びます。保存先のラベルを使い回さず、同じ試行の再開にだけ同じラベルを使います。

~~~powershell
& $gpu -B -X utf8 reproduce/repeat014.py pairs-check --prepare-only
& $gpu -B -X utf8 reproduce/repeat014.py pair-one --smoke
& $gpu -B -X utf8 reproduce/repeat014.py pairs-all

& $gpu -B -X utf8 reproduce/restore.py test-images
& $gpu -B -X utf8 reproduce/infer.py 015 holdout --phase test

& $gpu -B -X utf8 reproduce/restore.py render render-r22
& $gpu -B -X utf8 reproduce/infer.py 016 nested --model Q --tiles 0 --depth 0 --prepare-only
& $gpu -B -X utf8 reproduce/infer.py 016 nested --model Q --tiles 0 --depth 0
~~~

- [014](repeat014.py)は004のQwenの候補集合を固定した比較です。全体版は40枚、1,102ペアで、元の指示と上限4,096トークンを使います。Gemmaのパスを調整した試行別コード、入力と出力は `.local/repeat-014-<ラベル>/` に分離します。小さな試行では先頭1枚・1ペアだけを使います。初期比較で使った[Qwenの2B版](../experiments/001/results/qwen-2b/model.json)は `reproduce/models.py Q2` で別に取得できます。
- 015の `test` は[独立60枚](../experiments/015/dataset/README.md)です。新規推論では、元の実行の応答を復元する必要はありません。
- 016は[1配置6枚の比較](../experiments/016/scope_grid/RESULTS.md)です。`--model Q` または `G`、初期タイルの有無は `--tiles 1` または `0`、再分割の深さは `--depth 0`、`1`、`2` です。0.20で領域と候補を決め、同じ検出値から0.30に残る候補を再構築して関係を判定します。出力先は `experiments/016/runs/repeat-<ラベル>-b20/` と `-b30/` です。
- 確認範囲は014の入力・コードの準備、015と016の登録、保存された検出値から016のしきい値を変更した際の6枚分の候補集合と採点の一致までです。上の長時間のGPU推論は新しい実行入口から完走させていません。
