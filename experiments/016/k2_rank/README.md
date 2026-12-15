# 実験016 A14　実写K2の同じ候補を4方式で検索する

[測定結果](RESULTS.md) · [条件対応](tables/conditions.tsv) · [実行証跡](tables/studies.tsv) · [元計画](../SEARCH.md)

TUM RGB-D の6収録、EgoViz-120 の8収録から、手元にある認識結果を読み、検索だけをCPUで実行した。認識器の追加呼び出しはない。既存の [rerank.py](../rerank.py) は単独写真、[bridge.py](../bridge.py) は実写履歴の文字検索を扱う。ここでは複数コマの追跡・時刻制限、R3・R4とR6の組合せ、局所再判定を含め、同じ観測候補の順位と根拠を保存する。

## 比較の単位

- 1収録・1認識条件・1締切を1組とする。日本語の原問は各収録10問で、すべて「○○を最後に見た場所」。独立した物品の存在、個体、経路、最終時刻の正解は付いていない。文字検索への一致、結果の有無、順位の違いを測る。新しい質問を本試験の母数に加えない。
- I4では原問と既存の質問解析を使う。I2は履歴がなく、原問に対する既存の応答は全件 unsupported。その応答を保存したうえで、比較用に同じ対象語を find として順位付けする。I2もI4も同じ追跡結果の最新観測を候補にする。I2で履歴検索が可能になったことを意味しない。
- 先に締切以前のコマだけを取り出し、収録内の時刻順に [bridge.convert](../bridge.py) の features 追跡を適用する。種別と正規化名が同じ、間隔1,500 ms以内の候補を使う。文字の明示的な矛盾は外し、IoU 0.5以上、文字一致時は0.15以上のものを一対一で結ぶ。個体の正しい対応は保証されない。
- 同じ追跡IDの最後の observed を候補とする。複数の直接の親が競合した unknown は観測として採用しない。過去の observed があるときはそちらが残り得る。矛盾、親の欠落、時刻、対応記録は保持する。I4経路は各物品の観測時点でたどる。後で映った親を用いて物品の時刻を更新しない。
- 追跡ID順に並べた候補のハッシュを固定する。I2・I4の両方と4方式で共通。認識条件間では母集団が異なり得る。文字検索は一致しなければ返さず、ほかの3方式は有効候補が1件でもあれば必ず順位が付く。その動作を回答や所在の確認とみなさない。

|方式|入力と順位|
|---|---|
|lexical|[history.query](../history.py) の完全・部分一致、属性、別名、時刻。候補集合中の一致項目だけを返す。元の状態と得点配列も保存|
|text-vector|multilingual-e5-small の query に日本語対象語、passage に候補ラベル・取得できた文字や色等を入れる。I4では観測時の親経路、未確認情報、同じ追跡IDの一つ前の観測名・属性を追加。時刻を得点に足さない|
|image-vector|SigLIP base patch16 224 の文字側は [既存語彙](../bridge.py) の先頭英語名を使った a photo of a …。画像側は元画像の予測枠を左上切り捨て、右下切り上げで切り出す。I2は現在の観測1枚、I4は一つ前の観測があれば類似度2値の等重み平均|
|fusion|既存の reciprocal rank fusion。各方式で返った項目に 1/(60＋順位) を加算。順位は1始まり。文字で見つからない候補には文字の加点なし|

埋め込みはL2正規化後の内積を使い、全候補を走査する。完全同点では固定した追跡ID順とし、最上位の同点数を記録する。統合では各方式内の同点をID順で解消してから加算するため、同点が多いとIDにも依存する。I4の画像・文には全履歴を渡していない。I4の収納・移動検索の全要件を検証する範囲には至らない。

## 元データと照合

