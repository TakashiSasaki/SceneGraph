# DINOの語彙を広げた開発24枚の診断

[入力と参照の範囲](../../README.md) ・ [全体・場面別・正常応答のみ](summary.tsv) ・ [物品別の得失](paired.tsv) ・ [個別の対応と回答](details.jsonl.gz)

384件の保存済み出力。1枚を単独で扱う。以下の分母には失敗や空の出力も含める。同じ画像の各対象をIoU 0.50以上で一対一に対応付けた。関係の一致には両端の種類と枠、述語、方向が必要。

## 公開実写16枚

公式の80枠は箱の中の物品と倉庫の一部。全132枠にはAIの仮注釈があり、関係のうち種類を付けた両端だけを厳密に照合する。未注釈の候補は未審査。実写の適合率は算出しない。

|条件|正常画像|公式枠の位置|位置全体|種類も一致|直接関係等|所在の全経路等|一覧の全物品|
|---|---:|---:|---:|---:|---:|---:|---:|
|base-30-geo|16/16|15/80|44/132|18/121|0/47|0/16|0/2|
|base-30-relations|16/16|15/80|44/132|18/121|5/47|2/16|0/2|
|base-20-geo|16/16|27/80|59/132|27/121|0/47|0/16|0/2|
|base-20-relations|16/16|27/80|59/132|27/121|1/47|0/16|0/2|
|group-30-geo|16/16|17/80|52/132|28/121|0/47|0/16|0/2|
|group-30-relations|16/16|17/80|52/132|28/121|7/47|3/16|0/2|
|group-20-geo|16/16|29/80|68/132|38/121|0/47|0/16|0/2|
|group-20-relations|16/16|29/80|68/132|38/121|3/47|1/16|0/2|
|one-30-geo|16/16|17/80|58/132|29/121|0/47|0/16|0/2|
|one-30-relations|16/16|17/80|58/132|29/121|7/47|3/16|0/2|
|one-20-geo|16/16|30/80|72/132|40/121|0/47|0/16|0/2|
|one-20-relations|16/16|30/80|72/132|40/121|3/47|1/16|0/2|
|fixed-30-geo|16/16|17/80|58/132|29/121|0/47|0/16|0/2|
|fixed-30-relations|16/16|17/80|58/132|29/121|7/47|3/16|0/2|
|fixed-20-geo|16/16|34/80|76/132|41/121|0/47|0/16|0/2|
|fixed-20-relations|16/16|34/80|76/132|41/121|1/47|0/16|0/2|

## 合成8枚

1画素以上可視の物体を対象とする。物体枠は可視部分のみ。印字設定と文字の判読可否は異なる。位置と名前が合った候補を使い、収納先の経路を最後の可視祖先まで照合する。

|条件|正常画像|公式枠の位置|位置全体|種類も一致|直接関係等|所在の全経路等|一覧の全物品|
|---|---:|---:|---:|---:|---:|---:|---:|
|base-30-geo|8/8|—|59/191|14/191|1/183|0/8|0/8|
|base-30-relations|8/8|—|59/191|14/191|3/183|0/8|1/8|
|base-20-geo|8/8|—|112/191|16/191|1/183|0/8|0/8|
|base-20-relations|8/8|—|112/191|16/191|2/183|0/8|0/8|
|group-30-geo|8/8|—|65/191|22/191|1/183|0/8|0/8|
|group-30-relations|8/8|—|65/191|22/191|8/183|0/8|0/8|
|group-20-geo|8/8|—|116/191|24/191|1/183|0/8|0/8|
|group-20-relations|8/8|—|116/191|24/191|7/183|0/8|0/8|
|one-30-geo|8/8|—|93/191|22/191|1/183|0/8|0/8|
|one-30-relations|8/8|—|93/191|22/191|7/183|0/8|0/8|
|one-20-geo|8/8|—|149/191|24/191|1/183|0/8|0/8|
|one-20-relations|8/8|—|149/191|24/191|6/183|0/8|0/8|
|fixed-30-geo|8/8|—|93/191|22/191|1/183|0/8|0/8|
|fixed-30-relations|8/8|—|93/191|22/191|7/183|0/8|0/8|
|fixed-20-geo|8/8|—|169/191|24/191|1/183|0/8|0/8|
|fixed-20-relations|8/8|—|169/191|24/191|4/183|0/8|0/8|

