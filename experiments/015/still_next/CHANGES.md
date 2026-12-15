# DINOの置換・補完で正例の回収が変わった画像

[全40枚・36条件の比較画面](../../../.local/still-evidence/dev40-v1.html) ｜ [条件表](../core_checkpoint/reports/dev40-v1-tables.md)

開発画像の指定正例各1件に対する初回の自動判定。画面はこの作業環境で開く。主語・目的語の枠、対応した候補、全予測辺、当該ペアの切り出しと応答を同じ画像で比較できる。各行のリンクで比較する2方式を指定する。該当する増減がない対照では一致・不一致の実例も参照できる。

|比較元|比較先|変化|件数|画像IDと指定した述語|
|---|---|---|---:|---|
|A-OQ-PQ|A-D-PQ|両端が新たにそろい回収|2|[78f2c3f1b0899c09 person_on](../../../.local/still-evidence/dev40-v1.html#78f2c3f1b0899c09/A-OQ-PQ/A-D-PQ)、[90933aea042430bd wearing](../../../.local/still-evidence/dev40-v1.html#90933aea042430bd/A-OQ-PQ/A-D-PQ)|
|A-OQ-PQ|A-D-PQ|両端を失い未回収|1|[47829fde84c64db7 holding](../../../.local/still-evidence/dev40-v1.html#47829fde84c64db7/A-OQ-PQ/A-D-PQ)|
|A-OQ-PQ|A-D-PQ|両端ありで未回収|2|[79a8e9cae9182c30 holding](../../../.local/still-evidence/dev40-v1.html#79a8e9cae9182c30/A-OQ-PQ/A-D-PQ)、[86463a5a7dcb1a69 wearing](../../../.local/still-evidence/dev40-v1.html#86463a5a7dcb1a69/A-OQ-PQ/A-D-PQ)|
|A-OQ-PQ|A-D-PQ|両方で回収|3|[8e2b641bfa080a9a wearing](../../../.local/still-evidence/dev40-v1.html#8e2b641bfa080a9a/A-OQ-PQ/A-D-PQ)|
|A-OQ-PQ|A-D-PQ|両方で未回収|32|[078ef1cbf61fa9fa holding](../../../.local/still-evidence/dev40-v1.html#078ef1cbf61fa9fa/A-OQ-PQ/A-D-PQ)|
|A-OQ-PQ|A-OQD-PQ|両端が新たにそろい回収|3|[78f2c3f1b0899c09 person_on](../../../.local/still-evidence/dev40-v1.html#78f2c3f1b0899c09/A-OQ-PQ/A-OQD-PQ)、[90933aea042430bd wearing](../../../.local/still-evidence/dev40-v1.html#90933aea042430bd/A-OQ-PQ/A-OQD-PQ)、[b053b1f12641af60 object_on](../../../.local/still-evidence/dev40-v1.html#b053b1f12641af60/A-OQ-PQ/A-OQD-PQ)|
|A-OQ-PQ|A-OQD-PQ|両方で回収|6|[47829fde84c64db7 holding](../../../.local/still-evidence/dev40-v1.html#47829fde84c64db7/A-OQ-PQ/A-OQD-PQ)|
|A-OQ-PQ|A-OQD-PQ|両方で未回収|31|[078ef1cbf61fa9fa holding](../../../.local/still-evidence/dev40-v1.html#078ef1cbf61fa9fa/A-OQ-PQ/A-OQD-PQ)|
|A-OG-PG|A-D-PG|両端が新たにそろい回収|1|[7d79f1032cb0cafe wearing](../../../.local/still-evidence/dev40-v1.html#7d79f1032cb0cafe/A-OG-PG/A-D-PG)|
|A-OG-PG|A-D-PG|元の両端ありで回収|4|[86463a5a7dcb1a69 wearing](../../../.local/still-evidence/dev40-v1.html#86463a5a7dcb1a69/A-OG-PG/A-D-PG)、[8e2b641bfa080a9a wearing](../../../.local/still-evidence/dev40-v1.html#8e2b641bfa080a9a/A-OG-PG/A-D-PG)、[9f8550843e6f1ba6 wearing](../../../.local/still-evidence/dev40-v1.html#9f8550843e6f1ba6/A-OG-PG/A-D-PG)、[bc6b86f27e8186c2 wearing](../../../.local/still-evidence/dev40-v1.html#bc6b86f27e8186c2/A-OG-PG/A-D-PG)|
|A-OG-PG|A-D-PG|両方で回収|1|[3af9875f8db050b8 wearing](../../../.local/still-evidence/dev40-v1.html#3af9875f8db050b8/A-OG-PG/A-D-PG)|
|A-OG-PG|A-D-PG|両方で未回収|34|[078ef1cbf61fa9fa holding](../../../.local/still-evidence/dev40-v1.html#078ef1cbf61fa9fa/A-OG-PG/A-D-PG)|
|A-OG-PG|A-OGD-PG|両端が新たにそろい回収|1|[7d79f1032cb0cafe wearing](../../../.local/still-evidence/dev40-v1.html#7d79f1032cb0cafe/A-OG-PG/A-OGD-PG)|
|A-OG-PG|A-OGD-PG|両方で回収|1|[3af9875f8db050b8 wearing](../../../.local/still-evidence/dev40-v1.html#3af9875f8db050b8/A-OG-PG/A-OGD-PG)|
|A-OG-PG|A-OGD-PG|両方で未回収|38|[078ef1cbf61fa9fa holding](../../../.local/still-evidence/dev40-v1.html#078ef1cbf61fa9fa/A-OG-PG/A-OGD-PG)|

増減は全件、両方で回収または未回収は画像ID順の先頭例。両端が合っても個々の候補は異なることがある。両向きに当該述語を出した画像は正方向の回収に含め、逆向きありと併記。辺数や逆向きの数から全体の適合率は推定しない。人手審査の前にはこの診断画面を審査者に見せない。

照合した実試行は2,629件。画面のSHA-256は `899d7694697063a10abae25e2204fe4adb1583c4781e602e85fb14e848ce25c0`。
