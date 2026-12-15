# 実験015　画像と評価用資料

新しい比較用に[Open Images V6](https://storage.googleapis.com/openimages/web/download_v6.html) の test 分割から4群各15枚、計60枚を取得し、[CVDF](https://github.com/cvdfoundation/open-images-dataset) 配布のJPEGをそのまま保存した。60枚の合計は18,838,413バイト。公式メタデータに記載された作者、写真ページ、CC BYのリンクは[画像別の出典](ATTRIBUTION.md)、元の行と配布URLは [sources.jsonl](sources.jsonl) にある。Flickrの現在の個別ページ表示までは再確認していない。画像の掲載条件とデータセット注釈の条件は区別する。

## 入力一覧

| ファイル | 用途 | 枚数 |
|---|---|---:|
| [images.jsonl](images.jsonl) | 新規比較用のtest画像 | 60 |
| [dev40.jsonl](dev40.jsonl) | 既存の003 validation画像への相対参照 | 40 |
| [dev8.jsonl](dev8.jsonl) | dev40から各群のハッシュ順先頭2枚 | 8 |

入力ファイルには画像ID、一覧からの相対パス、SHA-256、寸法・形式・向きとバイト長を記録した。元の画像IDを使い、選定群と正解は含めていない。推論では上記のうち該当する一覧とJPEGだけを使用する。出典の題名や評価資料は推論に渡さない。開発側の出典は[003](../../003/ATTRIBUTION.md)を参照。

## 固定手順と限界

[選定プログラム](../dataset.py)は[003の選定方法](../../003/prepare_data.py)に従い、test の関係CSVと画像情報から固定10クラスと関係に該当する候補を選んだ。作者・CC BY・写真ページ・既使用IDの検査後の画像母数は object_on 45、holding 178、person_on 341、wearing 279。群間重複がある。各群の順序は `SHA256("015|20261215|test|画像ID")` の昇順。群内の同一画像に複数ある対象は003の文字列順で先頭を採る。開発側の順序には test の代わりに validation を使う。

各群先頭26候補のうち、重複を除く98ファイルを一時取得した。これらは[候補一覧](evaluation/screened-pool.jsonl)に記録し、採用外も将来の未使用画像の選定から除外できる。アシスタントが原注釈の枠を重ねた一覧、対象が曖昧な原画像、旧画像の一覧を点検した。[除外理由](evaluation/screening.json)と[順位ごとの採否](evaluation/selection.jsonl)を固定。採用に必要な82枠のうち19枠は注釈・対象の曖昧さ、見切れ等で除外、3枠は先着群との重複。残りの予備画像は採用していない。同じ作者の別の食卓2枚を含む。旧実験の入力・候補に由来する58個のOpen Images ID、他データセットを含む68個の旧JPEGハッシュとは重複せず、新規60枚のSHA-256も全て異なる。撮影者の全作品や事前学習時の重複までは分からない。選定点検は独立した人手審査に数えない。

## 審査資料

- 正例は[新規60件](evaluation/annotations.jsonl)と[開発40件](evaluation/dev40-annotations.jsonl)。[新規の正例枠](evaluation/test-targets.html)と[開発の正例枠](evaluation/dev-targets.html)は緑が主語、赤が目的語。クリックすると元画像を表示する。
- [新規の負例候補](evaluation/test-relations.html)は83件、[開発の負例候補](evaluation/dev-relations.html)は50件。全画像の反転、共通標本20枚と8枚の別述語、同一ラベルの別個体を含む。別個体は公式BBoxのうち集合・描写を除き、対象両端それぞれとIoUが0.5未満の別の目的語候補に限定した。画像ID、両枠と述語をUTF-8の空白なしJSON配列にしてSHA-256順で採択した。別個体が得られない画像は欠番を記録した。各カードの16桁の識別子は対応するCSVの候補IDの先頭部分。
- `evaluation/*-relation-review.csv`、`evaluation/*-class-review.csv` は空欄の原票。コピーに審査者・日付とともに、関係は「成立／不成立／不明」、クラスは「見える／可視範囲にない／不明」と記入する。未判定の候補は負例にしない。[評価手順](../EVALUATION.md)を参照。

## 再現

リポジトリ直下で実行する。確定資料を使う比較には再取得は不要。再構築時には既存の001・003および旧候補情報を同じ状態で用意し、別の作業コピーで以下を実行する。大元のCSVのURL・ハッシュ、旧資料のIDとハッシュ、共通標本は[記録](evaluation/summary.json)にある。大元のCSVと予備JPEG、選定時の一覧HTMLは `.local/data/openimages015/test/` に置く。旧validationのCSVは手元のファイルがない場合に限り別キャッシュへ取得する。

```powershell
.local/sgg-env/Scripts/python.exe -B experiments/015/dataset.py --split test --limit 26
.local/sgg-env/Scripts/python.exe -B experiments/015/dataset_freeze.py
```

この手順は保存したtestの採否に従う。配布元の更新、再取得不能、旧候補情報の違いによって固定資料と結果が変わる場合は、差異を記録して対象版を分ける。見つからない画像を別画像やvalidationに自動で置き換えない。
