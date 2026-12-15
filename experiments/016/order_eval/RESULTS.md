# 実験016　JSON属性順と入れ子収納の認識

同じ場面 r22 の3時点×2視点を、QwenとGemmaの各4条件で比較した。既存の12件は1回ずつ数え、派生条件36件と合わせた。TUMの画像は含めていない。

撮影時点、視点、モデルを揃えて比較した。6枚とも同じ場所を写している。

## 応答の状態

| モデル | 条件 | 内容を使える画像 | 辺が1本以上 | 応答の内訳 | 出力先頭のキー | 出力トークン合計 |
|---|---|---:|---:|---|---|---:|
| Q | baseline | 0/6 | 0/6 | empty_graph 3、truncated 3 | edges 6 | 12323 |
| Q | root | 0/6 | 0/6 | empty_graph 5、truncated 1 | nodes 6 | 4154 |
| Q | fields | 2/6 | 2/6 | empty_graph 3、truncated 1、usable 2 | edges 6 | 4725 |
| Q | root_and_fields | 0/6 | 0/6 | empty_graph 5、truncated 1 | nodes 6 | 4154 |
| G | baseline | 0/6 | 0/6 | invalid 6 | edges 6 | 2520 |
| G | root | 0/6 | 0/6 | invalid 6 | nodes 6 | 3832 |
| G | fields | 6/6 | 6/6 | usable 6 | edges 6 | 2270 |
| G | root_and_fields | 6/6 | 6/6 | usable 6 | nodes 6 | 3566 |

## 6枚合計

各セルの分母は全6画像の正解投影。打ち切り、不正、空は正答0件とした。有効出力だけに絞った場合の分母は summary.json の usable_truth に分けた。

| モデル | 条件 | 出力枠 | 位置 | 位置＋種類 | 物品 | 容器 | 容器役割＋印字 | 印字 | 種類＋印字 | 正しい辺 | P7 | 3段経路 | 完全経路 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q | baseline | 0 | 0/72 | 0/72 | 0/20 | 0/40 | 0/40 | 0/44 | 0/44 | 0/66 | 0/4 | 0/4 | 0/4 |
| Q | root | 0 | 0/72 | 0/72 | 0/20 | 0/40 | 0/40 | 0/44 | 0/44 | 0/66 | 0/4 | 0/4 | 0/4 |
| Q | fields | 8 | 8/72 | 2/72 | 0/20 | 0/40 | 6/40 | 6/44 | 0/44 | 2/66 | 0/4 | 0/4 | 0/4 |
| Q | root_and_fields | 0 | 0/72 | 0/72 | 0/20 | 0/40 | 0/40 | 0/44 | 0/44 | 0/66 | 0/4 | 0/4 | 0/4 |
| G | baseline | 0 | 0/72 | 0/72 | 0/20 | 0/40 | 0/40 | 0/44 | 0/44 | 0/66 | 0/4 | 0/4 | 0/4 |
| G | root | 0 | 0/72 | 0/72 | 0/20 | 0/40 | 0/40 | 0/44 | 0/44 | 0/66 | 0/4 | 0/4 | 0/4 |
| G | fields | 28 | 28/72 | 0/72 | 0/20 | 0/40 | 7/40 | 8/44 | 0/44 | 10/66 | 0/4 | 0/4 | 0/4 |
| G | root_and_fields | 40 | 33/72 | 2/72 | 0/20 | 0/40 | 7/40 | 9/44 | 0/44 | 13/66 | 0/4 | 0/4 | 0/4 |

## 同じ6枚での条件差

右条件から左条件を引いた差。内容が使えなかった画像はその条件で正答0件とした。両方で有効な画像が0枚なら、有効出力どうしの品質差は求められない。

| モデル | 左→右 | 両方で有効な画像 | 有効画像の増減 | 種類一致の増減 | 印字一致の増減 | 正しい辺の増減 | 3段経路の増減 |
|---|---|---:|---:|---:|---:|---:|---:|
| Q | baseline→root | 0/6 | +0 | +0 | +0 | +0 | +0 |
| Q | fields→root_and_fields | 0/6 | -2 | -2 | -6 | -2 | +0 |
| Q | baseline→fields | 0/6 | +2 | +2 | +6 | +2 | +0 |
| Q | root→root_and_fields | 0/6 | +0 | +0 | +0 | +0 | +0 |
| Q | baseline→root_and_fields | 0/6 | +0 | +0 | +0 | +0 | +0 |
| G | baseline→root | 0/6 | +0 | +0 | +0 | +0 | +0 |
| G | fields→root_and_fields | 6/6 | +0 | +2 | +1 | +3 | +0 |
| G | baseline→fields | 0/6 | +6 | +0 | +8 | +10 | +0 |
| G | root→root_and_fields | 0/6 | +6 | +2 | +9 | +13 | +0 |
| G | baseline→root_and_fields | 0/6 | +6 | +2 | +9 | +13 | +0 |

