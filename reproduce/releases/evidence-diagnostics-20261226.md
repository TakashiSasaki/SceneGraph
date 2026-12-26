# 追加の診断10実行を保存した版

[追試手順と分析での注意](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/reproduce/EXTRA_RUNS.md) ｜ [条件別の終了理由](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/reproduce/inventory/auxiliary/conditions.tsv) ｜ [入力337種類の照合値](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/reproduce/inventory/auxiliary/images.tsv) ｜ [全ZIPのサイズとSHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/reproduce/assets.json)

過去の実験015・016の1,538件を、条件・入力・応答まで追えるようにしました。上限による打ち切り27件と形式不正15件を含みます。標準ライブラリで検算できます。

|取得名|内容|件数|
|---|---|---:|
|`015-diagnostics`|無情報画像、正解枠、候補順、犬と馬の画像|689|
|`016-limit`|Gemmaの再確認で変えた出力上限と推論予算|315|
|`016-objects-inventory`|収納用品の公開写真の候補列挙|336|
|`016-order`|本棚、倉庫、日用品の出力順|158|
|`016-ordered`|時系列の引用指示|40|
|`diagnostics-logs`|任意のサービスログ|18本|

5件の本体は合計209,957,393バイト。ログを含む6 ZIPで210,201,263バイト、5,921ファイル。モデルの重みは含みません。

```powershell
git clone --depth 1 --branch evidence-diagnostics-20261226 https://github.com/TakashiSasaki/SceneGraph.git
Set-Location SceneGraph
python -S reproduce/restore.py --link diagnostics
python -S reproduce/extra_runs.py
```

## 出典と加工

[最初の配布版の利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/reproduce/RELEASE.md)と次の作者表示を維持する。対象物の周囲を切り出し、一部は再圧縮または複数コマを配置した。送信データを保存した条件には元の画像バイト列が入る。

- Open Imagesの[初期画像](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/experiments/001/ATTRIBUTION.md)、[開発40枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/experiments/003/ATTRIBUTION.md)、[収納用品](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/experiments/016/objects_media/credits.jsonl)、[本棚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/experiments/016/books_media/credits.jsonl)は[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)。[倉庫の出典](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/experiments/016/rack_media/credits.jsonl)も参照。
- [YCB-Video](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/experiments/016/household_media/README.md)のRGBを使用。[2件の著作権表示とMIT License](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/experiments/016/household_media/YCB_LICENSE.txt)は `016-order` にも収録した。
- [収納の映像](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-diagnostics-20261226/experiments/016/storage_media/attribution.jsonl)はHumaid Tech Inc.（2026）、EgoViz-120、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。質問時点以前の静止画を選び、番号を付けて並べた。
