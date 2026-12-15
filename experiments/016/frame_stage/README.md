# 実験016　実写14収録のコマごとに全景・局所の段階認識を実行する

[固定した112実行](plan/runs.tsv) ／ [6選択法への対応](plan/methods.tsv) ／ [先頭入力56件の復元照合](plan/samples.tsv) ／ [画像・出典・復元規則](../frame_inputs/README.md)

A02・C01用の独立した実行器。[stage_v2.inventory_mode](../stage_v2.py) と [staged.Frame](../staged.py) を使い、同じコマで候補を共有した全景・局所の2条件を出力する。QwenとGemmaは別プロセス・別台帳で実行する。実入力は [replay_inputs.packets](../frame_inputs/replay_inputs.py) で逐次復元する。

**2026年12月15日 JST の確認範囲**は実写の入力検査とCPU上の模擬応答による実行・復旧・再生である。下表は実行の予定件数。新しいGPU推論やキューへの登録は行っていない。

## 入力を重複させない区分

|区分|元の選択|TUM 6本|EgoViz 8本|1モデルあたり|
|---|---|---:|---:|---:|
|k2|K2の時刻順|1,185|915|2,100|
|equal|K1_equal のうちK2外|797|603|1,400|
|rest|K3のうちK2とK1_equalの両方に含まれない分|6,921|6,441|13,362|
|shuffle|K4の順番で独立に再実行|1,185|915|2,100|

最初の3区分の和がK3の全16,862枚。shuffleを含めると1モデル18,962入力、2モデルで37,924入力、各入力から2条件を出すため計75,848件の最終レコードを予定する。内部の領域抽出・物体抽出・関係判定・再確認は候補数や打ち切りで分岐し、実際のモデル呼出数はこれと異なる。

K0とK1には k2 の結果から各選択IDを抽出する。K1_equal は k2 と equal の合計から対象IDだけを時刻順に取り出す。K3は k2・equal・rest を時刻順に結合する。K4には shuffle だけを使う。入力は同じK2の集合をフレームIDのSHA-256順に並べ、各画像の処理で過去の画像・回答・追跡結果を渡さない。すべての区分でモデル要求の cache_prompt と台帳の cacheable を無効化し、異なるタスクからの応答の再利用を拒む。K4をK2から複製しない。同じコマの全景・局所は同一の候補抽出を共有する。

methods.tsv の input_order は元の frame_id の順序、runs.tsv の ordered_ids はタスク用 id の順序のハッシュ。例えば frame_id の freiburg1_desk:00000000 は id では freiburg1_desk_00000000 となる。K4の提出順は sources.jsonl に残す。比較側の predictions.jsonl は全区分で時刻・frame_id・条件の順に戻す。

## CLI

リポジトリ直下のPowerShellを使う。位置引数は操作、データセット（tum / ego）、clip_id、区分（k2 / equal / rest / shuffle）、モデル（Q / G）。任意の --name を使わない場合は [runs.tsv](plan/runs.tsv) の run 列がディレクトリ名となる。出力先はこのフォルダー内の runs/ のみ。例の収録は60枚で、全景と局所を合わせると120件。

~~~powershell
$py = ".\.local\sgg-env\Scripts\python.exe"
$fs = "experiments/016/frame_stage"
& $py -B -X utf8 "$fs/run_stage.py" plan ego ego_7115c084e3af k2 Q
~~~

plan は指定した組の件数・条件名・提出順のハッシュを確認する。prepare はモデルを起動せず、重みと環境を照合して新規登録する。既存名を上書きしない。run には新規登録も含まれるので、事前に prepare を使うかどうかは任意。

**run 操作のみGPUを使う。** 共通GPUロックと当該出力先の書き込みロックを取る。--next で件数を限定してもクリップ全体を先に登録し、次の未完了Nコマだけに処理を進める。同じ指定を繰り返すと次のNコマ、指定を外すと残り全件を処理する。複数のモデル、区分、クリップは個別に実行する。

