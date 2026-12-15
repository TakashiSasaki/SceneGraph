# 別20配置40枚での直接個数とDINO

採点記録の照合・報告時刻：2026-12-15T18:46:57+09:00。WISDOM-Real trainの別20配置・2視点。初回に全trainのマスク統計を調査済みで、初回結果を見た後の追加比較。独立した別環境の評価ではない。

直接回答の個数一致はQwen 19/40、Gemma 21/40、DINO full 10/40。平均絶対誤差は各0.55、0.55、1.60個。どちらの直接回答も今回の写真では誤差が小さかったが、個々の位置や隠れた実物を正しく把握したかは分からない。

[公開可視マスクと画像](../reports-v1/compare.html) ｜ [画像別スコア](reports/bin-wisdom-direct-v1/scores.jsonl) ｜ [応答の根拠](reports/bin-wisdom-direct-v1/observations.jsonl) ｜ [集計](reports/bin-wisdom-direct-v1/summary.json)

## 全40画像の個数

| 条件 | 回答 | 個数一致 | MAE（回答済み） | 両視点とも回答 | 両視点とも一致 |
|---|---:|---:|---:|---:|---:|
| R2-D/original | 40/40 | 2/40 | 4.200 | 20/20 | 0/20 |
| R2-D/full | 40/40 | 10/40 | 1.600 | 20/20 | 2/20 |
| C-Q | 40/40 | 19/40 | 0.550 | 20/20 | 7/20 |
| C-G | 40/40 | 21/40 | 0.550 | 20/20 | 4/20 |

直接回答は個数のみで位置の根拠を伴わない。欠測は一致なしに数え、MAEは回答できた画像だけで計算。両視点はそれぞれの公開可視マスクと比較する。

## DINO fullとの差（両方式が回答した画像）

| 比較 | 対応画像 | 絶対誤差が減少 | 同じ | 増加 | 一致を獲得 | 一致を喪失 | MAE差 |
|---|---:|---:|---:|---:|---:|---:|---:|
| full → C-Q | 40 | 23 | 15 | 2 | 11 | 2 | -1.050 |
| full → C-G | 40 | 23 | 11 | 6 | 16 | 5 | -1.050 |

MAE差は直接回答の絶対誤差からfullの絶対誤差を引いた平均。負なら誤差の減少。

## QwenとGemmaの重なり

40画像で両方一致12、Qwenのみ一致7、Gemmaのみ一致9、どちらも一致しない12。不一致には失敗・欠測を含む。

## 画像別の例

公開可視個体数に対する回答数。リンク先は既存の公開マスクとDINO枠。個数が一致しても誤りが相殺され得る。

### 両モデル一致・DINO full不一致（8枚）

