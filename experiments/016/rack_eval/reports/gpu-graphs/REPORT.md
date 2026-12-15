# LOCO 公開枠299件と派生12問

位置のみ・標準語・拡張語はそれぞれ独立に一対一で対応。分母はパレット89、小型コンテナ208、スチレージ2。未対応候補は誤検出とは断定できない。

| 条件 | 正常 / 6 | 候補 | 位置のみ | 標準語 | 拡張語 | パレット | 小型 | スチレージ | 拡張語の未対応候補 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| common/R2-D | 6 | 40 | 5 | 0 | 5 | 0 | 5 | 0 | 35 |
| common/R2-geo | 6 | 40 | 5 | 0 | 5 | 0 | 5 | 0 | 35 |
| common/R2-low | 6 | 88 | 16 | 0 | 14 | 0 | 14 | 0 | 74 |
| common/R2-cap12 | 6 | 31 | 5 | 0 | 5 | 0 | 5 | 0 | 26 |
| common/R1-Q | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| common/R1-G | 1 | 21 | 4 | 3 | 4 | 3 | 1 | 0 | 17 |
| common/R3-Q | 6 | 40 | 5 | 0 | 5 | 0 | 5 | 0 | 35 |
| common/R3-G | 5 | 38 | 5 | 0 | 5 | 0 | 5 | 0 | 33 |
| common/R4-Q | 4 | 28 | 5 | 0 | 5 | 0 | 5 | 0 | 23 |
| common/R4-G | 1 | 14 | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| common/R6-noD-Q | 1 | 13 | 3 | 2 | 3 | 2 | 1 | 0 | 10 |
| common/R6-noD-G | 1 | 13 | 3 | 2 | 3 | 2 | 1 | 0 | 10 |
| common/R6-withD-Q | 1 | 14 | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| common/R6-withD-G | 1 | 14 | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| logistics/R2-D | 6 | 38 | 11 | 3 | 9 | 3 | 6 | 0 | 29 |
| logistics/R2-geo | 6 | 38 | 11 | 3 | 9 | 3 | 6 | 0 | 29 |
| logistics/R2-low | 6 | 64 | 17 | 3 | 15 | 3 | 11 | 1 | 49 |
| logistics/R2-cap12 | 6 | 32 | 11 | 3 | 9 | 3 | 6 | 0 | 23 |
| single/R2-D | 6 | 161 | 30 | 11 | 29 | 9 | 19 | 1 | 132 |
| single/R2-geo | 6 | 161 | 30 | 11 | 29 | 9 | 19 | 1 | 132 |
| single/R2-low | 6 | 261 | 42 | 13 | 42 | 10 | 31 | 1 | 219 |
| single/R2-cap12 | 6 | 72 | 12 | 4 | 11 | 4 | 6 | 1 | 61 |

## 公開された枠から決まる2問を各写真で評価

左側の小型コンテナの個数、中心が最も下にあるパレットの順に採点。平均絶対誤差は個数を返した写真のみ。集合一致は個数と全ての対象枠が対応した場合。

