# 実験016　同じ静止画38枚で検出と日本語検索を追試する

[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/evidence-stills-20261227/reproduce/inventory/public-stills/view.html) ｜ [結果と追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-stills-20261227/reproduce/inventory/public-stills/README.md) ｜ [語彙と小物](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-stills-20261227/reproduce/inventory/public-stills/DETECTION.md) ｜ [記述・直接生成](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-stills-20261227/reproduce/inventory/public-stills/direct/README.md) ｜ [ファイルごとの照合値](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-stills-20261227/reproduce/assets.json)

Qwen、Gemma の記述と直接生成、Grounding DINO の全景・単語別・分割を合わせた15方式を同じ写真で調べられます。1枚ごとに10問ずつ、380問のうち正例枠がある42問、不在注釈がある12問、未判定326問を分けました。写真を横断する検索、物品の移動、収納の親の正しさは別の実験です。

- 比較画面は単体で開けます。原画は旧版の [016-images.zip](https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-20261221/016-images.zip) を画面の「原画の読み込み」で選びます。画像の照合と表示は手元のブラウザーで行います。
- Git にある表と出力だけで採点できます。入力や推論配列から再検算する場合は `reproduce/restore.py` で `016-images 016-observations public-single-v1 still-photos` を取得します。このうち前三つは[既存の写真・観測](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)と[単語別の処理](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-perception-20261226)です。
- `public-tile-v1` は950回の全景・分割検出と114件の処理結果です。`016-snapshot-public-v1` は132件を追加した時点の384件です。旧版の252件を含みます。両者を `still-photos` として取得できます。残りの2つの ZIP はサービスと実行順のログです。
- 旧版の公開物は変更していません。再推論には別名で実行できる [repeat_still38.py](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-stills-20261227/reproduce/repeat_still38.py) と元モデルが必要です。各画像の[作者と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-stills-20261227/experiments/016/public_media/assets.jsonl)をご確認ください。注釈は [Open Images](https://storage.googleapis.com/openimages/web/factsfigures_v6.html) の抜粋を整理したものです。Google LLC、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
