[実験結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-linked-20261222/reproduce/cases/location/linked/RESULTS.md) ｜ [公開記録の検算と新規推論](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-linked-20261222/reproduce/cases/location/linked/README.md) ｜ [資料とSHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-linked-20261222/reproduce/assets.json)

同じ24枚をGrounding DINOで検出し直し、Gemma・Qwenに新しい入力で140件を質問しました。最大3候補、関係だけを答える条件では実写16問の一致はQwenが5→3問、Gemmaが3→3問。Gemmaも正解の写真が1件入れ替わりました。合成8問は両モデルとも1問のままです。

`cpu-linked-first.zip` は657,410バイト、438ファイル分。[軽量な追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-linked-20261222/reproduce/MINIMAL.md)で `--branch evidence-linked-20261222` を指定して手順1・2を実行後、約34.4 MiBを追加取得して検算できます。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-locate-first cpu-detector-first cpu-linked-first
& $p -B -X utf8 reproduce/linked.py first --verify --compare
& $p -B -X utf8 reproduce/linked_changes.py
~~~

モデルを推論し直す場合は別のラベルを使います。既存の写真、試行、検出配列を参照し、新旧のグラフのIDと参照の対応を別々に計算します。[素材と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-linked-20261222/reproduce/RELEASE.md)を参照してください。
