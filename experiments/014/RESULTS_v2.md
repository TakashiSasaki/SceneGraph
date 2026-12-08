# 実験014：自動集計（人手審査前）

003と同じ40画像、画像ごとに事前選定した正例1関係のみ。両端のラベルとIoU>=0.5、述語・向きが一致したとき回収。未注釈の予測を負例としないため適合率は計算しない。未完了・失敗を回収なしに含む。自由文が正しいか、曖昧な対象の対応が妥当かは人手未確認。

| 方法 | 両端あり | 対象関係回収 | 出力状態 |
|---|---:|---:|---|
| direct_qwen | 34/40 | 19/40 | {"ok": 40} |
| choice_qwen | 34/40 | 19/40 | {"ok": 1102} |
| full_qwen_to_qwen | 34/40 | 14/40 | {"ok": 38, "missing": 2} |
| pair_qwen_to_qwen | 34/40 | 4/40 | {"ok": 1085, "missing": 17} |
| full_qwen_to_gemma | 34/40 | 13/40 | {"ok": 38, "missing": 2} |
| pair_qwen_to_gemma | 34/40 | 18/40 | {"ok": 1085, "missing": 17} |
| direct_gemma | 34/40 | 9/40 | {"ok": 40} |
| choice_gemma | 34/40 | 23/40 | {"ok": 1102} |
| full_gemma_to_qwen | 34/40 | 7/40 | {"ok": 40} |
| pair_gemma_to_qwen | 34/40 | 11/40 | {"ok": 1102} |
| full_gemma_to_gemma | 34/40 | 12/40 | {"ok": 40} |
| pair_gemma_to_gemma | 34/40 | 16/40 | {"ok": 1102} |

画像別の一致・候補・出力状態・失敗分類は analysis_v2.json を参照。relation_or_direction_mismatch は関係の欠落・別述語・逆方向をまとめた分類であり、原因を断定しない。ペア条件の一部失敗があっても別ペアから回収すれば成功とする。失敗出力や欠測を除外した性能ではない。

同一40画像を繰り返し使った探索的試験。候補と切出しに関係対象以外が入る場合、自然文からのID対応は不確か。入力・生応答・設定は runs/full_image_v2、runs/pairs_v2、pairs.jsonl、WORKPLAN.md を参照。
