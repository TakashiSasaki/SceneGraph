# 生成上限に達した応答は、処理時間のどれだけを占めたか

[同じ画像でのグラフ比較](GRAPHS.md) ｜ [反復を早く検知できるか](PREFIX.md) ｜ [全体](total.tsv) ｜ [方式別](methods.tsv) ｜ [実行別](runs.tsv) ｜ [実行と方式](conditions.tsv) ｜ [応答ごと](calls.tsv.gz)

**実験016の17実行で、2,705応答のうち323件が4,096トークンの上限に達しました。** これらの要求に使った時間は計19,559.90秒、全応答38,051.82秒の51.4%です。応答を返した66回のサーバー起動で受付開始までの待ちは計384.69秒でした。ここでの時間は、失敗しなければ実際に節約できた時間を示すものではありません。

## どの方式で長くかかったか

[同じ424枚](paired.tsv)すべてに説明文とグラフをそれぞれ求めました。Qwen は Qwen3-VL-4B-Instruct、Gemma は Gemma 4 E4B it で、どちらも Q4_K_M。サーバーの記録は `b13056-d7e1e799b` です。

|単体での要求|応答数|上限到達|全応答の秒数|上限到達に使った秒数|時間の割合|
|---|---:|---:|---:|---:|---:|
|Qwen 説明文 R0-Q|424|139|9,014.13|8,157.83|90.50%|
|Gemma 説明文 R0-G|424|1|2,572.53|66.43|2.58%|
|Qwen グラフ R1-Q|424|121|7,994.83|7,224.70|90.37%|
|Gemma グラフ R1-G|424|49|7,871.88|3,350.88|42.57%|

Qwen は両形式で応答時間の約9割が上限に達した要求に集中しています。Gemma のグラフ生成では形式不正が253件あり、別に2,952.80秒かかりました。Gemma の説明文で時間が短いことを、そのままグラフ生成の優劣には使えません。

## 何の時間を足したか

- [取得元の一覧](sources.tsv)で、R0・R1・R3・R4・R6 と短縮指示・反復ペナルティの再試行に限りました。公開した固定時点までの処理3,504件のうち、前段失敗で進めなかったのが792件、候補なしが7件。モデルが実際に返した残りが2,705件です。検出器の推論時間と、未実施の処理はこの分母に含めません。
- 1応答ごとの計測値を足した `call_s` は38,051.82秒です。サーバーが返した入力処理が1,113.08秒、生成が36,601.88秒、残差が336.86秒でした。残差の全量を通信や待機のいずれかに帰属させる情報はありません。起動から終了までの壁時計時間、キューの待機、GPUの稼働は[サーバーの記録](../server-times/README.md)で調べます。
- `ready_s` は各範囲内で同じ起動を一度だけ数えています。同じサーバーが説明文とグラフの両方を処理することがあるため、方式別の起動時間を足すと二重計上になります。全体は [total.tsv](total.tsv) を使います。
- 1枚に複数の指示を与えても別の撮影場所とは数えません。14実行の424枚に対する単体処理、うち211枚の再判定、一部15枚への指示変更3実行を区別しました。[画像別](photos.tsv)の `source` は原画のSHA-256です。同じ場面の異なるフレーム、合成図、3D描画を含んでいます。
- `public-v1` は38枚の単体処理と最初の10枚の再判定、`render-v1` は138枚と最初の7枚です。追加実行の結果はこの固定版に混ぜません。箱の連続60枚の `box-k2-v1` も別です。重なる公開記録の範囲は[版の一覧](../../../catalog/versions.md)を使って確認してください。

## 原応答まで戻る

[calls.tsv.gz](calls.tsv.gz) の `run` と `task` がキーです。`group` が supplement の488応答は[このフォルダーの要求と応答](responses.jsonl.gz)と[処理記録](tasks.tsv)にあります。それ以外の2,217応答は [recognition](../recognition/) 下の `group` と同名のフォルダーの `responses.jsonl.gz` と `tasks.tsv` にあります。`attempt` と `response` で試行IDと元応答のSHA-256を照合できます。時間は応答別だけマイクロ秒、集計表は秒です。

以下はリポジトリ直下での PowerShell の例です。まず [軽量取得](../../MINIMAL.md) で `reproduce/sparse.txt` まで適用します。全体を取得した場合は先頭の行を省けます。最初は Git だけで集計、途中の文字列による検知、表示データを検査できます。

~~~powershell
Get-Content -Encoding ascii reproduce/sparse-response.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv\Scripts\python.exe'
& $p -B -X utf8 -S reproduce/test_reply_time.py -q
& $p -B -X utf8 -S reproduce/reply_time.py --prefix
& $p -B -X utf8 -S reproduce/graph_pairs.py
& $p -B -X utf8 -S reproduce/reply_view.py
~~~

登録された要求と応答を元のプログラムで読み直すときは次の手順です。新たな推論は発生しません。

~~~powershell
& $p -m pip install -r reproduce/perception.txt
& $p -B -X utf8 reproduce/reply_time.py --decode --prefix
& $p -B -X utf8 reproduce/graph_pairs.py --decode
~~~

さらに[公開ZIP](../../assets.json)の試行履歴から、取り出した応答とグラフが一致することを検査できます。16ファイルの合計は997,433,664バイトです。ZIPから直接読み取り、展開先の実行記録との衝突を避けます。

~~~powershell
$parts = (& $p -B -X utf8 -S reproduce/reply_evidence.py --list) -split ' '
& $p -B -X utf8 -S reproduce/restore.py --download-only @parts
& $p -B -X utf8 reproduce/reply_evidence.py
~~~

既に取得したZIPは `--archives` でフォルダーを指定できます。元の入力画像の復元と表示は[画像の比較手順](GRAPHS.md)に分けました。