## 画像ごとの照合

| モデル | 時刻（秒） | 条件 | 結果 | 枠数 | 種類一致 | 印字一致 | 正しい辺 | P7の枠と種類と印字 |
|---|---:|---|---|---:|---:|---:|---:|---|
| Q | 0.000 | baseline | truncated | 0 | 0 | 0 | 0 | 未一致 |
| Q | 0.000 | root | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 0.000 | fields | usable | 4 | 1 | 3 | 1 | 未一致 |
| Q | 0.000 | root_and_fields | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 0.700 | baseline | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 0.700 | root | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 0.700 | fields | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 0.700 | root_and_fields | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 60.000 | baseline | truncated | 0 | 0 | 0 | 0 | 投影なし |
| Q | 60.000 | root | truncated | 0 | 0 | 0 | 0 | 投影なし |
| Q | 60.000 | fields | truncated | 0 | 0 | 0 | 0 | 投影なし |
| Q | 60.000 | root_and_fields | truncated | 0 | 0 | 0 | 0 | 投影なし |
| Q | 60.700 | baseline | empty_graph | 0 | 0 | 0 | 0 | 投影なし |
| Q | 60.700 | root | empty_graph | 0 | 0 | 0 | 0 | 投影なし |
| Q | 60.700 | fields | empty_graph | 0 | 0 | 0 | 0 | 投影なし |
| Q | 60.700 | root_and_fields | empty_graph | 0 | 0 | 0 | 0 | 投影なし |
| Q | 120.000 | baseline | truncated | 0 | 0 | 0 | 0 | 未一致 |
| Q | 120.000 | root | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 120.000 | fields | usable | 4 | 1 | 3 | 1 | 未一致 |
| Q | 120.000 | root_and_fields | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 120.700 | baseline | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 120.700 | root | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 120.700 | fields | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| Q | 120.700 | root_and_fields | empty_graph | 0 | 0 | 0 | 0 | 未一致 |
| G | 0.000 | baseline | invalid | 0 | 0 | 0 | 0 | 未一致 |
| G | 0.000 | root | invalid | 0 | 0 | 0 | 0 | 未一致 |
| G | 0.000 | fields | usable | 4 | 0 | 3 | 3 | 未一致 |
| G | 0.000 | root_and_fields | usable | 4 | 1 | 3 | 3 | 未一致 |
| G | 0.700 | baseline | invalid | 0 | 0 | 0 | 0 | 未一致 |
| G | 0.700 | root | invalid | 0 | 0 | 0 | 0 | 未一致 |
| G | 0.700 | fields | usable | 8 | 0 | 1 | 1 | 未一致 |
| G | 0.700 | root_and_fields | usable | 12 | 0 | 1 | 2 | 未一致 |
| G | 60.000 | baseline | invalid | 0 | 0 | 0 | 0 | 投影なし |
| G | 60.000 | root | invalid | 0 | 0 | 0 | 0 | 投影なし |
| G | 60.000 | fields | usable | 4 | 0 | 2 | 3 | 投影なし |
| G | 60.000 | root_and_fields | usable | 4 | 0 | 2 | 3 | 投影なし |
| G | 60.700 | baseline | invalid | 0 | 0 | 0 | 0 | 投影なし |
| G | 60.700 | root | invalid | 0 | 0 | 0 | 0 | 投影なし |
| G | 60.700 | fields | usable | 4 | 0 | 0 | 0 | 投影なし |
| G | 60.700 | root_and_fields | usable | 6 | 0 | 0 | 2 | 投影なし |
| G | 120.000 | baseline | invalid | 0 | 0 | 0 | 0 | 未一致 |
| G | 120.000 | root | invalid | 0 | 0 | 0 | 0 | 未一致 |
| G | 120.000 | fields | usable | 4 | 0 | 2 | 3 | 未一致 |
| G | 120.000 | root_and_fields | usable | 4 | 1 | 2 | 3 | 未一致 |
| G | 120.700 | baseline | invalid | 0 | 0 | 0 | 0 | 未一致 |
| G | 120.700 | root | invalid | 0 | 0 | 0 | 0 | 未一致 |
| G | 120.700 | fields | usable | 4 | 0 | 0 | 0 | 未一致 |
| G | 120.700 | root_and_fields | usable | 10 | 0 | 1 | 0 | 未一致 |