| 配置 | 視点 | 画像 | 正解数 | DINO original | DINO full | Qwen | Gemma |
|---:|---|---|---:|---:|---:|---:|---:|
| 385 | low-res | [b34190b1beb2d9e31](../reports-v1/compare.html#b34190b1beb2d9e31) | 2 | 7 | 1 | 2 | 2 |
| 71 | high-res | [b35b5e7781c5bfd2d](../reports-v1/compare.html#b35b5e7781c5bfd2d) | 3 | 12 | 4 | 3 | 3 |
| 58 | high-res | [b674c678942991882](../reports-v1/compare.html#b674c678942991882) | 3 | 9 | 4 | 3 | 3 |

### Qwenのみ一致（7枚）

| 配置 | 視点 | 画像 | 正解数 | DINO original | DINO full | Qwen | Gemma |
|---:|---|---|---:|---:|---:|---:|---:|
| 71 | low-res | [b11196411b6633226](../reports-v1/compare.html#b11196411b6633226) | 3 | 5 | 4 | 3 | 4 |
| 47 | low-res | [b24158b8c8a35bebf](../reports-v1/compare.html#b24158b8c8a35bebf) | 3 | 8 | 3 | 3 | 4 |
| 372 | low-res | [b39807c541b55d3e7](../reports-v1/compare.html#b39807c541b55d3e7) | 2 | 12 | 2 | 2 | 3 |

### Gemmaのみ一致（9枚）

| 配置 | 視点 | 画像 | 正解数 | DINO original | DINO full | Qwen | Gemma |
|---:|---|---|---:|---:|---:|---:|---:|
| 77 | low-res | [b05e4b238fa153928](../reports-v1/compare.html#b05e4b238fa153928) | 3 | 5 | 4 | 2 | 3 |
| 82 | low-res | [b18e44c66da4bf83c](../reports-v1/compare.html#b18e44c66da4bf83c) | 5 | 7 | 4 | 4 | 5 |
| 363 | high-res | [b2836ac0cda1cc2e3](../reports-v1/compare.html#b2836ac0cda1cc2e3) | 7 | 7 | 3 | 6 | 7 |

### DINO fullのみ一致（1枚）

| 配置 | 視点 | 画像 | 正解数 | DINO original | DINO full | Qwen | Gemma |
|---:|---|---|---:|---:|---:|---:|---:|
| 3 | low-res | [b44810752b1773ade](../reports-v1/compare.html#b44810752b1773ade) | 6 | 10 | 6 | 5 | 7 |

## 40画像の内訳

| 配置 | 視点 | 画像 | 正解数 | DINO original | DINO full | Qwen | Gemma |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | high-res | [bec1b373745634799](../reports-v1/compare.html#bec1b373745634799) | 3 | 4 | 1 | 3 | 3 |
| 1 | low-res | [b7ef9f4ad9c348714](../reports-v1/compare.html#b7ef9f4ad9c348714) | 3 | 5 | 3 | 3 | 2 |
| 3 | high-res | [b8ea96f99530d2ef8](../reports-v1/compare.html#b8ea96f99530d2ef8) | 5 | 11 | 4 | 5 | 6 |
| 3 | low-res | [b44810752b1773ade](../reports-v1/compare.html#b44810752b1773ade) | 6 | 10 | 6 | 5 | 7 |
| 25 | high-res | [b3b43478dc411434f](../reports-v1/compare.html#b3b43478dc411434f) | 7 | 9 | 4 | 6 | 8 |
| 25 | low-res | [bc51ed880472e88fd](../reports-v1/compare.html#bc51ed880472e88fd) | 6 | 9 | 3 | 6 | 6 |
| 37 | high-res | [b3b88ecc38dd7e240](../reports-v1/compare.html#b3b88ecc38dd7e240) | 7 | 13 | 6 | 6 | 6 |
| 37 | low-res | [b7ad4faf1fe3dea5c](../reports-v1/compare.html#b7ad4faf1fe3dea5c) | 6 | 8 | 4 | 6 | 6 |
| 43 | high-res | [b8c550350b065d7cc](../reports-v1/compare.html#b8c550350b065d7cc) | 7 | 8 | 3 | 6 | 7 |
| 43 | low-res | [ba383ab3b308b0a30](../reports-v1/compare.html#ba383ab3b308b0a30) | 7 | 11 | 6 | 6 | 11 |
| 46 | high-res | [b643b0e7bcd75a3f6](../reports-v1/compare.html#b643b0e7bcd75a3f6) | 6 | 12 | 4 | 5 | 5 |
| 46 | low-res | [b59a5a438788c967a](../reports-v1/compare.html#b59a5a438788c967a) | 6 | 10 | 6 | 5 | 6 |
| 47 | high-res | [b8a380d47f5509409](../reports-v1/compare.html#b8a380d47f5509409) | 3 | 4 | 2 | 3 | 3 |
| 47 | low-res | [b24158b8c8a35bebf](../reports-v1/compare.html#b24158b8c8a35bebf) | 3 | 8 | 3 | 3 | 4 |
| 58 | high-res | [b674c678942991882](../reports-v1/compare.html#b674c678942991882) | 3 | 9 | 4 | 3 | 3 |
| 58 | low-res | [b9e14888420248d49](../reports-v1/compare.html#b9e14888420248d49) | 3 | 8 | 3 | 3 | 4 |
| 62 | high-res | [b784d74d4fedafb7e](../reports-v1/compare.html#b784d74d4fedafb7e) | 4 | 9 | 2 | 3 | 4 |
| 62 | low-res | [b0cac75395f94ca05](../reports-v1/compare.html#b0cac75395f94ca05) | 4 | 8 | 3 | 3 | 5 |
| 64 | high-res | [b755bda5ea0fc7afc](../reports-v1/compare.html#b755bda5ea0fc7afc) | 3 | 11 | 3 | 3 | 3 |
| 64 | low-res | [b777067206df55de8](../reports-v1/compare.html#b777067206df55de8) | 3 | 7 | 4 | 2 | 3 |
| 71 | high-res | [b35b5e7781c5bfd2d](../reports-v1/compare.html#b35b5e7781c5bfd2d) | 3 | 12 | 4 | 3 | 3 |
| 71 | low-res | [b11196411b6633226](../reports-v1/compare.html#b11196411b6633226) | 3 | 5 | 4 | 3 | 4 |
| 77 | high-res | [b9d6c8989aaf48326](../reports-v1/compare.html#b9d6c8989aaf48326) | 3 | 8 | 4 | 2 | 2 |
| 77 | low-res | [b05e4b238fa153928](../reports-v1/compare.html#b05e4b238fa153928) | 3 | 5 | 4 | 2 | 3 |
| 82 | high-res | [bd5fec4dd6b3aa87f](../reports-v1/compare.html#bd5fec4dd6b3aa87f) | 5 | 5 | 1 | 4 | 4 |
| 82 | low-res | [b18e44c66da4bf83c](../reports-v1/compare.html#b18e44c66da4bf83c) | 5 | 7 | 4 | 4 | 5 |
| 113 | high-res | [b3ad03078a60d34ad](../reports-v1/compare.html#b3ad03078a60d34ad) | 8 | 6 | 2 | 6 | 7 |
| 113 | low-res | [bf9abd5a9b97b6534](../reports-v1/compare.html#bf9abd5a9b97b6534) | 8 | 6 | 2 | 7 | 7 |
| 363 | high-res | [b2836ac0cda1cc2e3](../reports-v1/compare.html#b2836ac0cda1cc2e3) | 7 | 7 | 3 | 6 | 7 |
| 363 | low-res | [b6768e8034d997ecf](../reports-v1/compare.html#b6768e8034d997ecf) | 7 | 14 | 5 | 6 | 7 |
| 371 | high-res | [be99794f904fdf724](../reports-v1/compare.html#be99794f904fdf724) | 2 | 9 | 2 | 2 | 2 |
| 371 | low-res | [bff8a121f15f6dcff](../reports-v1/compare.html#bff8a121f15f6dcff) | 2 | 8 | 2 | 2 | 2 |
| 372 | high-res | [be073bf03d86ad593](../reports-v1/compare.html#be073bf03d86ad593) | 2 | 9 | 2 | 2 | 2 |
| 372 | low-res | [b39807c541b55d3e7](../reports-v1/compare.html#b39807c541b55d3e7) | 2 | 12 | 2 | 2 | 3 |
| 385 | high-res | [bac20b4b035449502](../reports-v1/compare.html#bac20b4b035449502) | 2 | 12 | 3 | 2 | 2 |
| 385 | low-res | [b34190b1beb2d9e31](../reports-v1/compare.html#b34190b1beb2d9e31) | 2 | 7 | 1 | 2 | 2 |
| 393 | high-res | [b6a6e4d1ebbba116d](../reports-v1/compare.html#b6a6e4d1ebbba116d) | 8 | 6 | 4 | 7 | 9 |
| 393 | low-res | [b58cc65ce1b2c2b59](../reports-v1/compare.html#b58cc65ce1b2c2b59) | 8 | 12 | 5 | 7 | 7 |
| 398 | high-res | [bb62a834fe095ccf0](../reports-v1/compare.html#bb62a834fe095ccf0) | 5 | 8 | 4 | 5 | 6 |
| 398 | low-res | [b6fc1e3df1f18a0df](../reports-v1/compare.html#b6fc1e3df1f18a0df) | 6 | 10 | 4 | 5 | 6 |

正解は公開マスクの可視個体に限る。直接回答では位置の正しさ、隠れた実物の総数や親容器は採点できない。

## 再照合

固定済みscore.pyを引数なしで実行し、画像・要求・送信ハッシュ・選択試行・生応答・サーバー・公開画像とマスク、既存DINO集計から保存済み結果を再生成して照合した。review.py --checkは採点ファイルと報告を再照合する。再現にはGit外の画像・元アーカイブ・実行台帳が必要。
