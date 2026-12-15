# 実験015のDINO実行部

[DINOの比較計画](DINO.md)に対応する関数の呼び方。推論を実行する側が[記録仕様](RECORDS.md)に沿って各要求の開始・終了、試行ごとの保存先、出力と再利用元の関係を管理する。各関数は画像の注釈を読まない。

## D00の実行

`experiments/015` をモジュール検索パスに置き、リポジトリの `.local/sgg-env` を使用する。入力は向きを揃えた画像のバイト列とする。候補ごとの座標はこの画像を基準にする。画像の向きを推論中に自動変更しない。

```python
import detector as d
import detector_extras as dx

model = d.Detector()
# schedule は試行を記録し、関数に新規の保存先フォルダを渡して結果を返す呼出側の関数
def infer(key, data, query):
    return schedule(key, data, query,
                    lambda folder: model.predict(data, query, folder / "raw.npz"))

predictions = [infer(f"D00-{j}", image_bytes, query)
               for j, query in enumerate(d.QUERIES)]
base = d.baseline(predictions)
```

- `Detector()` は[001のモデル一覧](../001/results/dino-smoke/model.json)のSHA-256を確認し、ローカルのモデルだけをCUDAに読み込む。`model.environment` にモデル、ライブラリ、デバイス、ロード時間の情報がある。
- `predict` は1画像・1テキストの1回の推論。要求ごとに別の未使用のパスが必要。NPZを同じフォルダの一時ファイルに圧縮し、配列を読み戻して検査後、ハードリンクで上書きせず確定する。中断した一時ファイルは復旧担当が別扱いにする。ログには入力画像・NPZのhashと呼出時間を残す。
- NPZはバッチ次元を外した `logits`、`pred_boxes`（中心x、中心y、幅、高さの正規化値）、`input_ids`、`offset_mapping`、クエリ、画像hash、画像サイズ、利用可能なマスクを保存する。JSONの `rows` は閾値0.20を超えた元出力番号、スコア、画素xyxyと復号文字列。D00の0.30、D03の0.20〜0.50は同じ出力を再選別する。
- `baseline` は同じ画像の10語が指定順に揃っていることを確認する。出力の `trace` に閾値、NMS、上限前順位、採否と出所 `[問い合わせ番号, 元出力番号]` がある。どちらの番号も0始まり。選択内に範囲外の無効な枠があると `status="invalid"` になり候補は後段に渡さない。`d.d00(predictions)` は有効な場合に `nodes` を返し、不正なら例外を出す。候補は `id, label, bbox, score` を含み、bboxは0〜1のxyxy。表示ID、内部の出所ID、条件間の対応は呼出側で管理する。

## 追加試験

各試験のキーには呼出側で実行IDと画像IDを加える。次の関数に渡す `predictions` は同じ画像で取得したD00の10出力。追加試験に必要なクエリの1件が欠けた場合は当該試験の欠測として記録し、成功した試験の結果を保存する。

| 関数 | 出力 | D00に加える最大推論回数／画像 |
|---|---|---:|
| `dx.sweeps(predictions)` | D00、D03〜D06を変種ごとに保存。D03-020はbox閾値0.20 | 0 |
| `dx.text_variants(image_bytes, predictions, infer)` | D01の順方向と逆順、D02の冠詞・別名・text閾値 | 14 |
| `dx.tile_variants(image_bytes, predictions, infer)` | D07-tiles、D07-full-tiles、タイル単位のD07-sources | 40 |
| `dx.recheck(image_bytes, predictions, infer)` | D08の別ラベルとの競合、上位4件の局所照合 | 4 |
| `dx.rules(nodes)` | V00の位置情報、V01とV02の辺。D00・OQ・OGの集合ごとに呼ぶ | 0 |
| `dx.v03(image_id, image_bytes, nodes, infer_raw)` | D00の最大6組に10句ずつ。各方向のスコア、対応した枠、棄権理由、辺 | 60 |

V03の `infer_raw(key, data, query)` は通常の `infer` と同じ引数を受け、予測辞書とそのNPZのパスを組で返す。再利用時も元のNPZが必要。画像・クエリ・NPZの照合後、名詞の文字範囲からトークン位置を復元する。位置が対応する異なる2枠への割当で小さい方のスコアを最大化する。同じ最大値を取る割当が複数ある場合は曖昧と記録する。V03は開発側の全40画像、独立側の指定標本で行う。V00は意味的な辺の採点に混ぜない。

## CPU上での検証

リポジトリ直下で `.local/sgg-env/Scripts/python.exe -B experiments/015/test_detector.py -v` を実行する。003の保存済み40画像でD00のNMS・上限処理後を照合し、NPZの再読込と上書き防止、追加試験のクエリ数、重複タイルの扱い、座標不正、V00〜V03の向きと同点処理を確認する。テスト用の人工スコアを使う検査は判定規則の検査で、モデルの推論成績には含めない。CUDAやモデルでの新規推論はテストに含まない。
