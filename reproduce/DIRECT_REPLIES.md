# 説明文とグラフの直接生成をGitの記録から再計算する

[結果と表の一覧](inventory/direct-replies/README.md) ｜ [条件と制約](inventory/direct-replies/PROTOCOL.md) ｜ [元の424枚の追試](inventory/response-time/README.md) ｜ [全結果](../catalog/README.md)

## 画像を復元する前に本文と時間を検算する

Windows PowerShell、Git、Python 3.12を使った例です。1つの作業用フォルダーにまとめます。画面だけを読む場合は、[応答の比較用HTML](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/view.html)を保存し、ブラウザーで開けます。

~~~powershell
git clone --depth 1 --filter=blob:none --no-checkout --branch master https://github.com/TakashiSasaki/SceneGraph.git direct-check
Set-Location direct-check
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
'sparse-response','sparse-k2' | ForEach-Object { Get-Content -Encoding ascii "reproduce/$_.txt" } | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv/Scripts/python.exe'
& $p -B -X utf8 -S reproduce/test_direct_inventory.py -q
& $p -B -X utf8 -S reproduce/direct_inventory.py
& $p -B -X utf8 -S reproduce/direct_view.py
~~~

この操作で応答ファイルと試行記録の対応、画像ごとの説明文とグラフの組、本文の重複、警報、経過時間を集計し、保存した表と画面を照合します。グラフだけの件数に説明文や候補再判定の応答を加えません。

## 本文を1件取り出す

主に見る表は [matches.tsv](inventory/direct-replies/matches.tsv) の `first` と `other`、[repeat.tsv](inventory/direct-replies/repeat.tsv) の `prior` と `attempt` です。表のIDを下の例の文字列と置き換えます。例はQwenが自己関係の後で10個の物体を生成した机のコマです。

~~~powershell
& $p -B -X utf8 -S reproduce/direct_inventory.py --body 69c6c73e88f54082b4338670cdc95d9a
~~~

同じ画像で他の条件を探すときは、比較画面を開き、検索欄に試行IDを入れます。「比較する応答」で同じコマ、同じ画像の別試行、同じ本文が出た別の画像を選べます。画面から保存できるのは選択した生成本文です。要求や計時情報は `raw_file` のパスで示す圧縮JSONLにあります。

## 要求と応答の解釈まで確認する

保存された応答を元の処理で解釈し直し、物体・関係・エラー理由と、反復の警報が最初に出る位置を検査します。

~~~powershell
& $p -m pip install -r reproduce/perception.txt
& $p -B -X utf8 reproduce/direct_inventory.py --validate
~~~

これは保存済みの記録のCPU検算です。元の画像・応答を復元する場合は [424枚の各実行](inventory/response-time/README.md)、[60枚の箱](BOX_HISTORY.md)、[288枚の合成図](DIAGRAM_TRIALS.md)を参照してください。モデルへの要求のハッシュは同じ方式内で比べます。モデルは別サーバーに読み込み、要求本体のモデル名は共通なので、モデルの判別には `condition` と生の応答に記録されたモデル名を使います。

## 長い実写映像の進行中の記録を扱う

TUMの1,185コマは、先の755枚とは別のグループとして収録単位で扱います。[元のコマと検出器](K2.md)の照合に加え、手元で実験を実行している場合には以下で進行中の記録を読み取れます。モデルへの追加要求は発生しません。

~~~powershell
& $p -B -X utf8 -S reproduce/tum_direct.py Q --status
& $p -B -X utf8 -S reproduce/tum_direct.py G --status
~~~

`matched` は同じコマで2応答がそろった枚数です。末尾まで保存されていない行は読み飛ばします。開発機で記録を固定する際は、終了済みの収録数とモデルを指定し、`--capture --write` で画像と送信データや試行の開始・終了を照合します。別の実験の上書きや稼働中ログの編集は行いません。
