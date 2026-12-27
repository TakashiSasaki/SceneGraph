# 連続した合成図で物品を少なくとも一度拾えるか

[比較画面を保存する](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/diagram-series/view.html) ｜ [収納先と関係](LINKS.md) ｜ [所在と中身の検索](SEARCH.md) ｜ [全実験の問い](../../../catalog/questions.md)

**Grounding DINO Tiny のしきい値を0.30から0.20に下げると、物品の位置を少なくとも一度拾った区間が29/388から113/388に増えました。** 新たに拾ったのは84区間、失ったのは0区間、どちらでも拾えなかったのは275区間です。正しい名前で後から探せるかは別に調べています。

## どこで差がついたか

|場面|見える区間|0.30|0.20|新たに拾った区間|
|---|---:|---:|---:|---:|
|棚|36|19|36|17|
|多物体の箱|60|0|2|2|
|部屋|36|10|34|24|
|机|48|0|16|16|
|本棚|72|0|1|1|
|倉庫ラック|72|0|0|0|
|複数箱|40|0|6|6|
|多段収納|24|0|18|18|
|計|388|29|113|84|

[増減](changes.tsv)と[場面別](scenes.tsv)を使うと、同じ物品の同じ時期を対応づけて比較できます。例えば棚は全36区間で位置を拾えましたが、本棚と倉庫ラックでは合わせて144区間のうち1区間です。1場面ずつ描いた長方形と日本語表記の図での差です。実写での順位は[公開写真38枚](../public-stills/README.md)で確認してください。

実験016の `synthetic-all-v1` のうち、[検出段階を保存した版](../checkpoints/README.md)を使います。8場面で初期状態、遮蔽、配置変更後を各12枚ずつ記録しました。全288枚です。通常の物品194個がそれぞれ2区間で見え、1区間で隠れます。**1物品×1撮影区間**を1件とします。同一物品の繰り返しがあり、独立な388個の物品を集めた評価にはなりません。隠れている194区間と、1コマしか写らない24枚分のタグを別に記録しました。

[方式別の集計](methods.tsv)では、全種類の検出枠が804から1,973に増え、通常物品の位置が合った延べコマ数が111/4,656から785/4,656に増えました。12枚すべてで位置が合ったのは1区間から32区間に増えました。正規化した表示名が予測名か読取文字と完全一致した通常物品は両方とも0区間です。抽象的な種類の一致や、誤検出を含む適合率とは別の指標です。

- 1枚ごとに全種類の正解枠と出力枠を、重なりの比率（IoU）が0.50以上の範囲で1対1に割り当てます。まず対応数、次に重なりの総和を最大化します。同じ場所に複数の入れ子があると割当が変わり得ます。名前や追跡IDは割当の条件に含めません。
- 各画像の5種類の問い合わせから同じ1,440件の検出配列を使用。スコアがしきい値を超える候補を重複除去します。基準の R2-D、位置から関係を足す R2-geo、上限12件の R2-cap12 は全コマで枠が同じでした。R2-low が0.20です。4条件で計1,152件です。
- [物品別](intervals.tsv.gz)の `group` が visible の行を使います。`found` は1回以上の位置一致、`both` は同じコマで親の位置も合った区間、`edge` は関係も合った区間です。[増減](changes.tsv)の `both` は両しきい値での位置一致です。

## 枠が合ったとき、どんな名前を出したか

**0.20で位置が合った785件のうち768件は document でした。** 位置が合った113区間のうち108区間では、位置が合ったすべてのコマで document だけを返しました。0.30でも111件中109件が document です。どちらの条件でも位置が対応した通常物品はすべて粗い分類である item です。この分類が合うことを、ケーブルや消しゴムなどの品種を正しく識別したとは数えられません。

