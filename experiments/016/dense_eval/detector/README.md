# 合成画像32枚の高密度な箱をGrounding DINOで検出する

[事前計画](PLAN.md)・[固定した入力と条件](registration/manifest.json)・[全160要求](registration/requests.jsonl)・[全2,304集約と親の要求](registration/outputs.jsonl)。開発試験。推論前の固定は 9ae5360b。以下の手順は測定の実行・再現用で、テストで使う模擬応答を測定値に含めない。

[元画像と出典](../../dense_media/provenance.json)は Umit Kavala の [Bin Picking](https://huggingface.co/datasets/zeredata/bin-picking)（CC BY 4.0）。画像は1280×720のPNG。マスク由来の可視範囲の外接矩形695件（bottle 219、box 19、can 247、pouch 210）を採点する。非可視1個は記録のみ。元の配置に同じ型の個体が複数ある。実写の識別、物品ID追跡、収納の親子関係の評価には使わない。

## 実行

リポジトリ直下の PowerShell から実行する。すでに事前固定済みのため check で照合する。plan は同一内容の事前資料を初回に作るコマンド。登録済みの入力、プログラム、検出重み、順序が変わると停止する。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$h = 'experiments/016/dense_eval/detector'
& $p -B -X utf8 "$h/run_dense.py" check
& $p -B -X utf8 "$h/test_run_dense.py" -v
& $p -B -X utf8 "$h/test_dense_metrics.py" -v
~~~

モデルを起動するのは次の **D だけ**。既存 [objects_transfer の実行器](../../objects_transfer/record.py) にこの実験の登録と保存先を与え、共通GPUロックと専用台帳の書き込みロックを取得する。実行列で処理している間に二重起動しない。中断後は同一コマンドで未確定分のみ再開できる。実測用の台帳はこのフォルダー内の .local/runs/dense-d-v1/。160件のうち128件は個別4語、32件は一括。Qwen、Gemma、正解個数は使わない。

~~~powershell
& $p -B -X utf8 "$h/run_dense.py" D
~~~

次はCPUだけで実行する。rank は全要求・選択試行・失敗の台帳と保存された要求本文、応答、画像ハッシュ、原始配列を [既存の検査](../../objects_transfer/replay.py) で照合する。logits と pred_boxes から得点と座標を確認し、登録済みの方式で後処理をやり直す。復号済みの語は保存応答を使用。score は rank の保存結果を再現してから初めて [可視注釈](../../dense_media/reference.jsonl) を開く。ファイルがない、未完了または内容が違う場合は停止し、既存結果を上書きしない。

~~~powershell
& $p -B -X utf8 "$h/score_dense.py" rank --save
& $p -B -X utf8 "$h/score_dense.py" score --save
& $p -B -X utf8 "$h/score_dense.py" score
~~~

## 結果の読み方

- records/attempts.jsonl.gz に各要求の出典、試行、採否、応答場所とハッシュ、時間を保存。timing.tsv は方式別の試行時間と採用成功分の内訳。attempt_seconds は時間が記録された再試行を含む。preprocess_s、forward_s、postprocess_s、save_s、elapsed_seconds は選択された成功試行だけの検出器側の時間であり、試行時間に重ねて足さない。モデル読込は proof.json の load_seconds。再利用するCPUの後処理や採点時間は含まない。
- records/records.jsonl.gz の各行は1枚・1条件。主条件名は single-b30-nms50-clip1px-all と joint-b30-nms50-clip1px-all。各枠の source は問い合わせ内の語グループ番号と予測配列の行番号（0始まり）。traces.jsonl.gz は閾値・抑制ごとの候補列と採否、除かれた候補の競合相手。raw は同名抑制なし。境界補正・候補上限は同じ列から再利用する。
- results/summary.tsv は全32枚の72条件。expected は失敗画像を含む全可視個体数。ok に正常な0候補の empty も含む。invalid は元の座標規則による画像単位の無効、upstream_failed は要求の失敗。失敗時の個数は不明に保ち、平均絶対誤差 mae は ok 上で算出する。geometry と typed は [最大件数一対一割当](../../objects_transfer/matching.py) による位置のみと位置＋正しい種類の対応個体数。count_exact は総数一致、type_counts_exact は全4種類それぞれの個数一致。all_geo と all_typed は余分な枠があっても全位置対応できた画像数。count_and_geo と count_and_typed はさらに総数も一致する画像数。
- 同表の unassigned は位置だけで対応しない枠の総数。geo_duplicates はその中でいずれかの可視個体と IoU 0.50 以上重なる枠。種類込みで未対応の枠は、同じ名前の個体と重なる same_label_duplicates、別の種類とのみ重なる other_label、該当なしの no_overlap に分ける。二つの割当は別々に最適化しており、重複候補が同じ物品を見たことの物理的な証明にはならない。
- results/by_type.tsv は各語、by_band.tsv は元資料の密度帯別。multiple は同じ種類が複数ある画像数、multiple_instances はその個体総数、multiple_matched はそのうち種類込みで対応できた個体数。repeated は正解の型番まで同じ個体が複数ある場合の延べ個体数、repeated_matched はそのうち種類込みで対応できた個体数。検出器が型番を認識したことは意味しない。
- results/pairs.tsv は一要因だけが異なる252組の対照。common は両方が正常な画像、recovered と lost は左から右での正常化と失敗数。better、worse は共通画像での改善・悪化枚数、delta は右から左を引いた値の合計。images.jsonl.gz の trace は可視注釈 index と候補 ID、IoU、未対応理由を記録する。

## 事前のCPU検証

8テスト。模擬検出器と一時台帳を使って実際の32枚のハッシュ、全160要求（再送1回を含め161試行）、全2,304集約、結果保存と再照合、配列改変の拒否を検査した。同名別個体、重複、種類違い、境界ちょうど、正常な空、単一要求の失敗、1画素補正、上限と処理再開も確認した。テスト内のGPUロックと監視は模擬化し、本物の共有ロック・実測台帳は操作しない。
