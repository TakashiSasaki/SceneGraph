# 実験012：物体数も伝えない自由記述

011と同じ342個の保存済みcrop、同じ実行環境・生成設定・順序で、指示文から物体数だけを削除して自由記述させる。画像そのもの以外に対象物体の数・ID・ラベル・BBox・関係ラベルは伝えない。画像とprompt以外の群情報は評価・再現のため別ファイルに保存するがモデルに渡さない。011のprompt `Focus on the {count} relevant objects in this image. What are those {count} objects, and what visible relationships exist among them? ...` の `{count} ` を2箇所で削除し他は同一。関係と方向の自由文正答は独立確認が必要であり、語の出現を正解とみなさない。011の審査表は変更しない。比較には同一cropの対応結果を使用。語彙共起は011で事後作成した同じ辞書を再利用し参考のみ、評価の単位と疑わしさを記録。40の正解bbox指定cropとQwen候補の2〜4個の302組を別々に報告。既存画像を繰り返す探索的実験で一般化しない。
