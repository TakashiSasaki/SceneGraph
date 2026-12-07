# 実験007：Qwen4 Q2 と Qwen3-VL 4B

2026-12-08。Qwen4-35B-A3B Q2_Kの画像入力をCPU+GPUで試し、003/004と同じOpen Images 40画像、物体・関係語彙、Qwen単体用prompt、JSON schema、IoU・関係向き基準で比較。Qwen3-VL 4B Q4_K_Mは004の上限1536の保存済み結果を利用する。異なるモデル・量子化・runtime・画像エンコーダ・実行日を含む比較でありモデルサイズだけの効果を示さない。Qwen4のreasoning設定は必ず記録し可能ならoffを使用、出力上限1536、temperature 0、seed 20261208、context 4096、1 slot、画像hash照合、正解は入力しない。まず別画像でテキストと画像のsmoke試験、同時にリソース状況を記録。GPUとCPU両方を使える設定を固定してから40画像を実施する。正常JSON、対象関係回収と対象両物体検出、失敗・時間・RAM/VRAMサンプル、前回との画像ごとの対応を記録。前の40画像は探索済みの少数セットであり精度一般化・未注釈のprecisionを主張しない。モデルとruntimeはGit外、URL・固定revision・SHAをGit内に保存する。
