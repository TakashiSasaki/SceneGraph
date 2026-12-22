# P7ボトルはどの箱に入っていたか

[実験016の合成シーン](../../../experiments/016/render3d/README.md)を使った診断です。画像の左側にある赤いボトルが P7 です。基準の収納先は内側から **S2 → N2 → A2 → 長机** です。ここでは P7 と直接の親箱 S2 の関係を追います。結果を見てから選んだ一例です。

![入れ子の箱とP7ボトルの全景](room.png)

## どこで記録が途切れたか

1. Gemmaで照会語を作り、Grounding DINOも使って検出した候補は5,990件でした。重複候補を含む数です。種類を合わせ、位置を1対1で照合すると、ボトルは `n193`（IoU 0.974）、箱は `n2268`（IoU 0.837）に対応しました。[全候補](pool.json.gz)と[対応結果](case.json)で確認できます。
2. ボトルを主語として判定する際、モデルが使えるIDを12個に絞りました。全景・局所のどちらの要求にも `n193` はありますが、`n2268` はありません。候補時点で箱の種類に対応し、S2とIoUが0.50以上の別のIDも12個の中にありませんでした。指定IDだけを使う手順では `n193 inside n2268` を答えられません。
3. 全景ではボトルの品名が空欄のため、応答の形式検査に失敗しました。局所では `bottle` と返し形式検査を通りましたが、出力したのは `n901 inside n193` でした。ボトルを親にしており、正しい収納関係はどちらにもありません。

局所判定で実際に渡した画像です。ボトルと隣の物体が見えます。箱のラベルや全体の輪郭はこの切り出しには写っていません。

![局所判定の入力画像](local-crop.jpg)

|判定|入力と質問文|生のHTTP応答本文|解釈した結果|
|---|---|---|---|
|全景|[入力](global-input.json)|[応答](global-response.bin)|[判定](global-output.json)|
|局所|[入力](local-input.json)|[応答](local-response.bin)|[判定](local-output.json)|

## 手元で確かめる

[軽量な導入手順](../../MINIMAL.md)の手順1と2で準備した状態で、リポジトリ直下から次を実行します。モデルや大容量の配布データは不要です。

~~~powershell
& $p -B -X utf8 reproduce/storage_case.py
~~~

[検算処理](../../storage_case.py)は2枚の画像、候補、質問文、生応答、結果を照合します。検出候補と基準物体を[元の規則](../../../experiments/016/still_storage/metric.py)で対応づけ、全景でも局所でも `parent present False`、`returned False` となることを確かめます。

この例が[配布した試行](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-g11-20-20261222)と同じ記録か確認する場合は、通常のクローンか[入れ子収納用の追加取得](../../MINIMAL.md#5-入れ子収納の応答と失敗も検算する)を済ませた状態で以下を実行します。[元の試行への参照](sources.json)をイベント記録と照らし、元ファイルのSHA-256を照合します。

~~~powershell
& $p -B -X utf8 reproduce/restore.py grid-config render render-r22 scope-grid-G-t1-d1-b20-v1
& $p -B -X utf8 reproduce/storage_case.py --archive
~~~

この確認から分かるのは、今回選ばれたIDの組では正しい直接の親を記録できないことです。[CPUでの追加試験](PLAN.md)では、正しい箱のIDを加えても、[両モデルとも8件中0件](RESULTS.md)でした。Gitで取得した[比較画面](review.html)をブラウザーで開くと、全64件の応答を見比べられます。[出力の項目順を変えた追加試験](order/RESULTS.md)では、主語を先にするとGemmaが8入力のうち4件でS2だけを正しく記録しました。

## 自分の追試結果を見比べる

[追試の手順](PLAN.md#試し方)で最後の検算まで終えた後、同じ試行名（例は `local`）で実行します。

~~~powershell
& $p -B -X utf8 reproduce/p7_review.py local
~~~

[比較ページを作る処理](../../p7_review.py)は要求と応答から採点をやり直し、保存した集計と照合してから `.local/p7-review/cpu-p7-local/` に `review.html` と `trials.tsv` を作ります。ブラウザーでHTMLを開くと、候補、切り出し、GemmaとQwenの応答、P7からの辺とP7への辺を見比べられます。画像も含めてHTML内に保存し、サーバーや通信は不要です。

TSVは1要求1行です。`parent_shown` は指定した親を提示、`compatible_shown` は別IDを許して同じ種類・位置の候補を提示、`unique` が主指標です。`blank` は品名の空欄数、`duplicates` は重複して使ったIDの種類数です。無効な応答は `outcome` で区別し、採点用の成否を0として残します。
