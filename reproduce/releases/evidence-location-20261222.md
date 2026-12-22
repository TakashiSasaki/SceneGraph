# どの物品がどこにあるかを、24枚の写真で追試する

8場面の静止画で、物品・関係・すぐ上の収納先か右隣の物品がそろうかを調べました。DINOの検出から対象を選べる数を1件から最大3件にすると、関係だけを答える場合に実写16問でQwenは2→5問、Gemmaは4→3問が一致しました。合成8問ではいずれも1問でした。実写は仮の注釈を含む開発用資料です。

[結果と条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-location-20261222/reproduce/cases/location/RESULTS.md) ｜ [600行の判定表](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-location-20261222/reproduce/cases/location/trials.tsv) ｜ [再推論・比較画面の説明](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-location-20261222/reproduce/cases/location/README.md) ｜ [SHA-256の一覧](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-location-20261222/reproduce/assets.json)

追加の `cpu-locate-first.zip` は624,254バイト、437ファイル分です。画像は[公開した24枚](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-panel-20261222)を共用します。重み、GPU、PyTorchは不要です。[軽量な導入手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-location-20261222/reproduce/MINIMAL.md)で `--branch evidence-location-20261222` を使い、手順1と2の後に次を実行します。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-locate-first
& $p -B -X utf8 reproduce/locate.py first --verify --compare
& $p -B -X utf8 reproduce/locate_review.py first --check
& $p -B -X utf8 reproduce/locate_pairs.py
~~~

手元の `reproduce/cases/location/review.html` を開くと、写真に候補の枠を重ねて140応答と参照を比べられます。最後の再集計だけならGitにある表とPythonの標準ライブラリだけで実行できます。
