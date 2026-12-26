# 公開動画50本と静止画38枚での検出・検索の追試

[必要な分だけ取得する手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-perception-20261226/reproduce/PERCEPTION.md) ｜ [配布台帳](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-perception-20261226/reproduce/assets.json) ｜ [実験結果の索引](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-perception-20261226/reproduce/inventory/README.md)

- [開発25本の出し入れ](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-perception-20261226/experiments/016/perception_eval/individual/RESULTS.md)では、Qwen・Gemmaそれぞれの単体、一括で検出した物体の追加、単語別に検出した物体の追加を比較しました。8枚組204区間に対する6条件の生応答1,224件を収録しました。
- [検証25本の最終目撃](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-perception-20261226/experiments/016/perception_valid/RESULTS.md)では、検出の方式を変えて、同じコマで物と容器が見つかるか、最後に見えた時刻と位置を探せるかを調べました。元動画25本、抽出した1,237枚、検出対象640枚に対するGrounding DINOの配列7,040件を収録しました。
- 公開写真38枚の単語別検出は、50語を個別に与えた1,900件の配列と、それを使った4条件152件の処理記録です。元画像は既存の `016-images` にあります。
- 停止、修正、再開を含むキューの記録は `dispatch-371-397` と `dispatch-398-398` に分けました。途中の失敗を削除せずに残しました。

8 ZIP、1,604,724,490バイトを追加しました。モデルの重みは含みません。Gitだけで再採点する場合は、[軽量取得の手順1](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-perception-20261226/reproduce/MINIMAL.md)の `--branch master` を `--branch evidence-perception-20261226` に替え、[動画の追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-perception-20261226/reproduce/PERCEPTION.md)を実行してください。開発側の入力は既存の `016-perception-frames` です。

動画と注釈は [Perception Test](https://github.com/google-deepmind/perception_test)、Copyright 2022 DeepMind Technologies Limited、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。公式の[開発側](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-perception-20261226/experiments/016/perception_media/CREDITS.md)と[検証側](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-perception-20261226/experiments/016/perception_valid/media/README.md)の素材から動画と注釈を選定し、MP4を抽出、時刻を記録、コマをJPEGへ変換しました。再利用時には出典、権利表示、ライセンス、変更内容を引き継いでください。実験結果は、現物の所在を確認した独立評価には含めません。
