# 写真を替えた追試の採点

[事前計画](PLAN.md) を 0a63d675、画像・選定順・正解ファイルの [SHA-256](media_lock.json) を f590e52a で固定した。新しい写真は60枚で、入力の実数に基づき集計する。元の56枚は検算にだけ用いた。[採点プログラム](score_replica.py) は CPU で動き、推論やキューの変更を行わない。

## 元の56枚での再現試験

[元の報告](../../objects_transfer/batches/consensus/README.md) と [今回の再計算](reports/reference/main.tsv) の対応。個体は同種かつ IoU 0.50 以上で一対一に照合した公開枠、不在は人手の明示不在にその種類を1件以上出力した画像と種類の組。全件一致の対象は個別枠のある42枚。

|方式|照会数／枚|一致／127枠|S から増・減|不在への出力／42組|全件一致／42枚|
|---|---:|---:|---:|---:|---:|
|単語別 S|10|68|0・0|37|24|
|S に10語照会を追加 S+T|11|71|3・0|37|26|
|競合を除いて追加 guard+T|18|69|3・2|34|24|
|2語 B|5|63|1・6|32|22|
|5語 F|2|42|3・29|15|19|
|10語 T|1|38|3・33|13|16|
|同名の裏付けあり S-any|18|64|0・4|32|21|
|競合除外直後 guard|18|66|0・2|34|22|

この標本で guard+T は純増1枠だが、元の2個体を失った。[基準の判定](reports/reference/criteria.json) はこの差も残す。見た目の違う画像への一般化、有意差や現場での利用可能性は判断できない。未確認446組と、存在が確認されても個別枠のない種類には、予測の正誤を付けていない。

[照合記録](reports/reference/receipt.json) によると、単語別・2語・5語・10語の計224件から元の候補と採否履歴を復元できた。元の表と共通の7方式について、3閾値すべての個別対応2,667行、明示不在882行、画像別1,176行、種類別630行などの各列を照合した。guard 単独は元の2段階の比較記録112行と照合した。再試行でも全件一致した。

## 再現手順

リポジトリ直下で実行する。旧結果の検算には従来の保存応答・画像・モデル資産のハッシュ照合が必要。テストは元56枚の保存表と人工入力だけを使う。

```powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/objects_replica/score'
& $p -B "$d/test_replica.py" -v
& $p -B "$d/score_replica.py" reference
```

新しい写真群は [記録側](../record/PLAN.md) の全件集約と出力保存が終わってから実行する。新規保存時と再検証時に同じコードを通る。既存成果物と食い違う場合は停止し、上書きしない。

```powershell
& $p -B "$d/score_replica.py" score --save
if ($LASTEXITCODE -ne 0) { throw '採点または照合に失敗' }
& $p -B "$d/score_replica.py" score
```

1. 元56枚の保存済み候補・採点表を照合し、追試の画像IDと SHA-256 が一意かつ元の写真と異なることを確認する。旧生応答を含む照合は上記の reference コマンドで実施する。
2. [記録側の verify](../record/replica.py) が新しい画像ごとに18要求と4方式を生配列に戻って検査する。登録済み設定のハッシュ、候補に紐づく要求IDと順序、状態を照合する。1件でも未完・失敗なら採点を中止する。成功した空検出は対象に含む。
3. 元と同じ候補の採否を使い、8方式の予測を `reports/predictions/ledger.jsonl.gz` と `lock.json` に確定する。画像ID、方式、予測順から selected の由来ID、bank の request と raw_index、記録側の生応答へ戻れる。S、B、F、T で同じ要求を使い回す。各方式の照会数を足して総推論数にしない。
4. 予測の確定後に [媒体の検証](../media/verify.py) を行い、公開正解を照合して `reports/scores/` に別保存する。receipt.json は入力の対応と各出力の非圧縮時のハッシュを含む。

## 出力の読み方

- main.tsv が主表。gain、loss、new_absent、cleared_absent は S 基準。predictions は出力枠数、unknown_emitted は未確認のうち1枠以上出力した画像と種類の組数。
- criteria.json は S+T と guard+T が事前の各仮説を満たすか、guard+T が S の個体一致をすべて残すかを分ける。正解枠または明示不在の分母が0なら主仮説の判定は null。S の一致が0なら維持の判定も null。
- summary、classes、strata、images、matches、absent の各 TSV は IoU 0.30、0.50、0.70 を含む。主比較は 0.50 の全画像。明示不在への出力は閾値に関係なく同じ組を示すため、3閾値分を合計しない。
- pairs、paired_images は S 基準に加えて S+T と guard+T、guard と guard+T を比較する。changes.tsv は S 基準で得失のあった公開枠と候補の由来を結び付ける。gt は画像内の公開個別枠の1始まりの順番。
- guard_vs_plus.tsv は S+T から guard+T に替えたときに一致が変わった個体を追う。対応に使われた候補がもう一方で取り除かれた理由を veto（異種競合）、at_cap（24枠到達）、duplicate（同種重複）で示す。双方に候補がある場合は reassigned（一対一対応の組み替え）。得失の理由は採否の記録で、候補が実際に指す個体の独立審査は行っていない。
