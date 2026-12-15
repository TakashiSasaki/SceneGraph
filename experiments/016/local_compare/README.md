# 016　同じ候補で画像範囲とモデルの判定を比較する

対象は開発用 recognition.py の保存済み run。読み取り時に親の設定、台帳、選択試行、原画像、raw.npz と応答のハッシュを確認する。検出器の出力から R2-D を復元し、R1 は元の応答を再解析する。各条件の候補順、枠、ID、抑制記録を再構成し、全景で実際に渡した元の依頼と照合する。親の台帳は読み取り専用。別データでは、同じ形式で該当する全景条件まで出力済みの run 名に差し替える。未実行の行、異なる候補定義、破損した成果物は拒否する。正解・検索質問は読まない。

## A04　R6 の合意と和集合

[集計表](reports/tum-r6-v1/REPORT.md) と [画面別の根拠](reports/tum-r6-v1/index.html) を参照。元画像・原映像・入力・応答へのリンクは素材を配置した同じ作業ツリー内で使用する。候補番号を押すと元枠を確認できる。集計の再現はリポジトリ直下で以下を実行する。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/local_compare/r6.py tum-pilot-v1 --check tum-r6-v1
.local/sgg-env/Scripts/python.exe -B experiments/016/local_compare/test_r6.py -v
~~~

新規保存では --check を --save に替えて未使用名を指定する。summary.json と detail.jsonl に母数、失敗、重複抑制、属性判定、対立した親、循環、D追加時の差分を記録。graphs.jsonl は各画面・D有無・集約別の比較用グラフで、片側だけが得た読みや名称の不一致も両論のまま記載する。比較未成立時は graph が null。検索の確定事実には使わない。IDは画面内限定で、Dを使わない全候補のID・順序・マージ履歴がDありでも先頭部分で完全に一致することを検証した。属性はUnicode NFKC、大小文字と空白を正規化して比較し、片側空欄と両側空欄を分離した。

TUMでは6画面中4画面がR1で打切りまたは形式不正。残る机とキャビネットの2画面でDの追加により共通採用枠は16から33、共通辺は14から19になった。共通辺の内訳は11増、6消失。Qwenだけが提案した辺は1から13になった。机で同じ子 n6 に多くの直接親を両モデルが挙げるなど、合意後にも矛盾が残る。物品の増加や認識精度の改善を示す結果とは解釈できない。

## A05 / R03　R3・R4 の一括、同じ小グループの全景、局所

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/local_compare/test_local.py -v
.local/sgg-env/Scripts/python.exe -B experiments/016/local_compare/run.py preview tum-pilot-v1
.local/sgg-env/Scripts/python.exe -B experiments/016/local_compare/run.py prepare tum-pilot-v1 tum-local-v1
.local/sgg-env/Scripts/python.exe -B experiments/016/local_compare/run.py execute tum-local-v1 Q G
.local/sgg-env/Scripts/python.exe -B experiments/016/local_compare/run.py report tum-local-v1 --out experiments/016/measurements/tum-local-v1.json
~~~

- 実モデルとGPUを使用するのは execute だけ。QとGを別に実行・再開できる。準備と試算では --families R3、--models Q、--limit 1 などで対象を限定できる。条件変更には別名が必要。準備時の親の5ファイル、実装、重みの同一性を実行前に検査する。report の出力は新規作成専用。
- R3はR2-Dの候補、R4は各モデル自身のR1にR2-Dを追加した候補で比較する。親の全景一括判定をそのまま対照に用いる。追加2条件は同じ主対象・親候補・依頼文・生成設定で実行し、原画像と切り出しの画像および座標だけが変わる。元の候補順を保ち、全IDを1度ずつ主対象にする。採用された枠は元の座標に戻す。
- 隣接する候補を元順に最大4件ずつ取る。枠の外接矩形に各辺12%の余白を足し、面積が画像の80%を超えれば末尾を次組に回す。単体は必ず残す。近い家具・容器・領域を最大3件、80%まで補う。1件しかない組では最初の親候補を面積によらず含める。初期TUMでは79組中11組が画像全体となる。全景と同じ画像になった組は fallback と明示する。局所は既存 staged.py のJPEG切り出しを用いるため再圧縮の影響も含む。
- 片側の生成打切りまたは192辺到達で両側を同じ半分に分割して再試行する。深さ2まで。分割しきれない打切り、応答不正等は該当側を incomplete とする。上流欠測は upstream_failed。失敗時に取れた部分結果は生記録だけに残し、成功扱いしない。親の結果が残らない辺、文脈候補から生じた辺も分ける。小グループをまたぎ提示されなかった関係は推定できない。
- 事前の全件は requests.jsonl と pools.jsonl、実測は attempts.jsonl と raw/、採用グラフは predictions.jsonl。report では全景一括対局所、全景一括対小分け全景、小分け全景対局所を各々両側成功の画面だけで比較する。最後の比較が画像範囲の影響に最も近い。実物数・精度は算出しない。attempt_seconds は追加条件の各試行にかかった秒数の和で、モデル起動や上流処理は含まない。