## 同じ画像・物品での変化

|比較|媒体|種類まで合う物体の増・減|関係の増・減|案内の全経路等の差|
|---|---|---:|---:|---:|
|base-30-geo → group-30-geo|実写|+10 / −0|+0 / −0|+0|
|base-30-geo → group-30-geo|合成|+8 / −0|+0 / −0|+0|
|base-30-geo → one-30-geo|実写|+11 / −0|+0 / −0|+0|
|base-30-geo → one-30-geo|合成|+8 / −0|+0 / −0|+0|
|base-30-geo → fixed-30-geo|実写|+11 / −0|+0 / −0|+0|
|base-30-geo → fixed-30-geo|合成|+8 / −0|+0 / −0|+0|
|group-30-geo → one-30-geo|実写|+1 / −0|+0 / −0|+0|
|group-30-geo → one-30-geo|合成|+0 / −0|+0 / −0|+0|
|one-30-geo → fixed-30-geo|実写|+0 / −0|+0 / −0|+0|
|one-30-geo → fixed-30-geo|合成|+0 / −0|+0 / −0|+0|
|base-30-relations → group-30-relations|実写|+10 / −0|+2 / −0|+1|
|base-30-relations → group-30-relations|合成|+8 / −0|+5 / −0|+0|
|base-30-relations → one-30-relations|実写|+11 / −0|+2 / −0|+1|
|base-30-relations → one-30-relations|合成|+8 / −0|+5 / −1|+0|
|base-30-relations → fixed-30-relations|実写|+11 / −0|+2 / −0|+1|
|base-30-relations → fixed-30-relations|合成|+8 / −0|+5 / −1|+0|
|group-30-relations → one-30-relations|実写|+1 / −0|+0 / −0|+0|
|group-30-relations → one-30-relations|合成|+0 / −0|+0 / −1|+0|
|one-30-relations → fixed-30-relations|実写|+0 / −0|+0 / −0|+0|
|one-30-relations → fixed-30-relations|合成|+0 / −0|+0 / −0|+0|
|base-30-geo → base-30-relations|実写|+0 / −0|+5 / −0|+2|
|base-30-geo → base-30-relations|合成|+0 / −0|+2 / −0|+0|
|group-30-geo → group-30-relations|実写|+0 / −0|+7 / −0|+3|
|group-30-geo → group-30-relations|合成|+0 / −0|+7 / −0|+0|
|one-30-geo → one-30-relations|実写|+0 / −0|+7 / −0|+3|
|one-30-geo → one-30-relations|合成|+0 / −0|+7 / −1|+0|
|fixed-30-geo → fixed-30-relations|実写|+0 / −0|+7 / −0|+3|
|fixed-30-geo → fixed-30-relations|合成|+0 / −0|+7 / −1|+0|
|base-20-geo → group-20-geo|実写|+11 / −0|+0 / −0|+0|
|base-20-geo → group-20-geo|合成|+8 / −0|+0 / −0|+0|
|base-20-geo → one-20-geo|実写|+13 / −0|+0 / −0|+0|
|base-20-geo → one-20-geo|合成|+8 / −0|+0 / −0|+0|
|base-20-geo → fixed-20-geo|実写|+14 / −0|+0 / −0|+0|
|base-20-geo → fixed-20-geo|合成|+8 / −0|+0 / −0|+0|
|group-20-geo → one-20-geo|実写|+2 / −0|+0 / −0|+0|
|group-20-geo → one-20-geo|合成|+0 / −0|+0 / −0|+0|
|one-20-geo → fixed-20-geo|実写|+1 / −0|+0 / −0|+0|
|one-20-geo → fixed-20-geo|合成|+0 / −0|+0 / −0|+0|
|base-20-relations → group-20-relations|実写|+11 / −0|+2 / −0|+1|
|base-20-relations → group-20-relations|合成|+8 / −0|+5 / −0|+0|
|base-20-relations → one-20-relations|実写|+13 / −0|+2 / −0|+1|
|base-20-relations → one-20-relations|合成|+8 / −0|+5 / −1|+0|
|base-20-relations → fixed-20-relations|実写|+14 / −0|+0 / −0|+0|
|base-20-relations → fixed-20-relations|合成|+8 / −0|+4 / −2|+0|
|group-20-relations → one-20-relations|実写|+2 / −0|+0 / −0|+0|
|group-20-relations → one-20-relations|合成|+0 / −0|+0 / −1|+0|
|one-20-relations → fixed-20-relations|実写|+1 / −0|+0 / −2|-1|
|one-20-relations → fixed-20-relations|合成|+0 / −0|+0 / −2|+0|
|base-20-geo → base-20-relations|実写|+0 / −0|+1 / −0|+0|
|base-20-geo → base-20-relations|合成|+0 / −0|+1 / −0|+0|
|group-20-geo → group-20-relations|実写|+0 / −0|+3 / −0|+1|
|group-20-geo → group-20-relations|合成|+0 / −0|+6 / −0|+0|
|one-20-geo → one-20-relations|実写|+0 / −0|+3 / −0|+1|
|one-20-geo → one-20-relations|合成|+0 / −0|+6 / −1|+0|
|fixed-20-geo → fixed-20-relations|実写|+0 / −0|+1 / −0|+0|
|fixed-20-geo → fixed-20-relations|合成|+0 / −0|+4 / −1|+0|
|base-30-geo → base-20-geo|実写|+9 / −0|+0 / −0|+0|
|base-30-geo → base-20-geo|合成|+2 / −0|+0 / −0|+0|
|base-30-relations → base-20-relations|実写|+9 / −0|+0 / −4|-2|
|base-30-relations → base-20-relations|合成|+2 / −0|+0 / −1|+0|
|group-30-geo → group-20-geo|実写|+10 / −0|+0 / −0|+0|
|group-30-geo → group-20-geo|合成|+2 / −0|+0 / −0|+0|
|group-30-relations → group-20-relations|実写|+10 / −0|+0 / −4|-2|
|group-30-relations → group-20-relations|合成|+2 / −0|+0 / −1|+0|
|one-30-geo → one-20-geo|実写|+11 / −0|+0 / −0|+0|
|one-30-geo → one-20-geo|合成|+2 / −0|+0 / −0|+0|
|one-30-relations → one-20-relations|実写|+11 / −0|+0 / −4|-2|
|one-30-relations → one-20-relations|合成|+2 / −0|+0 / −1|+0|
|fixed-30-geo → fixed-20-geo|実写|+12 / −0|+0 / −0|+0|
|fixed-30-geo → fixed-20-geo|合成|+2 / −0|+0 / −0|+0|
|fixed-30-relations → fixed-20-relations|実写|+12 / −0|+0 / −6|-3|
|fixed-30-relations → fixed-20-relations|合成|+2 / −0|+0 / −3|+0|

一覧は親を位置で指定し、直下とした可視物体の集合を位置で照合する。個数だけ合った場合、所在の最初の一段だけ合った場合、未回答と別の親への案内は別列。実写の所在は仮の経路区間または隣の本。照会には事前対応した種類、色・位置の手掛かりや文字を使う。自由文理解の精度ではない。

base は元の50語。group は追加14語を7語ずつ、one は単語別、fixed は単語別で名前を指定語に固定した。geo は中心点での包含、relations は支持・隣接・部品などの追加規則。名前は参照範囲から事後に選んだ。未知の物品を見つける一般性能には換算できない。
