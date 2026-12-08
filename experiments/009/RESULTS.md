# 実験009：関係ごとの個別質問と負例

2026-12-08 JST。Qwen3-VL 4B Q4_K_Mと003の40画像を使用。元画像と同一の2候補を渡し、関係をまとめて列挙する方式と、関係×方向を1つずつ `yes/no/uncertain` で尋ねる方式を比較した。個別質問は4関係×2方向＝各組8回、`yes` だけを質問時のIDと方向に対応するエッジに変換。推論にGT関係を渡さない。

| 固定候補 | 関係列挙 | 個別質問 | 対象両端の候補あり |
|---|---:|---:|---:|
| 正解2物体を与える診断 | 19/40 | 34/40 | 40/40 |
| Qwen自身の先頭4ノードから2物体組 | 15/40 | 21/40 | 23/40 |

003と同じ一画像一正例、両端のラベル・IoU≥0.5・述語・方向を採点。形式失敗は全体分母に残し、個別質問は失敗やno/uncertainをエッジにしない。正解候補では列挙と個別が両方回収19、個別のみ15、列挙のみ0、両方未回収6。Qwen候補では両方15、個別のみ6、列挙のみ0、両方未回収19。

## 負例と解釈

画像を助手が目視して暫定的に確認した逆方向20件（hat→wearing→person 10件、table→on→cup/wine glass/bottle 10件）について、個別質問は **17件でyes、3件でno、uncertain 0件**。列挙方式は同じ20件について4件でその逆方向のエッジを出した。列挙のこの20応答は全て正常。特に帽子が人をwearingする逆方向は10/10でyesだった。個別質問は正例回収を高める一方、今回の明示負例では誤肯定も大きく増えた。

負例は[確認表](NEGATIVE_REVIEW.md)と `negatives.jsonl` に保存。**確認者は実験を行った助手であり、独立した人間の確認ではない。** 利用者による人手確認を依頼中であり、指摘があればラベルを修正し再集計する。逆方向は簡単かつ2述語に偏るため、一般的なfalse positive率やprecisionと解釈しない。未注釈を負例扱いしない。手法の最終評価には多様な負例と独立した人手確認が必要。

補助分析でGTがon・対象が馬か自転車のとき同方向のridingも許すと、oracle列挙26/40・個別35/40、Qwen候補列挙17/40・個別23/40。厳密主指標と区別し、他の関係は対応させない。

列挙は主分析対象213件中32件が形式失敗（自己関係や未定義ID等）、個別質問1704件は全て形式正常。グラフ生成時にID参照を外部で対応付けることで形式失敗は減るが、それは意味的な正しさを保証しない。

## 経緯と候補の制約

実行中に初期oracleでは正解主語を常にn1としていたことに気付いた。方向の手掛かりになり得るため、その記録を残した上で画像IDに基づくSHA256順で端点順を決め、40組中22組で目的語がn1となるよう再実行。表と負例は補正後360応答を使用する。補正は実行中に気付いて固定した追加条件で、完全な事前登録ではない。`runs/` には最初の1917件、`runs-oracle-random/` は補正した360件を保存する。

Qwen候補は004の保存済みQwen出力の先頭4ノードを使用し、173の無向2物体ペアを作成した。先頭は信頼度順と限らない。Qwen候補の両端が存在しない17画像では、この固定候補のままでは対象関係を回収できない。対象40画像は以前の実験で見た小規模診断セットであり、モデルやプロンプトの一般的性能を示さない。候補に正解を渡すoracleは有利な診断である。

## コストと再現

正解候補40組＋Qwen候補173組、各組で列挙1回・個別8回の1917要求に、oracle補正360要求を追加し計2277要求。各回答で報告されたcached tokensは全件0。主比較の画像あたりHTTP要求時間の中央値は、oracle列挙0.91秒・個別4.80秒、Qwen候補列挙4.38秒・個別27.82秒。Qwen候補の全組の時間を合算し、画像読込・base64・候補生成・モデルロードを除く。

固定計画 [PLAN.md](PLAN.md)、候補 `groups.jsonl`、補正 `groups-oracle-random.jsonl`、暫定負例 `negatives.jsonl`。モデルと実行環境は[003の再現手順](../003/REPRODUCE.md)、画像作者・権利は[ATTRIBUTION.md](../003/ATTRIBUTION.md)。本体はGit外、取得元・SHA-256は `experiments/001/results/qwen-4b/model.json`。各要求のprompt・schema・入力hash、生応答、解釈後回答、時間、server logは各runフォルダに保存。`analysis.json` は画像別・負例別集計、`verification.json` は全2277応答の入力と状態の照合。

```powershell
.local/sgg-env/Scripts/python.exe experiments/009/prepare.py
.local/sgg-env/Scripts/python.exe experiments/009/run.py
.local/sgg-env/Scripts/python.exe experiments/009/prepare_random.py
.local/sgg-env/Scripts/python.exe experiments/009/run_oracle_random.py
.local/sgg-env/Scripts/python.exe experiments/009/evaluate.py
.local/sgg-env/Scripts/python.exe experiments/009/verify.py
```

補正後の候補manifestは保存済み `groups-oracle-random.jsonl` を使用。再実行は保存済み結果を上書きするため別作業コピーで行う。`run_oracle_random.py` の進捗表示の分母1917は元runner由来で、実際にはoracle360件のみ。run設定のinput_scope文字列は旧008のDINOを指すが、009のQwen候補は `groups.jsonl` と各requestの記録が正しい。評価コードの003関数importは003の集計を再生成する。