| 条件 | 語彙 | 個数一致 / 6 | 集合一致 / 6 | 平均絶対誤差 | 左側の対応 / 71 | 最下パレット / 6 | 候補内 / 6 | 合計 / 12 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| common/R2-D | standard | 0 | 0 | 11.83 | 0 | 0 | 0 | 0 |
| common/R2-D | expanded | 0 | 0 | 11.50 | 3 | 0 | 0 | 0 |
| common/R2-geo | standard | 0 | 0 | 11.83 | 0 | 0 | 0 | 0 |
| common/R2-geo | expanded | 0 | 0 | 11.50 | 3 | 0 | 0 | 0 |
| common/R2-low | standard | 0 | 0 | 11.83 | 0 | 0 | 0 | 0 |
| common/R2-low | expanded | 0 | 0 | 10.17 | 9 | 0 | 0 | 0 |
| common/R2-cap12 | standard | 0 | 0 | 11.83 | 0 | 0 | 0 | 0 |
| common/R2-cap12 | expanded | 1 | 1 | 11.17 | 3 | 0 | 0 | 1 |
| common/R1-Q | standard | 0 | 0 | 11.75 | 0 | 0 | 0 | 0 |
| common/R1-Q | expanded | 0 | 0 | 11.75 | 0 | 0 | 0 | 0 |
| common/R1-G | standard | 0 | 0 | 25.00 | 0 | 0 | 0 | 0 |
| common/R1-G | expanded | 0 | 0 | 19.00 | 0 | 0 | 0 | 0 |
| common/R3-Q | standard | 0 | 0 | 11.83 | 0 | 0 | 0 | 0 |
| common/R3-Q | expanded | 0 | 0 | 11.33 | 3 | 0 | 0 | 0 |
| common/R3-G | standard | 0 | 0 | 13.00 | 0 | 0 | 0 | 0 |
| common/R3-G | expanded | 0 | 0 | 12.60 | 3 | 0 | 0 | 0 |
| common/R4-Q | standard | 0 | 0 | 11.75 | 0 | 0 | 0 | 0 |
| common/R4-Q | expanded | 0 | 0 | 11.25 | 3 | 0 | 0 | 0 |
| common/R4-G | standard | 0 | 0 | 25.00 | 0 | 0 | 0 | 0 |
| common/R4-G | expanded | 0 | 0 | 22.00 | 0 | 0 | 0 | 0 |
| common/R6-noD-Q | standard | 0 | 0 | 25.00 | 0 | 0 | 0 | 0 |
| common/R6-noD-Q | expanded | 0 | 0 | 22.00 | 0 | 0 | 0 | 0 |
| common/R6-noD-G | standard | 0 | 0 | 25.00 | 0 | 0 | 0 | 0 |
| common/R6-noD-G | expanded | 0 | 0 | 22.00 | 0 | 0 | 0 | 0 |
| common/R6-withD-Q | standard | 0 | 0 | 25.00 | 0 | 0 | 0 | 0 |
| common/R6-withD-Q | expanded | 0 | 0 | 22.00 | 0 | 0 | 0 | 0 |
| common/R6-withD-G | standard | 0 | 0 | 25.00 | 0 | 0 | 0 | 0 |
| common/R6-withD-G | expanded | 0 | 0 | 22.00 | 0 | 0 | 0 | 0 |
| logistics/R2-D | standard | 0 | 0 | 11.33 | 0 | 1 | 1 | 1 |
| logistics/R2-D | expanded | 0 | 0 | 11.00 | 4 | 1 | 1 | 1 |
| logistics/R2-geo | standard | 0 | 0 | 11.33 | 0 | 1 | 1 | 1 |
| logistics/R2-geo | expanded | 0 | 0 | 11.00 | 4 | 1 | 1 | 1 |
| logistics/R2-low | standard | 0 | 0 | 11.17 | 0 | 1 | 1 | 1 |
| logistics/R2-low | expanded | 0 | 0 | 9.67 | 9 | 1 | 1 | 1 |
| logistics/R2-cap12 | standard | 0 | 0 | 11.33 | 0 | 1 | 1 | 1 |
| logistics/R2-cap12 | expanded | 0 | 0 | 10.83 | 4 | 1 | 1 | 1 |
| single/R2-D | standard | 0 | 0 | 11.00 | 1 | 1 | 1 | 1 |
| single/R2-D | expanded | 0 | 0 | 8.33 | 11 | 1 | 1 | 1 |
| single/R2-geo | standard | 0 | 0 | 11.00 | 1 | 1 | 1 | 1 |
| single/R2-geo | expanded | 0 | 0 | 8.33 | 11 | 1 | 1 | 1 |
| single/R2-low | standard | 0 | 0 | 10.67 | 1 | 1 | 1 | 1 |
| single/R2-low | expanded | 1 | 0 | 9.50 | 16 | 1 | 1 | 2 |
| single/R2-cap12 | standard | 0 | 0 | 11.50 | 0 | 0 | 0 | 0 |
| single/R2-cap12 | expanded | 1 | 1 | 10.50 | 3 | 0 | 0 | 1 |

[採点規則と対象外の範囲](../../README.md) ・ [問別の詳細](questions.jsonl) ・ [集計](summary.json)
