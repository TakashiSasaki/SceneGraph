# DINOの枠と物体の提示順を切り分ける

2026年12月16日、実験015・開発40枚。同じ写真の同じ2物体を並べる順だけでも、「誰が何を持つか」の向きが変わった。通常の再切り出しでは座標を変えると表示順の決定に用いるハッシュも変わる。そこで[手順](PROTOCOL.md)に沿い、再切り出し後の画像、枠、モデル、質問文の内容、出力形式を揃え、A・Bへの割当だけを元に戻した。別に調べた[JSONの項目順](../field_order/OBSERVATIONS.md)はこの試験では変えていない。

## 指定した関係の回収

各欄は40枚中の正方向／逆方向。1画像につき1件の指定正例。枠だけの列では関係を作り直していない。平均は元の枠と対応するDINO枠の平均。各行は同じ40枚。

|モデルと枠|元のS3|枠だけ変更|再切り出し・通常順|再切り出し・元の順|順序が変わった全ペア|うち指定正例に関わる画像|
|---|---:|---:|---:|---:|---:|---:|
|Qwen・DINO|6／7|6／7|3／12|9／6|381/1,275|15|
|Qwen・平均|6／7|6／7|7／6|8／5|359/1,275|8|
|Gemma・DINO|1／10|1／10|5／6|2／8|159/515|12|
|Gemma・平均|1／10|1／10|3／6|2／8|189/515|12|

- QwenのDINO枠で元の順にすると、通常の再切り出しから6件回収し、喪失は0件。S3と比べると6件回収、3件喪失。GemmaのDINO枠では通常の再切り出しから3件喪失し、追加回収は0件。S3に対しては1件増えた。Gemmaで当初観測した4件の増加すべてを枠の改善に帰すことはできない。
- [公開注釈の補足](../order_check/reports/crop/summary.tsv)の72正例でも、通常順から元の順で、DINO枠はQwen 8→11、Gemma 5→2。平均枠ではQwen 12→10、Gemma 3→2。Qwenの平均枠は指定正例だけで見ると増えるが、補足では減る。正解の範囲により結論が変わる。
- 3,580ペア中、表示順が変わった1,088件を登録。1,059回の新規応答、同一要求の再利用29件、失敗0件。初回と採用後が一致。関係として採用できなかった要素は[画像別](reports/images.tsv)の issues に残した。元の順を固定したS3との比較にも、切り出しの範囲と表示する座標の変化が両方含まれる。汎用の適合率や収納の精度はこの比較から求められない。

## 元の応答を確認した例

同一行内で切り出しJPEGのSHA-256が一致した。いずれもモデルが返した保持または着用の向きは B→A のまま。

|画像とペア|通常順の回答|元の順の回答|元の応答ID → 変更後の応答ID|
|---|---|---|---|
|Qwen 078ef1cbf61fa9fa n2+n5|犬が人を持つ。着用も出力|人が犬を持つ|19388d99df0645beb18266c9841b267c → ed8e508078134c7fb79b3aad4d3bb7b5|
|Gemma 86463a5a7dcb1a69 n1+n3|人が帽子を着用|帽子が人を着用|45ecd6fdc7b6400392c75dbe82259ec8 → 02abc604de004a0d850cabe12dd022b3|

元は `experiments/015/runs/dev40-v1/raw`、変更後は `.local/crop-order-v1/inference/raw` の下の `<応答IDの先頭2文字>/<応答ID>/output.json`。対応表は `.local/crop-order-v1/pairs.jsonl`。正例に合わせて回答を反転したり、良い方を選んだりしていない。

## 再現

プロジェクト直下で実行。保存済みの[集計](reports/summary.tsv)・[グラフ](reports/graphs.jsonl)と照合し、[補足の別集計](../order_check/README.md)も照合する。

```powershell
.local/sgg-env/Scripts/python.exe -B experiments/015/crop_order/results.py
.local/sgg-env/Scripts/python.exe -B experiments/015/order_check/score.py crop
.local/sgg-env/Scripts/python.exe -B -m unittest discover -s experiments/015/crop_order
```
