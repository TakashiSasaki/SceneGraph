# 実験016　物品と収納先の向き・実写の検索順位・過去の記録の効果

**GPUで別の推論を行う場合の訂正**　このタグでは段階を省略せず、各試行で `run sample01 $sample prepare D`、続いて別プロセスで `run sample01 $sample Q G verifyQ verifyG` を実行してください。[修正済みのコマンド](https://github.com/TakashiSasaki/SceneGraph/blob/master/reproduce/PILOTS.md)を掲載しました。保存データを使う手順1・2には影響しません。

[図と矢印を重ねた比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/evidence-pilots-20261227/reproduce/inventory/diagrams/view.html) ｜ [追試の3段階](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pilots-20261227/reproduce/PILOTS.md) ｜ [ファイル数と照合値](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pilots-20261227/reproduce/assets.json)

- [合成図8枚](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pilots-20261227/reproduce/inventory/diagrams/README.md)の194物品を枠と親子関係で照合。物品と親の両方に候補枠があっても矢印が逆の例を確認できます。
- [実写8収録](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pilots-20261227/reproduce/inventory/ego-search/README.md)で日本語80問の候補を比較。文字、E5、SigLIP、順位統合の10,240件を再現できます。
- [約19秒の箱の映像](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pilots-20261227/reproduce/inventory/box-anchors/README.md)では、記録を残す効果と同一物品の追跡を分けています。実写の候補件数は物理的な所在の正答数を示しません。

今回の8 ZIPは、3試行の推論資料と各サービスログ、実写の検索用の CPU 処理記録、実行順445〜451件目の記録です。推論結果は初期段階を含む完了時点の複製です。旧版に重ねず、復元時に別のフォルダーを使います。元の図は [016-demo-inputs](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-checkpoints-20261227)、実写は [finder-evidence](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-finder-20261222) から復元できます。モデルの重みは再配布していません。

実写の出典は [Humaid, EgoViz-120 (2026)](https://huggingface.co/datasets/humaidtech/EgoViz-120)、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) です。撮影時刻に対応する画像を左側頭部カメラから抽出しています。[元のファイルとクレジット](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pilots-20261227/experiments/016/ego_attribution.json)も参照できます。
