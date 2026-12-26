# 収納物を過去の画像から探す追加試験

[比較計画](PLAN.md) ｜ [対象・方式・時刻の固定記録](registration.json) ｜ [判定用の仮記録](../../../experiments/016/storage_replay/reports/questions.tsv) ｜ [認識からの分岐](../recognition/README.md)

## 検索範囲の確認

[軽量取得の手順1と2](../../MINIMAL.md)で環境を用意する。完全なクローンなら最初の3行は省く。計画とテストを確認するだけならGPU、重み、録画の取得は不要。

~~~powershell
Get-Content -Encoding ascii reproduce/sparse-perception.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii reproduce/sparse-probes.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii reproduce/sparse-storage-search.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/storage_search.py --plan
& $p -B -X utf8 reproduce/test_storage_search.py
~~~

[固定した計画](https://github.com/TakashiSasaki/SceneGraph/blob/68907480/reproduce/inventory/storage-v1/PLAN.md)と時刻・カメラの表から、検索前に分かる上限を調べた。頭部のみでは延べ93コマ、手首を含む場合は延べ112コマ。同じコマが複数の質問で候補になる。頭部の画像だけでは手首が正解候補の2問で最後の直接観測コマを返せない。手首を含む54枚では最後の直接観測は全15問にある。仮の参照コマがすべて揃うのは頭部だけで10問、手首を加えると13問。残る2問はどちらも `u01_left:00000583` が認識対象外。

撮影は Humaid Tech Inc.（2026）[EgoViz-120](https://huggingface.co/datasets/humaidtech/EgoViz-120)。[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) に従い、[録画別の加工と出典](../../../experiments/016/storage_media/attribution.jsonl)を添える。5収録の中での時間を指定した開発用検索。実物台帳・人の審査を伴う独立試験は別途必要。