[素材一覧](../MATERIALS.md) に従い、J. Sturm ほかの [TUM RGB-D](https://cvg.cit.tum.de/data/datasets/rgbd-dataset) と Humaid の [EgoViz-120](https://huggingface.co/datasets/humaidtech/EgoViz-120) を利用した。いずれも CC BY 4.0。使用したK2の画像位置・時刻とSHA-256、加工した予測領域の座標、質問は各 registry と観測記録に残した。配布画像や重みは含めない。

[読み取り専用の検査処理](../local_compare/records.py) で凍結した親台帳、要求と選択された応答、原画像、認識結果の対応を調べる。DINOは元の各語の結果から閾値0.30、件数制限なしの候補を再構成する。QwenとGemmaの出力は元の段階ごとの候補と照合する。上流失敗、打ち切り、不正、未完、正常だが空の出力を分けて残す。台帳に要求・応答自体が足りなければ集計に進まない。

R6は同じ提案IDと枠に対する両モデルの再判定を [paired.indicators](../local_compare/paired.py) で結合する。both は共通IDと完全一致した辺、union はいずれかに残ったIDと辺を使う。両方が正常なコマだけが対象。名称の違いはどちらも保存し、文字・テキスト検索には両名を載せる。追跡の代表名は辞書順の先頭であり、別名があってもその名で個体の同定はしない。TUMでは既存の [結合グラフ](../local_compare/reports/tum-r6-v1/graphs.jsonl) と全件照合した。局所条件も元の候補ID・座標と分割要求を検査した。

## 再生

リポジトリ直下の PowerShell で実行する。保存された順位はモデルを読み込まずに再計算できる。

~~~powershell
$py = ".\.local\sgg-env\Scripts\python.exe"
$k = "experiments/016/k2_rank"
& $py -B -X utf8 "$k/run_rank.py" replay tum-v1 ego-v1 box-v1 prefix-v1 causal-v1
& $py -B -X utf8 "$k/summary.py"
& $py -B -X utf8 "$k/test_rank.py" -v
~~~

元台帳とローカル保存したバッチ単位の配列まで照合する場合は次の2行を使う。原画像、元台帳と当時のコードが必要。

~~~powershell
& $py -B -X utf8 "$k/run_rank.py" replay tum-v1 ego-v1 box-v1 prefix-v1 --original
& $py -B -X utf8 "$k/cut_rank.py" verify causal-v1
~~~

再測定は別名で行う。ローカルに既存の [重み一覧](../encoder_assets.json) と同じファイルが必要。オフラインのCPU専用設定で各モデル最大2スレッド、1バッチ12件。SigLIP設定のBOS・EOSには語彙外IDの警告が出た。既存実装どおり実際の tokenizer の EOS と pad は双方1、実際に渡した語IDは語彙内であることを検査した。

~~~powershell
& $py -B -X utf8 "$k/run_rank.py" build tum-rep --source tum-pilot-v1 --local tum-local-v1
& $py -B -X utf8 "$k/run_rank.py" build ego-rep --source ego-pilot-v1 --conditions R2-D R2-geo
& $py -B -X utf8 "$k/run_rank.py" build box-rep --source box-k2-v1 --conditions R2-D R2-geo
& $py -B -X utf8 "$k/run_rank.py" build prefix-rep --source box-k2-v1 --conditions R2-D R2-geo --midpoint
& $py -B -X utf8 "$k/cut_rank.py" build causal-rep --limit 9483
~~~

通常の再生は各回の保存済み候補と配列を使う。異なるCPU・ライブラリでの再符号化では丸めや同点が変わり得る。今回の要約は5件の固定名から生成し、summary.py --save は同名の異なる結果を上書きしない。中断した符号化は同名・同設定で再開でき、完成後は上書きを拒む。

後日、TUMまたはEgoVizのK2全件を一つの development 台帳に揃えたら、run_rank.py build の --source にその台帳名を指定し、--require-full を付ける。既定の認識条件はR1単体、R2-D・R2-geo、R3・R4両モデル、R6両モデルのD有無。必要な条件だけが揃っている場合は --conditions で列挙する。--require-full は各資料の公開K2入力IDの全数一致を検査する。正常処理率の検査は別途必要。局所確認の --local は親と同じ対象を持つ台帳がある場合に限る。複数の別台帳を自動混合しない。R1段階方式とR5は今回の読込対象外。

## 保存形式

- reports/各名/registry.json に出所と入力・質問、親の固定値と設定を保存。observations.jsonl.gz は締切までの認識結果、groups.jsonl.gz は追跡・根拠・候補の順、plan.json.gz は符号化前の全入力。原台帳のハッシュや原画像の所在は監査用のメタデータであり、後続コマの内容を表現に含めない。
- vectors.npz は配列のみ。ranks.jsonl.gz の orders、method、各得点配列と groups の regions を0始まりの番号で結ぶ。pool は regions のSHA-256。条件・収録・締切を併用して候補を特定する。同一の空集合は同じハッシュを持つ。
- receipt.json は各保存物とローカルの符号化台帳のSHA-256を記録する。台帳はこのディレクトリの .local/runs/ のみ。親台帳へ追記しない。元モデルの生応答は source_run と source_ref、派生R6は metadata.inputs からたどる。
- [groups.tsv](tables/groups.tsv) に上流の状態と候補数、[rankings.tsv](tables/rankings.tsv) に質問数、候補を返した件数、同点や名前一致、[changes.tsv](tables/changes.tsv) にI2からI4、全期間で選択してから時刻制限した場合から締切以前だけで再選択した場合への1位の変化を保存した。original_* はどの順位方式の行でも既存の原問に対する文字検索の状態である。
