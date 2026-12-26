[基本144枚と追加54視点の再計算手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-render-direct-20261226/reproduce/inventory/render-v1/README.md) ｜ [資材の一覧と検算値](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-render-direct-20261226/reproduce/assets.json)

実験016の合成8場面で、Qwen・Gemmaの直接生成とGrounding DINO Tinyの4設定を比較した時点の記録です。[台本と描画方法](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-render-direct-20261226/experiments/016/render3d/README.md)に基づき生成した画像を使いました。実際の倉庫や家庭の在庫の測定値ではありません。

基本144枚は240問と各1件の言い換え、4段階の検索を実施。倉庫と多段収納で追加した54視点は、同じ物を別の位置から見ることで、どれだけ見える物が増えたかの比較だけに使いました。正常な空出力、形式不正、上限に達した応答も記録しています。

今回追加した5 ZIPは129,818,000バイトです。復元名 `016-render-direct` は追加の撮影と認識台帳の3 ZIPで129,641,736バイト。サーバーログ2 ZIPと、前の配布版の `render` および `016-snapshot-render-pilot-v1` も使う場合は合計7 ZIP、220,613,647バイトです。通常の検算はCPUで実行できます。重みは含めていません。DINOのトークナイザーは初回に固定した版を取得します。

検索順位、物体の外接枠、関係の集計はGitに含まれる軽量資料でも照合できます。別の撮影場所での性能は未確定です。
