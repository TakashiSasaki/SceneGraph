# 実験022　同じ画像と質問でColab T4と手元のRTX 4070 Laptopを比較する

[同一入力での実測結果](RESULTS.md) ｜ [実験015の設定](../015/) ｜ [実験017のPC側の照合](../017/README.md) ｜ [本実験の実行記録](../021/README.md)

調べたいのは、収納写真を処理するときに待ち時間がどこで生じるか。1件の短い関係判定と、写真全体からシーングラフを作る1回の生成を分けて測る。Kaggleでの実測は実験017に置いた。ここで比較するGPUは各1枚。

## 並行稼働した時間を公開記録だけで再計算する

リポジトリのルートで次を実行する。クラウドのアカウント、重み、GPU、`.local` は使わない。集計は[測定後に追加した分析](RESULTS.md#colabを併用すると全体でどれだけ進むか)で、同じ要求を両機に送った実験とは対象が異なる。

```sh
python -B -X utf8 -S experiments/022/long_runs.py
python -B -X utf8 -S experiments/022/overlap.py
python -B -X utf8 -S experiments/022/test_overlap.py
```

[overlap.py](overlap.py) は工程482の開始・終了時刻、610・613の終了時刻と所要時間、Colabでの追加試行の終了時刻と所要時間を使う。613は[13,778試行目までの中間記録](../018/records/pc-613/prefix/)を連番とハッシュで検査する。Kaggleの先頭部分は順序と内容が完全一致することを確認した上で引く。各試行を計測窓に切り詰め、同じ機器で重なる時間を一度だけ数える。

`overlap.tsv` の `both_s` は同時処理時間、`pc_decode_est_s` は追加した全出力のPC換算、`pc_ok_decode_est_s` は正常終了だけの換算。後者の2つを `wall_s` で割ると、観測時間に対してどれだけの生成を分担したかを見積もれる。`pc_joint_est_s` と `pc_pair_est_s` は代替の換算法。これらの推定値は加算しない。実験条件や割当GPUの変更は行わない。

## Colabで測る前に固定した手順

PC側の実測は2026年12月15日の実験015 `dev8-v1`。Windows版とLinux版のllama.cppは同じビルド `b13056-d7e1e799b`。Qwen3-VL 4B Instruct と Gemma 4 E4B it はいずれもQ4_K_M。画像投影モデルを含む4ファイルのSHA-256、画像と質問・スキーマを含むHTTP要求のSHA-256を照合する。設定はコンテキスト8,192、出力上限4,096、temperature 0、seed 20261208、repeat_penalty 1.0、推論モードoff、1スロット、プロンプトキャッシュなし。

|測る処理|1モデルあたりの入力|PCのQwen|PCのGemma|
|---|---|---:|---:|
|物体ペアの関係判定（主比較）|8枚から各8組、計64件|35.756秒|41.891秒|
|画像全体から物体と関係を同時に生成（追加比較）|同じ8枚の全景を各1回|43.578秒|35.861秒|

1. 主比較は実験017と同じ選択規則を使う。画像ごとに2モデル共通の物体ペアを要求ハッシュで重複除去して昇順の先頭8組を採る。最初の写真の9組目で両モデルを1回ずつ準備する。準備の2件は時間比から除く。PCにも集計対象に各サーバー初回の要求はない。
2. Colabは専用T4にQwenとGemmaを両方載せる。全層がGPUにあることをサーバーログで確認する。要求は1件ずつ送る。処理順は写真2枚ごとにQwen先行とGemma先行を入れ替える。主比較の後、同じサーバーを使い、元の `joint` 16件もすべて測る。PCはモデル別に順次実行されていた。
3. 主指標は各マシン内でのHTTP応答時間の合計と、Colab合計秒数をPC合計秒数で割った速度比。1より大きいほど同じ仕事をPCが速く終えた。初回起動、重みのダウンロード、ファイル回収を除く。準備時間、ウォームアップ、ブロック経過時間は別に記録する。
4. 画像の処理を含むプロンプト評価時間、生成時間、HTTP時間から両者を引いた残りを示す。残り時間にはリクエスト処理やサーバーの待ち時間などが含まれうる。生成速度は合計出力トークン数を合計生成秒数で割る。呼び出し別速度の単純平均は使わない。
5. 全件を主集計とし、回答文・入出力トークン数がすべて一致した要求だけでも計算する。出力が変わる場合にかかる時間と、同量の出力を処理する速さを区別する。各写真を1枚ずつ除いたときの比も残す。画像8枚で、同じ写真から複数のペアを採っている。機種の一般性能や精度の優劣までは推定できない。

## 既存の本実験から見た生成速度

[集計表](long-runs.tsv)は2027年1月1日の比較開始時点で固定した。PCはEgoVizの工程477（8動画915枚）と箱の動画の工程482（510枚）。ColabはTUM机上動画の工程1363のg1までと工程944のf2まで。Kaggleで処理済みの先頭部分は行の一致を確認してから取り除いた。2台の入力や工程、出力量が異なるので、下表の比にはデータの違いも含まれる。

|モデル|PCの計測件数|PCの生成速度|Colabの計測件数|T4の生成速度|PC / T4|
|---|---:|---:|---:|---:|---:|
|Qwen|5,503|67.25 tok/s|1,418|49.67 tok/s|1.35倍|
|Gemma|5,217|57.01 tok/s|684|44.57 tok/s|1.28倍|

ColabのGemmaは686回試行し、うち2回は約240秒で失敗しトークン計測値がない。失敗は試行時間に含めた。4,096トークンに達した行には反復もあり、正常な完了や同じ質問を意味しない。特にColabのQwenで上限まで生成したのは4件だけだった。

## 起動時の待ち時間

同じ時点で固定した[実行区間の内訳](intervals.tsv)と[起動時間の集計](overhead.tsv)。PCはモデルごとに4回のサーバー起動、ColabはQwen 8区間、Gemma 11区間。初回の待ち時間は、サーバーが起動するまでと、起動後に最初の入力を処理する時間に分ける。

|実行条件|区間数|サーバー起動の中央値|初回のプロンプト評価の中央値|
|---|---:|---:|---:|
|PC、Qwen|4|5.38秒|1.56秒|
|PC、Gemma|4|11.05秒|0.63秒|
|新しいColab VM、Qwen|5|100.09秒|143.22秒|
|同じVMで同じ工程を再開、Qwen|3|15.59秒|1.17秒|
|新しいColab VM、Gemma|5|132.02秒|152.47秒（計測できた3件）|
|同じVMで同じ工程を再開、Gemma|5|27.64秒|1.32秒|

Gemmaの新しいVMでは2件が初回要求でタイムアウトした。初回プロンプト評価の中央値には両方とも入っていない。QwenからGemmaに切り替えた1区間は別に集計した。再開時もモデルサーバーは起動し直している。各中央値は別の分布なので、その和は実測の中央値にはならない。

[PC初回8件](first-pc.tsv)は各サーバーの最初の応答から再取得した。初回の画像や要求はマシンごとに異なる。プロンプト評価には初回だけの準備が含まれる場合がある。各カーネルのコンパイル時間は計測していない。

起動時間の合計は、PCのモデルサーバー稼働時間のうちQwenで0.06%、Gemmaで0.18%。Colabの推論工程のうちQwenで3.21%、Gemmaで3.34%だった。Colabの `server_run_s` は [run_stage の実行区間](../018/stage_lane.py)で、入力の読み込みや記録も含む。`worker_s` は環境準備、ダウンロード、検証、ZIP作成を含む。後者で出力トークン合計を割るとQwen 36.65 tok/s、Gemma 37.58 tok/s。割当待ち、回収、次の投入までの空き時間は含まない。PCとは処理内容・計時区間が違うため、固定入力の速度比とは分ける。

## Colab L4との比較用の追試手順

2027年1月2日に追加。**同一条件のL4の処理時間は未測定**。[実験020](../020/)のL4はJAX・BF16で短く答える10枚、ここではllama.cpp・GGUFでシーングラフを生成する。両者の秒数からGPUの速度比を求めない。

L4の割当があるときは、下記の1行目で専用コードを作成できる。この操作だけではVMを起動しない。新しい実行IDを指定し、[下のT4の手順](#検証と追試)の機種をL4に、IDを新しいものに置き換えて実行し、6ファイルを回収する。2行目は回収後に手元で実行する。クラウド上の推論には別途計算ユニットを消費する。

```console
python -B -X utf8 -S experiments/022/make_speed.py sg022-fixed-l4-replay-01 --accelerator L4
python -B -X utf8 -S experiments/022/compare_gpus.py .local/022/sg022-fixed-l4-replay-01/remote
```

- 基準は[公開済みT4](records/sg022-fixed-20270101-a3/)。追試は実機名、GPU数、ログ、重み、実行ファイル、要求のハッシュと順序、応答、出力トークン数、GPUに載った層数を検査する。外部で取得した6ファイルだけでは割当や転送履歴の完全性は検証できない。
- 最初の表で起動、取得、準備、ウォームアップと総時間を確認する。GPUと同時にCPU、ドライバやライブラリが変わる場合がある。次の表はウォームアップ2件を除き、全景16件（direct）と関係判定128件（serial）を分ける。Qwen、Gemma、合計のそれぞれについて、全件を主比較、出力テキストと入出力トークン数も揃った部分集合を補助比較にする。一致例がなければ補助行は省略する。
- `l4_speed_ratio` は同じ要求群のT4のHTTP所要時間合計をL4の合計で割った値。1超ならL4が速い。`l4_faster` はL4が速かった件数。処理時間に加え、生成量、正常件数、生成中のトークン毎秒も確認する。8枚の一回の計測から長尺映像全体の速度を断定しない。
- `python -B -X utf8 -S experiments/022/test_compare_gpus.py` はT4原本と計算テスト用の数値だけを使う。テスト用の数値を実測には含めない。

## 検証と追試

リポジトリのルートでPython 3.11以上を使う。検証には標準ライブラリだけを使う。実験017のKaggle実測をテスト用の入力に使っており、テストの秒数をColab実測に転記しない。

```console
python -B -X utf8 -S experiments/022/test_compare.py
python -B -X utf8 -S experiments/022/compare.py
python -B -X utf8 -S experiments/022/outputs.py
python -B -X utf8 -S experiments/022/long_runs.py
python -B -X utf8 -S experiments/022/intervals.py
```

元の応答バイト列と照合するには、[パッケージ一覧](../../catalog/packages.tsv)で公開している3つのZIPを取得する。公開済みの実験017の照合結果に加え、画像・プロンプト・出力・サーバー時刻を検証する。

```console
python -B -X utf8 -S reproduce/restore.py --download-only --cache .local/evidence dev8-v1-raw dev8-v1-records dev8-v1-crops
python -B -X utf8 -S experiments/022/compare.py --archives .local/evidence
python -B -X utf8 -S experiments/022/outputs.py --archives .local/evidence
```

PC初回の計測値を元の応答から照合するには、[工程477](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-018-pc-477)の `ego-k2-v1-vlm.zip` を `.local/018/pc-477/` に、[工程482](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-018-pc-482)の `box-gap-v1-vlm.zip` を `.local/018/pc-482/` に置く。

```console
python -B -X utf8 -S experiments/022/intervals.py --archives .local/018
```

自分のT4で再測定するときは、次のコマンドに新しいIDを与える。実行コードと要求設定が `.local/022/<ID>/` に生成される。コード生成だけではColabに接続しない。

```console
python -B -X utf8 -S experiments/022/make_speed.py sg022-fixed-replay-01
```

1. 専用のColab T4で `source.py` を `/content/<ID>.py` として転送し、`request.json` のSHA-256とサイズを照合する。インターネットに接続でき、CUDA対応のPyTorch、Pillow、requests、Git、GNU timeoutがある環境で実行する。計算ユニットを消費する。モデル等の固定ファイル約10.8 GBに加えて展開用ディスクが必要。
2. `/content` で `PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 timeout -k 45s 2100s python3 -u -B sg022-fixed-replay-01.py` を実行する。標準出力と標準エラーをまとめて `worker.log` に保存する。モデル、ランタイム、元の要求は固定した公開元から取得され、ハッシュが異なれば停止する。
3. 終了コード、ログ末尾の `RESULT` と結果ファイルのSHA-256を確認する。出力先は `/content/<ID>/`。応答の回収が済んだら専用ランタイムを解放する。別の実験が動いているランタイムは解放しない。

自分で測った結果は、`result.json`、`pins.json`、`trace.json`、`responses.b64.gz`、`direct.json` と `worker.log` の6ファイルを1つのフォルダーにまとめて照合する。

```console
python -B -X utf8 -S experiments/022/compare.py --replay .local/022/sg022-fixed-replay-01/remote
```

`--replay` は新しい計測データを読み取り、元のPCとの比較表を画面に表示する。実行時に転送したコードと日時、VMの割当情報までは検証できない。公開記録を検証する通常モードでは、これらの照合に加え、公開された集計表を再計算しバイト単位で比較する。

実験018の工程数には加えない。2027年1月1日の最初の専用T4の追加割当は成立せず、進行中のGemma区間が終わってから1台で測定した。割当失敗や準備段階のプログラムには推論時間を与えない。
