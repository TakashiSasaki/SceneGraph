# 収納物を過去の画像から探す追加試験

[比較計画](PLAN.md) ｜ [対象・方式・時刻の固定記録](registration.json) ｜ [判定用の仮記録](../../../experiments/016/storage_replay/reports/questions.tsv) ｜ [認識からの分岐](../recognition/README.md)

## 検索範囲の確認

[軽量取得の手順1と2](../../MINIMAL.md)で環境を用意する。完全なクローンなら最初の3行は省く。計画とテストを確認するだけならGPU、重み、録画の取得は不要。

~~~powershell
Get-Content -Encoding ascii reproduce/sparse-perception.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii reproduce/sparse-probes.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii reproduce/sparse-storage-search.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/storage_search.py --plan
& $p -B -X utf8 reproduce/test_storage_search.py
~~~

[固定した計画](https://github.com/TakashiSasaki/SceneGraph/blob/68907480/reproduce/inventory/storage-v1/PLAN.md)と時刻・カメラの表から、検索前に分かる上限を調べた。頭部のみでは延べ93コマ、手首を含む場合は延べ112コマ。同じコマが複数の質問で候補になる。頭部の画像だけでは手首が正解候補の2問で最後の直接観測コマを返せない。手首を含む54枚では最後の直接観測は全15問にある。仮の参照コマがすべて揃うのは頭部だけで10問、手首を加えると13問。残る2問はどちらも `u01_left:00000583` が認識対象外。

撮影は Humaid Tech Inc.（2026）[EgoViz-120](https://huggingface.co/datasets/humaidtech/EgoViz-120)。[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) に従い、[録画別の加工と出典](../../../experiments/016/storage_media/attribution.jsonl)を添える。5収録の中での時間を指定した開発用検索。実物台帳・人の審査を伴う独立試験は別途必要。

## 15問で何が返ったか

2026年12月26日 JST ｜ [全170集計](scores.tsv) ｜ [問いごとの成績](detail.tsv.gz) ｜ [同じ問いでの増減](paired.tsv.gz) ｜ [入力枚数別の集計](window_sizes.tsv)

**DINOで物体の記録漏れが減っても、問いに合うコマが時刻順より安定して上位に来るとは確認できなかった。** 頭部と手首を合わせた15問で、最後の直接観測が上位3枚に入ったのはDINO 0.30の履歴で9件、新しい順で8件。固定したハッシュ順でも10件あった。

対象はAI仮記録が示す「最後に対象が直接見えたコマ」。同じ物に見える別コマ、後から目撃した容器、「中にあるかもしれない」という推定を、直接コマの代わりに数えない。下表はグラフについては履歴まで使う `history` で統一。説明文2種と順序の3対照を併記した。頭部のみの列を除いて頭部と手首の両方を使う。最後の列のみ分母10問、他は15問。

|方式|直接コマが候補にある|1位|上位3枚|全参照が上位5枚|頭部のみで上位3枚|4枚以上の10問で上位3枚|
|---|---:|---:|---:|---:|---:|---:|
|新しい順|15|8|8|5|6|3|
|古い順|15|3|9|5|11|4|
|固定したハッシュ順|15|3|10|7|10|5|
|Qwenの説明|6|1|3|3|3|1|
|Gemmaの説明|15|3|8|6|7|3|
|Qwen単体のグラフ|0|0|0|0|0|0|
|Gemma単体のグラフ|2|1|2|0|0|2|
|DINO 0.30|15|4|9|6|10|4|
|DINO 0.20|15|2|9|7|9|4|
|DINO 上位12枠|15|4|9|6|10|4|
|DINO 幾何による関係|15|3|8|6|9|3|
|DINO → Qwenが確認|14|6|8|6|8|3|
|DINO → Gemmaが確認|13|4|9|6|8|4|
|QwenとDINOの単純併合|9|3|7|4|7|4|
|上記をQwenが確認|9|4|8|4|8|5|
|GemmaとDINOの単純併合|2|0|2|0|0|2|
|上記をGemmaが確認|2|0|2|0|0|2|
|Qwen・Gemmaを併合、DINOの有無、確認役2種の計4方式|0|0|0|0|0|0|

### 結果を読む際の注意

- 15問中5問は区間内のコマが3枚以下。対象があれば上位3枚に入るため、[結果を見た後の補足集計](../../storage_windows.py)で入力が4枚以上の10問を分けた。頭部・手首の全コマを仮に一様な順に並べたときの期待値は1位3.56件、上位3枚8.19件。区間内の枚数を n とすると、各問いで対象コマがあれば min(k,n)/n、なければ0を足した値。固定ハッシュの10件はその1通り。統計的な優劣を示す材料としては小さい。
- [収納の単体](../recognition/storage-household/summary.tsv)で物体を1件以上記録したコマはQwenが3/54、Gemmaが8/54。[DINOを先に使って確認](../recognition/storage-verify/summary.tsv)すると45/54と49/54。各グラフの記録対象が質問した物と一致したとは限らない。両方の単体結果が必要なR6では54枚中51枚で事前の判定がそろわず、残る3枚にはどの問の直接コマもなかった。
- DINOの履歴だけと比べて、Gemmaで確認した場合の上位3枚では新たな成功1件、失敗1件。Qwenの確認では新たな成功0件、失敗1件。画面内の位置までの表現に親への関係を加えた対比では16種のうち14種は上位3枚の正否が変わらず、幾何で関係を推定したDINOとGemmaでDINOを確認した条件で各1問が失敗に変わった。現物の関係記録の有用性一般はここから判断できない。
- 例として [u05の袋から小瓶を取り出した場面](../../../experiments/016/storage_media/gallery.html#u05) がある。DINOからQwenに渡した履歴で、残った側を尋ねた2問目は仮の最終直接コマが1位、取り出した側を尋ねた3問目は6位。収録と対象時刻が近い場合でも、探す物を区別する難しさが残る。
- 視点が増えると、対象コマだけでなく紛らわしい候補も増える。DINO 0.30の履歴での上位3枚は頭部だけで10件、手首を加えて9件。頭部の画像も手首の画像も、あらかじめ選んだ時点だけを検索する。

### 再計算

1,765通りの検索用テキストに対する保存ベクトルから順位を再計算し、全2,550件、170集計、1,431件の対比を照合した。入力上限512トークンで検索用テキスト19件が打ち切り、質問は15問とも打ち切りなし。入力時刻はナノ秒で比較。処理中に生成した応答の打ち切りと、後から検索時に埋め込む文字列の打ち切りは別に数える。元のグラフと説明を作る段階では質問を使わない。

~~~powershell
& $p -B -X utf8 reproduce/storage_search.py
& $p -B -X utf8 -S reproduce/storage_windows.py
& $p -B -X utf8 -S reproduce/verification_load.py storage-v1 --observed
& $p -B -X utf8 reproduce/replay_recognition.py reproduce/inventory/recognition/storage-verify
~~~

[全順位](rankings.jsonl.gz)には各コマ、点数、選んだ候補のIDを保存した。[画像別の予測](predictions.jsonl.gz)、[照合用テキスト](passages.json.gz)、[検索の設定・所要時間](encoding.json.gz)とあわせて、質問の締切時刻にどの記録を採用できたかを調べられる。
