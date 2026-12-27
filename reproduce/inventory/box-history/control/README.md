# 箱の動画で、使うコマを1枚、8枚、60枚に増やすと何が変わるか

[写真・時刻・質問ごとの比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/box-history/control/view.html) ｜ [比較表](selection.tsv) ｜ [質問ごとの変化](changes.tsv.gz) ｜ [検索の全応答](answers.tsv.gz) ｜ [実験カタログ](../../../../catalog/README.md)

**60枚で新たに返ったのはキーボードの1問です。** 8枚と60枚の両方で候補が出た6問のうち、本、椅子、モニターの3問では先頭候補の時刻も新しくなりました。机と椅子の2問だけがどちらでも検索規則上の `confirmed` です。キーボードは候補があっても `unknown` です。

[同じ箱の8枚の比較](../../box-anchors/README.md)に使った映像について、Grounding DINO で60コマを処理した同じ結果から、索引に残すコマを選び直しました。質問する時刻は録画の18.967秒に固定しています。下表の時刻は検索で先頭に来た候補の観測時刻です。人が確認した正解はなく、枠が質問の物品を指すか、実際にその時刻が最後の目撃か、どの箱に入っていたかは未確認です。

|探す物品|末尾1枚|8枚|60枚|60枚での状態|
|---|---:|---:|---:|---|
|本|—|14.967秒|15.300秒|不明|
|棚|—|—|—|不明|
|箱|18.967秒|18.967秒|18.967秒|不明|
|机|—|16.800秒|16.800秒|規則上の確認|
|椅子|—|16.800秒|18.033秒|規則上の確認|
|キーボード|—|—|14.233秒|不明|
|モニター|—|13.000秒|16.267秒|不明|
|引き出し|—|8.467秒|8.467秒|不明|
|カップ|—|—|—|不明|
|ボトル|—|—|—|不明|
|候補のある問い|1/10|6/10|7/10|確認は2/10|

## どの表から分析するか

- **過去の記録を増やす効果**　[質問別の差](changes.tsv.gz)で `first=eight` と `second=all` を選びます。`response=gained` は新規、`both` なら `delta_ms` が観測時刻の差です。末尾1枚は `last`、中央の1枚は `pivot` です。R2-D と位置関係を推定する R2-geo で上表は同じです。親の経路がある先頭候補は60枚で0件と1件です。
- **枚数と追跡を切り分ける**　[処理件数](methods.tsv)の8枚はフレーム間の対応が0件、60枚は346観測のうち190件で対応が成立し、156群になりました。8枚は60枚の順番で両端を含む8点を選び、最短間隔は1.8秒です。対応を許す間隔は1.5秒までです。コマを追加すると追跡に使える隣接時刻も変わるので、差のすべてを枚数だけに帰すことはできません。
- **別実行での揺れ**　12.067秒の1枚、8枚の別実行を [同じ画像の照合](overlap.tsv)で確認します。9枚 × 2条件で、同じ画像の物体・辺・処理状態が18件とも一致しました。`pivot_earlier` と `eight_earlier` はこの照合用です。6通り × 2条件 × 10問で延べ120件です。独立の映像は1本です。
- **抽出方法と順位付け**　[索引8件](indexes.tsv)と[語句検索320件](lexical.tsv.gz)ではK0の19枚、K1の45枚、K2の60枚、K4の60枚を比較できます。K4はK2の同じ検出結果を指定順で扱い時刻間の対応も外すため、シャッフルと対応解除の効果が混ざります。[順位付け160列](orders.tsv.gz)と[集計](ranking.tsv)では同じK2の同じ候補を、語句・文・画像・順位統合で並べます。I2は対象語、I4は最終目撃の質問です。R2-geo・I4でE5は10問中6問が首位同点です。画像や文だけでも10問すべてに候補が返りますが、正しい物品があることを保証しません。
- **範囲の重複**　[動画14本の比較](../../k2-detection/SEARCH.md)の1本、[撮影途中の質問](../../deadlines/first/README.md)の箱と同じ収録です。この表を別の独立した標本として足さないでください。本資料では既存の検出結果を固定し、60枚でのQwenやGemmaによる追加認識は含めていません。

## 再集計

Windows PowerShell と Python 3.12 の例です。全体を取得済みなら仮想環境の作成から始めます。作業ディレクトリはリポジトリ直下です。

~~~powershell
git clone --depth 1 --filter=blob:none --no-checkout --branch master https://github.com/TakashiSasaki/SceneGraph.git box-check
Set-Location box-check
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
Get-Content -Encoding ascii reproduce/sparse-k2.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii reproduce/sparse-pilots.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii reproduce/sparse-box.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv\Scripts\python.exe'
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -B -X utf8 reproduce/test_box_control.py -q
& $p -B -X utf8 reproduce/box_control.py
& $p -B -X utf8 reproduce/box_replay.py --detector
~~~

ここまでの検算はGitに収録したデータを使います。保存した検出結果から応答を作り直し、順位は保存したベクトルから再計算します。表示用に同梱した写真4枚は元のPNGのSHA-256と照合します。選んだ写真のハッシュが異なる場合、画面には取り込みません。

### 元の実行記録と全60枚を照合する場合

以下は保存先が空の新しい作業コピーで使います。既に開発機の `box-k2-v1` がある場所には別の実行段階を復元しないでください。ファイルの取得量は約1.12 GiB、展開時のファイル容量は約1.25 GiBです。別途PNG生成用の空きが必要です。

~~~powershell
$sets = '016-inventory','016-bin-video','016-requery-media'
& $p -B -X utf8 -S reproduce/estimate.py @sets
& $p -B -X utf8 -S reproduce/restore.py --link @sets
& $p -B -X utf8 -S reproduce/restore.py --offline --verify @sets
& $p -B -X utf8 reproduce/k2_media.py ego --clip ego_7115c084e3af --store
& $p -B -X utf8 reproduce/box_replay.py --detector --raw
& $p -B -X utf8 reproduce/box_view.py --detector --local
~~~

最後の操作の後に `.local/reports/box-control-local.html` をブラウザーで開きます。PNGへの相対リンクを使うため、開く場所はそのままにしてください。ここでも検出器による新たな推論は行いません。[検出器を動かす手順](../../../K2.md)と区別してください。

**写真の出典**　Humaid, EgoViz-120 (2026)。[humaidtech / EgoViz-120](https://huggingface.co/datasets/humaidtech/EgoViz-120) の `ego_7115c084e3af`、カメラ `head_left`。動画からPNGに変換し、予測した領域の枠を画面上に重ねています。[元のファイル名と帰属](../../../../experiments/016/ego_sources.json) ／ [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