[検出名ごとの偏り](labels.tsv)では、`frames` は位置が合った延べ物品コマ数、`units` はその出力名が一度でも出た区間数、`exclusive` はその名前だけが出た区間数です。複数の名前が出た区間は `units` で重なります。[台本の表示名との組み合わせ](label-pairs.tsv)でどの物品が同じ名前に集まったかを確認できます。日本語の台本と英語の検出ラベルを含みます。完全一致の判定では「本」と「記録集 第18巻」も異なります。棚卸しで役立つ粒度を検討するときは元の名前と図を併せて読んでください。

## 何枚残すとよいか

|残す条件|保存枚数|0.30で拾う区間|0.20で拾う区間|
|---|---:|---:|---:|
|各区間の900ミリ秒|24|11|61|
|K0|72|20|94|
|K1|266|29|113|
|K1と同数の別選定|266|29|112|
|K2|267|29|113|
|K3 全コマ|288|29|113|
|K4|267|29|113|

[選定別の表](sampling.tsv)では既存の1枚ごとの検出に[保存対象の指定](../../../experiments/016/inputs/synthetic_frames.jsonl)を重ねました。K2とK4はこの素材では同じコマです。1コマだけのタグはK0では24回とも撮り逃し、K3ではすべて写っていても位置が合ったのは0/24でした。保存枚数による取り逃しと、保存後の検出漏れを分けて読めます。選び直した後の再追跡や処理時間は測っていません。

## 写真と表を往復する

[比較画面](view.html)は画像を含むHTMLです。ダウンロードしてブラウザーで開き、場面と物品を選ぶと36枚を見比べられます。ボタンで「アダプターと仮置き皿」「本と上段」「多段収納」「一瞬のタグ」に移動できます。表示中の物品の36枚分をTSVで保存できます。外部通信は不要です。

[観測単位](units.jsonl.gz)と[正解の観測列](references.jsonl.gz)、[検出結果](predictions.jsonl.gz)、[対応付け](matches.jsonl.gz)、[照合用のハッシュ](inputs.json)を同梱しています。一瞬のタグは検出用の正解にのみ含めます。以前の[先行8枚・16方式](../diagrams/README.md)とここでの検出4条件は別の選定です。追加の画像言語モデルの出力はこの検出版には入りません。

## 公開版だけでの追試

Windows PowerShell で空の親フォルダーから始めます。最初の3つの検査は外部パッケージ・GPU・モデルを使いません。既にリポジトリ全体を取得した場合は仮想環境の行から実行できます。

~~~powershell
git clone --depth 1 --filter=blob:none --no-checkout https://github.com/TakashiSasaki/SceneGraph.git series
Set-Location series
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
Get-Content -Encoding ascii reproduce/sparse-series.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv\Scripts\python.exe'
& $p -B -X utf8 -S reproduce/test_series_diagrams.py -q
& $p -B -X utf8 -S reproduce/series_diagrams.py
& $p -B -X utf8 -S reproduce/diagram_series_view.py
~~~

次は[公開した原画・推論記録](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-checkpoints-20261227)からの復元です。2つのZIPは合計約146 MBです。`--link` は復元後の同一ファイルをハードリンクで共有するので、復元したファイルは読み取り専用として扱ってください。

~~~powershell
& $p -m pip install -r reproduce/requirements.txt
& $p -B -X utf8 -S reproduce/restore.py --link 016-demo-inputs 016-synth-dino
& $p -B -X utf8 -S reproduce/restore.py --offline --verify 016-demo-inputs 016-synth-dino
& $p -B -X utf8 reproduce/checkpoints.py synthetic-all-v1 --pixels --rebuild
& $p -B -X utf8 reproduce/series_diagrams.py --raw
& $p -B -X utf8 -S reproduce/diagram_series_view.py --raw
~~~

`--rebuild` は保存済みの検出配列から4条件を再構成します。`--raw` は元の認識出力に戻り、[位置と所在](../../../experiments/016/synthetic_eval/README.md)、[情報を補う対照](../../../experiments/016/synthetic_ablation/README.md)、[関係候補の削減](../../../experiments/016/pruning/README.md)を再計算します。最後に全288枚を画像のバイト列まで照合します。学習済み検出器の再推論はこの検査に含めません。
