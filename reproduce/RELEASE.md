# シーングラフ実験の追試用データ　2026年12月21日版

初めて使う方は、[追試ガイド](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/reproduce/README.md)と[復元コマンド](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/reproduce/ARCHIVES.md)から始めてください。Python 3.12、Windows x64で検証しています。

- Gitに含めた生応答の例は追加のデータをダウンロードせず検算できます。
- 1枚・36方式の追試では、[CPU用の依存ライブラリ](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/reproduce/ARCHIVES.md)を導入後、`python reproduce/restore.py smoke` で約35 MiBを取得し、`python -B -X utf8 reproduce/audit_replay.py 015-raw smoke-v1` で1,019件の処理記録を照合します。
- ZIPは60本、計12,634,492,869バイトです。復元先は1,009,493パスで、同じファイルを何度も保存しない形式にしています。必要な分だけ取得してください。[配布ファイル別のSHA-256とサイズ](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/reproduce/assets.json)を固定しています。復元コードはZIPと内部のファイルを検証します。

## 収録範囲

実験015の試運転・開発8枚・開発40枚・独立60枚、別の検出・順序・時間測定、016の静止画・動画の検索、画像と切り出し、DINOの検出配列、モデルへの要求と応答、集計に使った記録を含みます。素材取得と試行が別のZIPになる場合があります。

入れ子収納のしきい値比較は登録24実行のうち、この版の採点済み20実行です。60条件・360グラフのうち、完成44件。未完成や上流処理の失敗を含めて検算します。実行台帳は完了349工程までのコピーです。一部の比較は登録や部分的な記録までです。配布する記録から、進行中の全工程の完了、元の動画全ての収録、人手による全件の正誤確定を推定することはできません。

モデルと実行環境は[配布元から取得して照合](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/reproduce/models.py)します。モデル本体、認証情報、進行中のプロセスの制御ファイルは含みません。

## 素材の作者、出典と加工

各素材には個別の条件が適用されます。作者・作品名・元ページ・ライセンスの対応は以下の資料に収録しています。元作品の作者や配布元が本実験を推奨するものではありません。

- Open Images V6 の配布JPEGを検出・関係評価に使用しています。[開発40枚のクレジット](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/003/ATTRIBUTION.md)、[独立60枚のクレジット](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/015/dataset/ATTRIBUTION.md)、[書籍](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/books_media/credits.jsonl)、[収納用品56枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/objects_media/credits.jsonl)、[別選定60枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/objects_replica/media/credits.jsonl)を参照してください。これらは[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)です。
- [実写写真38枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/public_media/ATTRIBUTION.md)はOpen ImagesとWikimedia Commonsの作者と条件を写真別に示しています。[倉庫の6枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/rack_media/credits.jsonl)はCC0です。[収納写真の対応](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/still_storage/panel/catalog.jsonl)を参照してください。
- 切り出し、拡大縮小、JPEG再圧縮、モデルに送った画像データを含む場合があります。各切り出しは元画像の条件を引き継ぎます。Axisadmanの[倉庫](https://commons.wikimedia.org/wiki/File:Modern_warehouse_with_pallet_rack_storage_system.jpg)とその加工画像は[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)、Michal Klajbanの[収納箱](https://commons.wikimedia.org/wiki/File:Blue_plastic_storage_organizer_boxes_for_screws.jpg)とAsurnipalの[フェルール](https://commons.wikimedia.org/wiki/File:Dornbirn-wire_ferrules-01ASD.jpg)および両作品の加工画像は[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)です。
- UC BerkeleyのWISDOM-Real、AmazonのARMBenchは[初回の30枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/bin_media/README.md)と[別配置40枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/bin_counts/holdout/README.md)、Umit Kavala（ZereData）の[Bin Picking Dataset v1.2](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/dense_media/README.md)は公開合成32枚です。画像を抽出し、名前を置き換え、位置や数を計算しました。[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)です。
- Humaid Tech Inc.（2026）のEgoViz-120から選定した実写5本は、コマを抽出・時刻対応し、縮小版や質問に対応するパネルを作成しました。[原本と変更内容](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/storage_media/attribution.jsonl)と[配布元](https://huggingface.co/datasets/humaidtech/EgoViz-120)を参照してください。[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)です。
- Perception Test は Copyright 2022 DeepMind Technologies Limited。[公式の配布情報](https://github.com/google-deepmind/perception_test#license-and-disclaimer)、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)、[動画別の記録と加工内容](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/perception_media/CREDITS.md)。訓練分割から25本のMP4を抽出し、選定したフレームのJPEG、時刻表、対象の注釈を作成しています。
- 自作3D合成のRGB画像、PNGマスク、EXRの物体番号などは[生成手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/render3d/README.md)に従って作成しました。その他の映像からの検出値・照合結果については[素材一覧と制約](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/experiments/016/MATERIALS.md)を参照してください。