~~~powershell
& $py -B -X utf8 "$fs/run_stage.py" run ego ego_7115c084e3af k2 Q --next 1
& $py -B -X utf8 "$fs/run_stage.py" status ego ego_7115c084e3af k2 Q
& $py -B -X utf8 "$fs/run_stage.py" verify ego ego_7115c084e3af k2 Q --partial
& $py -B -X utf8 "$fs/run_stage.py" run ego ego_7115c084e3af k2 Q
& $py -B -X utf8 "$fs/run_stage.py" verify ego ego_7115c084e3af k2 Q
~~~

例の出力先は runs/fs-v1-ego-ego_7115c084e3af-k2-Q/。Qは R1-Q-staged-global、R1-Q-staged-local、Gは R1-G-staged-global、R1-G-staged-local。名前や区分を差し替えて既存台帳に混ぜることはできない。

## 中断と復元

- コマごとに propose → verify を行う。batch 12、最大分割深さ2、初手の一律タイル分割なし。上限や打ち切り時には既存の分割規則を使う。1回の run で1サーバーを共用し、コマごとの履歴は持たない。実写コマ読取用の scan_inputs のインポートによる環境変数変更は一時的に隔離し、サーバーに渡すCUDA設定を保持する。
- 登録済みのモデル、コード、重み、クリップ、入力集合・順序が変わると停止する。中断後は同じ run を再開する。同じタスクの確定した要求・応答を検査し、途中からやり直す。両条件の最終レコードが揃ったコマは再送しない。出力が揃っていても incomplete は認識成功に数えない。ok で0物体の場合とは別に記録する。
- manifest.json と requests.jsonl が計画、tasks.jsonl、attempts.jsonl、artifacts.jsonl が処理過程。intake.jsonl は受け取った画像、completed.jsonl は処理したコマごとの状態。進行中は status でタスク台帳を参照する。predictions.jsonl と record_status.json は run の終了時に確定済みの最終結果から再生成する。強制終了で再生成前に止まった場合も、同じ run で再開すると復元される。
- 元画像をrunに複製しない。PNGを既存の場所から読むか、元動画から復元し、時刻・PNG・RGBを検査する。保存画像の欠落時は元動画から同じバイト列を作れる場合に限って使う。画像が変更されている場合は停止する。K4で必要な復元と提示の順序が異なる場合に限り、このフォルダー内の .local/ に一時保管し、通常終了時に片付ける。
- 局所JPEGは恒久保存せず、要求の矩形と画像ハッシュ、crop.json のバイト数・ハッシュを残す。元画像が必要なコマは [復元手順](../frame_inputs/README.md) の対象 frame_id で取り出せる。元画質を再現するために入力資料・元動画は保持する。実行台帳とサーバー記録はGit管理外。
- verify はサーバーを起動せず入力を復元する。既存の要求・選択応答・処理の依存関係を調べ、保存HTTP応答でデコーダーを再生して、矩形、候補プール、最終グラフ、出力順を照合する。最終出力を一つ以上保存した後、--partial を指定すれば確定済みレコードまで確認できる。all_complete は予定レコードがすべて揃った意味で、認識精度や出力の有効率とは異なる。status と verify は元の台帳を書き換えない。

## CPU検査の再実行

~~~powershell
& $py -B -X utf8 "$fs/matrix.py"
& $py -B -X utf8 "$fs/matrix.py" --samples
& $py -B -X utf8 "$fs/test_stage_packets.py" -v
~~~

実写カタログから14収録×6選択の順序を復元して照合した。実行器の追加確認は14収録×4区分の先頭延べ56枚で、各元動画のSHA-256と入力時刻・サイズ・PNG・RGBが一致した。区分が異なっても同じ元コマを含むため独立した56収録ではない。全コマの復元検査は [既存の実験](../frame_inputs/README.md) を参照。

10件のテストは原画像とローカルの模擬HTTP応答で実施した。Q/Gのオブジェクトデコーダー、K4の独立順・出力順、割り込みからの再開、すでに完了したrunでサーバーを起動しないこと、空・不完全の区別、クロップ検査値の変更検出、別モデルの混入防止を含む。テスト用の出力先は .local/ 内の一時ディレクトリに限定した。
