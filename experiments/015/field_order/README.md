# 全候補で出力の順番を変えて比較する

[計画](PROTOCOL.md) ・ [画像と方式の全組](cells.tsv) ・ [設定とハッシュ](registration.json) ・ [変更前の実測](../still_next/OBSERVATIONS.md) ・ [項目順の結果と具体例](OBSERVATIONS.md)

計画値は下表の通り。後半の比較では前段で実行した同一ペアの結果も使う。要求の重複を取り除いた後、さらに異なる候補IDでも実際の入力、設定、モデル、候補元が同一のときに限り正常な応答を共有するため、新規推論数は表より少なくなる場合がある。main の1件は元の説明が打ち切られたため抽出できない。実行中の所要時間を、別プロセスで行うBUD3の計時とは区別する。

|段階|元の方式数|変更後に作るグラフ数|初めて登場する要求数|再利用を含む照合対象の要求数|
|---|---:|---:|---:|---:|
|main　各単体7方式と全景の組合せ|22|1,200|4,949|4,949|
|dino　各モデルで置換と補完の全ペア判定|4|160|7,301|9,091|
|relay　残るペア判定の組合せ|10|400|15,059|20,176|

元の応答をそのまま入れて全1,760条件を組み立てた回帰テストで、全てが元のグラフと一致した。通信テストでは模擬応答だけを使い、記録した送信内容の差し替えを検出。これは追試の実測とは分ける。

## 操作

実行キューが動いているときは並行して起動しない。リポジトリ直下で実行。新しい環境で `.local/field-order-v1/requests.jsonl` を復元する場合は、元の証拠一式を用意し、`order_plan.py freeze` で登録済みのハッシュとの一致を確認する。ソースと後続採点用データの読込は分離されている。

```powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/015/field_order'
& $p -B "$d/test_order.py" -v
& $p -B "$d/order_plan.py" check
foreach ($phase in 'main','dino','relay') {
    & $p -B -u "$d/send_order.py" $phase
    if ($LASTEXITCODE) { break }
    & $p -B "$d/results.py" $phase --save
    if ($LASTEXITCODE) { break }
    & $p -B "$d/results.py" $phase
    if ($LASTEXITCODE) { break }
}
```

同じ段階を再開するとタスクと応答を照合し、終端を迎えていない要求だけを実行する。元の推論は `experiments/015/runs/dev40-v1` の固定範囲。追加の推論は `.local/field-order-v1/inference`。各試行の `wire.bin` が実送信バイト列、`response.bin` が元の応答。`reports/段階/summary.json` と `changes.tsv` で指標を、`.local/field-order-v1/段階/graphs.jsonl` と `index.json` で初回と採用時の各辺、実試行、指示・入力・出力・時刻を照合する。集計の識別子は同じ方式との対応を示し、元のデータには追記しない。
