# 物品の検出から検索順位までをCPUで検算する

[初めての追試](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-recognition-20261226/reproduce/MINIMAL.md)の取得手順で `--branch master` を `--branch evidence-recognition-20261226` に替え、[認識と検索の手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-recognition-20261226/reproduce/RECOGNITION.md)に進んでください。[各ZIPの容量とSHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-recognition-20261226/reproduce/assets.json)を公開しています。

- [実写11本から36枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-recognition-20261226/reproduce/inventory/scene-v1/README.md)の検索16,632件と、[5系列の収納54枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-recognition-20261226/reproduce/inventory/storage-v1/README.md)の検索2,550件を比較できます。順位は保存済みベクトルから再計算できます。
- [家庭用品24枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-recognition-20261226/reproduce/inventory/household-v1/README.md)は、可視領域と検出枠を照合する14方式、商品を検索する15方式の記録です。商品検索の単体側では従来の `016-observations` も使います。別途、合成6枚の認識の記録も収録しました。
- 計120枚の検出配列600件、説明・グラフ1,920件を復元し、前段欠損や打ち切りも確認できます。上位に入った枠が正しいかを調べる開発・補助試験です。現物の所在や不在の正解率を示すものではありません。

追加分は10 ZIP、89,800,919バイトです。`016-snapshots` は6 ZIP、89,579,298バイト。サーバーのログを読みたいときは残りの4本も指定します。モデル重みは含みません。検出後の処理を再現するため、初回に登録済みのトークナイザーを取得します。公開動画11本から元画像を抽出する場合は別途配布元からの取得が必要です。

## 出典

[実写の作者と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-recognition-20261226/experiments/016/independent_media/README.md)は各配布元の表示に従い、静止画を選んで認識・検索に使用しました。[EgoViz-120](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-recognition-20261226/experiments/016/storage_media/attribution.jsonl)はHumaid Tech Inc.（2026）、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。視点ごとに取り出した画像を時刻付きで使用しました。[YCB-Video](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-recognition-20261226/experiments/016/household_media/README.md)はBOP配布からRGBと可視・投影マスクを抽出しました。Copyright (c) 2017 Yu Xiang / Robotics and State Estimation Lab at The University of Washington。[MIT Licenseと著作権表示の全文](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-recognition-20261226/experiments/016/household_media/YCB_LICENSE.txt)を資料とともに保持してください。