## 有効出力で位置が合った物体

各セルに台本IDと、対応した出力の品名・役割・印字を示す。印字なしは「空」とした。親子関係の欄には、向き・述語・親のすべてが合った組だけを表示する。

| モデル | 時刻（秒） | 条件 | 台本ID → 品名・役割・印字 | 正しい親子関係 |
|---|---:|---|---|---|
| Q | 0.000 | fields | desk → table・furniture・table ／ bin0 → A1・container・A1 ／ bin1 → A2・container・A2 ／ bin2 → A3・container・A3 | bin2 on desk |
| Q | 120.000 | fields | desk → table・furniture・table ／ bin0 → A1・container・A1 ／ bin1 → A2・container・A2 ／ bin2 → A3・container・A3 | bin2 on desk |
| G | 0.000 | fields | desk → furniture・furniture・空 ／ bin0 → storage container・container・A1 ／ bin1 → storage container・container・A2 ／ bin2 → storage container・container・A3 | bin0 on desk ／ bin1 on desk ／ bin2 on desk |
| G | 0.000 | root_and_fields | desk → table・furniture・空 ／ bin0 → storage container・container・A1 ／ bin1 → storage container・container・A2 ／ bin2 → storage container・container・A3 | bin0 on desk ／ bin1 on desk ／ bin2 on desk |
| G | 0.700 | fields | bin0 → blue_storage_box・container・空 ／ inner0 → orange_drawer・container・空 ／ focus → red_item・item・P7 ／ s0 → black_item・item・空 ／ n0 → black_item・item・空 ／ bin1 → brown_storage_box・container・空 ／ inner1 → orange_drawer・container・空 ／ n1 → black_item・item・空 | inner1 inside bin1 |
| G | 0.700 | root_and_fields | bin0 → storage container・furniture・空 ／ inner0 → compartment・container・空 ／ small0 → tray・container・空 ／ focus → item・item・P7 ／ s0 → item・item・空 ／ n0 → item・item・空 ／ bin1 → storage container・furniture・空 ／ inner1 → compartment・container・空 ／ n1 → item・item・空 | inner0 inside bin0 ／ inner1 inside bin1 |
| G | 60.000 | fields | desk → furniture・furniture・空 ／ bin0 → storage container・container・AI ／ bin1 → storage container・container・A2 ／ bin2 → storage container・container・A3 | bin0 on desk ／ bin1 on desk ／ bin2 on desk |
| G | 60.000 | root_and_fields | desk → furniture・furniture・空 ／ bin0 → storage container・container・AI ／ bin1 → storage container・container・A2 ／ bin2 → storage container・container・A3 | bin0 on desk ／ bin1 on desk ／ bin2 on desk |
| G | 60.700 | fields | bin0 → storage container・container・AI ／ bin1 → storage container・container・空 ／ bin2 → storage container・container・空 ／ inner2 → cabinet・furniture・空 | なし |
| G | 60.700 | root_and_fields | bin0 → storage container・furniture・AI ／ bin1 → storage container・furniture・空 ／ bin2 → storage container・furniture・空 ／ inner2 → compartment・furniture・空 ／ small2 → sink・furniture・空 | inner2 inside bin2 ／ small2 inside inner2 |
| G | 120.000 | fields | desk → tan table・furniture・空 ／ bin0 → blue storage container・container・AI ／ bin1 → brown storage container・container・A2 ／ bin2 → green storage container・container・A3 | bin0 on desk ／ bin1 on desk ／ bin2 on desk |
| G | 120.000 | root_and_fields | desk → table・furniture・空 ／ bin0 → storage container・container・AI ／ bin1 → storage container・container・A2 ／ bin2 → storage container・container・A3 | bin0 on desk ／ bin1 on desk ／ bin2 on desk |
| G | 120.700 | fields | bin0 → storage container・container・空 ／ inner0 → compartment・container・空 ／ bin1 → storage container・container・空 ／ inner1 → compartment・container・空 | なし |
| G | 120.700 | root_and_fields | bin0 → storage container・furniture・空 ／ inner0 → compartment・container・空 ／ bin1 → storage container・furniture・空 ／ inner1 → compartment・container・空 ／ small1 → tray・container・空 ／ focus → item・item・P7 ／ s1 → item・item・空 | なし |

判定条件は [手順](README.md) に記載。[各物体の対応](frames.jsonl) と [同じ画像の条件差](summary.json) を併記した。
