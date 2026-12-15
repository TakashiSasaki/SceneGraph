# 正解枠で候補提示順と出力キー順の組合せを調べる

[事前の比較規則](PROTOCOL.md) と [80件の要求一覧](preflight/requests.jsonl) を推論前に固定した。追加するのは A と B の候補を入れ替え、辺の subject_id を先にした条件のみ。通常提示は [gold_schema](../gold_schema/README.md)、入れ替え済みの object_id 先は [direction-v1](../measurements/direction-v1.json) を再利用する。正解を使った開発画像の診断で、モデルによる物体検出や独立評価の成績には含めない。

## 追加前の観察

既存の正解数を、通常提示での主語位置別に示す。右端2列では同じ物体の表示記号が反転する。通常提示の object_id 先は repeat を用いる。

|モデル|通常提示の正解主語|枚数|通常 object_id 先|通常 subject_id 先|入替 object_id 先|入替 subject_id 先|
|---|---|---:|---:|---:|---:|---|
|Qwen|A|25|0|10|8|今回の対象|
|Qwen|B|15|6|6|0|今回の対象|
|Gemma|A|25|0|14|4|今回の対象|
|Gemma|B|15|3|6|1|今回の対象|

通常提示で subject_id 先に変更して正解から外れたのは Qwen と Gemma で各2件あり、すべて元の主語がBだった。一方で同じB群の改善も Qwen で2件、Gemma で5件ある。合計だけで済ませず、画像ごとに方向が反転したかを確かめる。

## 準備と実行

リポジトリ直下の PowerShell を使う。必要なローカル入力は旧40枚の画像、gold-dev40-v1 と direction-v1 の台帳、gold-schema-v1 の台帳・報告、既存の事前台帳。元の台帳は読み取りのみ。コマンドのいずれも設定、回答の出所、保存済みの応答本文、既存の採点結果、送信バイトを再照合する。

```powershell
$p = '.local/sgg-env/Scripts/python.exe'
$x = 'experiments/015/gold_cross'
& $p -B -X utf8 "$x/cross_probe.py" check
& $p -B -X utf8 "$x/test_cross.py" -v
```

ここまでは CPU のみ。事前台帳を生成する prepare は実施済みで、既存の記録は上書きしない。要求一覧の SHA-256 は `a56db2543e6a02d99372687ac1403329078ba93b9f6f0242f6da8ad509a3d33d`。既存の方向・正解枠・予測枠試験で照合したモデルと送信本文の584組に、新規80組との一致はなかった。

ネットワークを使わずに送信本文を組み立てる検査に加え、テストは専用の一時台帳で80件に過去の swap 応答を返す。集計と再照合、全試行の再送防止、途中終了、送信記録の改変検知、主語位置による符号の反転を検証する。模擬の応答は測定値に使わない。

```powershell
& $p -B -X utf8 "$x/cross_probe.py" run
& $p -B -X utf8 "$x/cross_probe.py" score
& $p -B -X utf8 "$x/cross_probe.py" score --verify
```

GPU を使うのは run のみ。共通 GPU ロックと専用書込ロックを取り、実行環境・重みのハッシュを照合する。中断後に同じ run を使うと、開始済み分を再送せず未開始の分から続ける。台帳・画像・本文はこのフォルダの `.local/runs/gold-cross-v1/` に保存する。score は初回試行の採点と報告を作成し、`--verify` では既存の報告との全バイト一致を調べる。未完、順序違い、証跡の欠損や改変は最終集計で止める。

## 報告を読む

出力先は `reports/gold-cross-v1/`。モデル別の全体は summary.json の `groups["Q/all"]`、`groups["G/all"]` にある。

|ファイル|確認項目|
|---|---|
|summary.json|hits は各条件の正解数。by_subject は正解主語の表示位置ごとに40枚ずつ比較した結果。role_interaction は主語がAの場合の正解の増分からBの場合の増分を引いた値|
|pairs.jsonl|モデルと画像の80組ごとに通常提示での増減、入れ替え後の増減、差の差、各条件の正解有無、失敗を含む内訳|
|changes.jsonl|各組7比較で計560行。gain、loss、pure_reversal、両側で正常だった場合の変化、先頭キーの値と実際の主語を対照|
|responses.jsonl|各組で通常2条件・入替2条件・旧 original の5応答、計400行。cell で区別。生テキスト、最初のキー、元の物体IDに戻した辺、対応する試行とファイルを確認|

同じ画像は各主語位置で1回ずつ使う。2つの40枚を合算して独立した80枚とは扱わない。生成された先頭キーは生テキストから調べる。辺が空の場合には先頭キーも観測できない。入力の記載順が変わってもサーバー内部の処理順を断定できず、複数時期の実行を含む。
