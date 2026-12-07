# データの取得と再現

元画像をモデルに入力する際は画像のSHA-256をmanifestと照合する。公開画像の権利情報は各manifestのmetadataに残す。Open Imagesの画像には作者・元ページ・CC BY 2.0を記録し、LOCOはCC0。COCOの8枚はライセンスと元ページを記録したが、作者表示の詳細が未確認のため `.local/data/coco-core/` に保存している。Gitには入れていない。リポジトリ外のファイルは追試者が以下から再取得する必要がある。

## COCO 2017 validation

画像ミラー `srishti-kaushik/COCO-2017` revision `3e3628d52b78d7e18860087b297efeb282b5a6a1`、`data/images/val2017/val2017-00000-of-00001.parquet`（SHA-256 `a2d71a5f90c77ee2bb684e98718e4db502c955f10ba09f614b23a8d7459fde09`）。Hugging Face Hubでこのrevisionとファイルを `.local/data/coco-mirror/` へ取得する。注釈ミラーは `https://huggingface.co/datasets/merve/coco/resolve/main/annotations/instances_val2017.json`、保存先 `.local/coco_instances_val2017.json`、SHA-256 `e8c7f7908f1d7278341fae127d0da654f102f11bd7b21d8aeefa635b8c810b6f`。公式原本とのhash比較は未実施。

`core_real_manifest.json` の8 IDをparquetから抽出する。`freeze_core_images.py` は元候補記録とOpen Imagesのreviewを必要とするため、単に画像を復元する場合は `restore_coco.py` を使う。画像ごとの元URL、ライセンスID、注釈、hashをmanifestに保存済み。person数はcrowdを除いたCOCO注釈数。食卓の独自注釈は `annotations/manual_food_v1.json` に保存した。単一の目視者による暫定的な範囲指定で、COCO公式注釈や完全な正解とは区別する。

## Open Images V6 validation

公式 [画像・注釈仕様](https://storage.googleapis.com/openimages/web/download_v6.html)、[画像配布](https://github.com/cvdfoundation/open-images-dataset)。選んだ8枚は `images/openimages/` と `images/extra/` にあり、各画像のURL・作者・ライセンス・回転情報・hash・選定注釈は `core_real_manifest.json` と `extra_real_manifest.json` にある。元データは以下。URLの後の文字列は今回取得したSHA-256。

- `https://storage.googleapis.com/openimages/v6/oidv6-validation-annotations-vrd.csv`: `347d92ab753b4975f274732914e3fcd645942437dee496c2174f93dde570b82f`
- `https://storage.googleapis.com/openimages/2018_04/validation/validation-images-with-rotation.csv`: `ed93a0e121fe345effdfc7359b848dbc64a1ff6778c8c73563157cb500b33a17`
- `https://storage.googleapis.com/openimages/v5/class-descriptions-boxable.csv`: `2fa47fb1b87e71c90b9fbee2dc1184eb8c59601bb811ea4424b200653cedff8e`
- `https://storage.googleapis.com/openimages/v5/validation-annotations-bbox.csv`: `d8bbd59410af14835d7733165a7bb8a3f0213981b22dd5077b0b9f7878991ff2`

画像 `1a04c113301b09f8` は回転metadataが空であり、表示を目視したが正規化座標と回転の完全な照合は未実施。Open Imagesの不完全な注釈を網羅的な負例にしない。

## LOCO

[公式LOCO](https://github.com/tum-fml/loco)の注釈付きzip `https://go.mytum.de/239870` は769,055,500 bytes、SHA-256 `f3629d989071b824edc63e000f45ccc5826cfbb201a338f16ed87ab3e10bcdcf`。`rgb/loco-sub1-v1-val.json` の取得時SHA-256は `3d26a0381794c2ab7d7b4e6843655029e459c5116287a43fa509b5db7934cb20`。選定した2枚とその注釈はGitに保存。両方とも同じsubsetのため独立した環境とは扱わない。

## 合成画像

2D画像は `generate_synthetic.py`、3D画像は `generate_3d.py` から生成し、それぞれのmanifestにhashを保存。3DはBlender 5.2.3、WorkBench、外部アセットなし。各 `.blend` も保存しており、版や描画環境が異なる場合の画素完全一致は保証しない。3D物体は単純な箱形で、工具の形状やロボット通行の安全性を表す正解ではない。
