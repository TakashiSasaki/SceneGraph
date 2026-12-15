# 実験016　保存・検索・再検証の実行手順

[全体計画](PLAN.md)のうち、原本からコマの一覧を作り、モデルの予測を写真内の観測と画像間の個体に分けて保存し、凍結した索引を日本語で検索する処理を実装した。[条件一覧](conditions.tsv)は開発・独立評価で予定する比較を並べた501行の定義表。実行した条件は各実行フォルダの台帳で判断する。

## 準備

以下のPowerShell例はリポジトリ直下で実行する。確認環境はPython 3.12.16、Pillow 13.0.0、NumPy 2.5.4。動画だけPyAV 19.1.0を使う。仮想環境にPyAVを追加する代わりに、下記の専用フォルダを読み込める。合成には日本語フォントが必要。各コマの取り出しと検証にGPUを使わない。

~~~powershell
uv pip install --python .local/sgg-env/Scripts/python.exe --target experiments/016/.local/video --only-binary :all: av==19.1.0
.local/sgg-env/Scripts/python.exe -B experiments/016/conditions.py
~~~

新しい出力先を指定する。中断した簡易CLIの一時ファイルは残る。既存の資料や試行を上書きせず別名で再開する。モデル推論と合成の一貫試験は共通の試行台帳で復旧する。

## 1　実写を読み込む

撮影した動画・写真を任意のローカルフォルダに保管し、同じフォルダに次の形で `sources.json` を作る。パスはこのJSONからの相対指定。SHA-256は `Get-FileHash -Algorithm SHA256` の値を小文字にする。撮影場所、回、機材は識別用の記号にし、中身や答えを含めない。

~~~json
{
  "split": "development",
  "clips": [
    {
      "scene_id": "a", "session_id": "T0", "camera_id": "c1",
      "clip_id": "a_0", "kind": "video", "offset_ms": 0,
      "path": "a0.mp4", "sha256": "<原本のhash>", "cuts": [31]
    },
    {
      "scene_id": "a", "session_id": "T1", "camera_id": "c1",
      "clip_id": "a_1", "kind": "photos", "offset_ms": 60000,
      "photos": [
        {"path": "a1.jpg", "relative_ms": 0, "sha256": "<原本のhash>"},
        {"path": "a2.jpg", "relative_ms": 350, "sha256": "<原本のhash>"}
      ]
    }
  ]
}
~~~

- `clip_id` は重複しない英数字・ハイフン・下線。`offset_ms` は共通原点からの撮影開始位置。絶対時刻、時差、時計のずれは原本側の別記録にも残す。複数動画の前後関係が不明なら各動画を別の索引にし、`time_scope` に `relative to this clip only` を付ける。
- 動画は先頭PTSを起点とし、表示順の0始まり番号、PTS、time base、回転とRGBのhashを保持する。`cuts` は明示されたカット直後の番号で、自動の場面分割は行わない。動画の向きは必要に応じて `rotate_ccw` で90度単位に指定する。写真はEXIFの向きを適用。`windows_ms` で検査区間の始終時刻の組を追加できる。
- `--through-ms` を指定すると、指定時刻までのコマだけで変化量上位と選択を計算し直す。後から全期間索引を切り詰めたものと区別する。期限内の画像から検出・個体照合・索引も新たに作り直す。
- `--triggers` はK2共通部のフレームIDから理由へのJSON辞書。動画では前後1秒、写真では前後2枚を一段だけ追加し、追加分を `K2_extra` とする。K4は台帳の `k4_order` を使って処理順を変え、検索時に時刻順へ戻す。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/frames.py .local/recordings/sources.json .local/recordings/frames.jsonl --condition K2 --export .local/recordings/K2
.local/sgg-env/Scripts/python.exe -B experiments/016/verify_frames.py .local/recordings/sources.json .local/recordings/frames.jsonl .local/recordings/K2 .local/recordings/checks.json
~~~

### 開発用の公開資料

[TUMのRGB動画6本](tum_sources.json)は各クリップ独立。記録上のT0/T1から収納の変化を推測しない。J. Sturm、N. Engelhard、F. Endres、W. Burgard、D. Cremers, A Benchmark for the Evaluation of RGB-D SLAM Systems, IROS 2012。[配布元](https://cvg.cit.tum.de/data/datasets/rgbd-dataset)と[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)を参照。RGB動画からコマを抽出してPNGへ変換した。[公開静止画38枚](public_media/README.md)は写真ごとに独立して扱う。[写真別の作者と利用条件](public_media/ATTRIBUTION.md)を参照する。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/tum_media.py
.local/sgg-env/Scripts/python.exe -B experiments/016/public_media/stills.py
.local/sgg-env/Scripts/python.exe -B experiments/016/frames.py experiments/016/tum_sources.json .local/data/tum016/replayed.jsonl --condition K2 --export .local/data/tum016/K2
.local/sgg-env/Scripts/python.exe -B experiments/016/verify_frames.py experiments/016/tum_sources.json experiments/016/tum_frames.jsonl .local/data/tum016/K2 experiments/016/tum_checks.json
~~~

既にK2フォルダがあれば抽出を省き検証のみ行う。検証時は原本のhash、選択区分、表示順、各PNGのRGBを照合する。再生時はさらに原動画を再デコードしてPTSと画素を照合する。

## 2　合成の一貫試験

[合成生成器](synthetic.py)は棚、箱、部屋、机、本棚、倉庫ラック、複数箱、入れ子を平面図にする。各場面のT0で物品を表示、T1は覆いで遮蔽、T2で単品か容器を移動。各撮影12枚のうち1枚だけ緑のタグを表示する。図、台本上の観測、質問、評価用の正解を別々に保存する。これらは同じ配置から自動生成した処理確認用のデータである。台本上の観測には完全な個体IDや親子関係を含め、タグだけ故意に落としている。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/synthetic.py experiments/016/.local/demo-v2
.local/sgg-env/Scripts/python.exe -B experiments/016/verify_synthetic.py experiments/016/.local/demo-v2 experiments/016/.local/runs/fixture01 --receipt experiments/016/synthetic_checks.json
.local/sgg-env/Scripts/python.exe -B experiments/016/evidence.py experiments/016/.local/demo-v2/sources.json experiments/016/.local/runs/fixture01/frames.jsonl experiments/016/.local/runs/fixture01/answers.jsonl experiments/016/.local/demo-v2/questions.jsonl experiments/016/.local/report01
~~~

生成済みなら1行目を省く。検証プログラムは36のCPU処理を `tasks.jsonl` と `attempts.jsonl` に記録し、同じ設定なら再実行時に確定済みの成果物を照合する。コード・入力・環境が変わった場合は新しい実行先と集計ファイルを使う。図に使うフォントは既定でWindowsのメイリオ、変更時は `--font` で指定する。原本へのリンクを含む確認画面は `.local/report01/evidence.html` 。

## 3　推論との接続

Grounding DINO Tiny の初回3群と公開写真の閾値比較は[測定結果と再現方法](measurements/DINO.md)を参照する。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/model_inputs.py tum public synthetic
.local/sgg-env/Scripts/python.exe -B experiments/016/freeze_queries.py
~~~

`inputs/{tum,public,synthetic}.jsonl` に `id, sha256, path, clip_id, frame_id, time_s, t_ms` を記録する。`path` はリポジトリからの相対参照、`time_s` はクリップ内の秒、`t_ms` は撮影系統内の通し時刻。TUMはK2、合成写真は全枚、公開静止画は各1枚である。`queries/` は索引の作成後に検索側だけで読み込む。元画像、自由文、人物や箱の正解名を指示文に混ぜないよう、認識側が受け取る画像は `inputs/` から指定する。

EgoViz-120 の開発素材も同じ入力形式とする。[動画変換](ego_video.py)がMCAPから左カメラのRGB映像だけを取り出し、時刻を照合して `ego_sources.json`、`ego_frames.jsonl`、`inputs/ego.jsonl` を作る。各クリップは別の撮影として扱い、K2で選んだコマの時刻と目視根拠を混同しない。`freeze_queries.py` でクリップごとにTUMと同じ10語を登録し、[認識](run_ego.py)の後で `process_predictions.py <run>` を用いる。映像出典と変更範囲は[出典台帳](ego_attribution.json)を参照。

[認識処理](recognition.py)が各条件の `runs/<run>/predictions.jsonl` を作成後、例としてTUMの開発用出力を集計する。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/process_predictions.py tum-pilot-v1 --report experiments/016/measurements/tum-pilot-v1-D.json
~~~

- 処理は元の推論応答と出力済みの各行を突き合わせ、`.local/measured/<run>/<版>/` にスナップショット、`idx/`、`search/`、`metrics/`、`report.json`、`checksums.json` を作る。同じ結果は再検証する。推論中の中間出力と全件出力には別の `--report` 名を使う。出力された条件だけを扱うので、`received` と当該実行の `expected` に差があれば未完。予定全体の完了判定には認識側の台帳も必要。
- [変換処理](bridge.py)はクリップごとにフレーム内IDを内部IDへ対応付ける。合成だけは場面内の3時点を同じ索引に置く。`--track independent` ではコマ独立、`iou` は同名・同種・1.5秒以内・枠IoU 0.5以上、既定の `features` は矛盾する読取文字を除き、文字の一致があればIoU 0.15以上も許す。同一コマで1対1の貪欲対応。`associations.jsonl` に採否と競合を保存する。現在は異なるクリップの個体IDを自動で結合しない。
- 予測から作った所在の有効期間は観測したミリ秒だけに限定する。確認できない区間の所在を断定せず、根拠コマを候補として返す。現在の認識出力だけで「中を全部確認した」と扱わない。幾何規則の条件は `R2-geo` として分離する。`I0` は記述検索、`I1` は名前、`I2` は属性追加、`I3` は経路・逆引き、`I4` は履歴付き。R0の候補は説明文のあるコマ。モデルの未対応・棄権と構造化済みの経路を区別する。
- TUMは各クリップに10語の最終目視プローブ、公開写真は各画像に10語の所在プローブを使う。合成は台本の質問から80問を用意した。テスト用の別名や目印は画像に描かれていない場合があり、実際のモデルへの質問と台本観測の一致率を直接比較できない。公開写真・動画の中身は独立審査前で、`candidate_returned` や `candidate_with_parent` は候補の出た件数である。
- [測定処理](measure.py)は検索が終わってから注釈を読み、要求済みコマの正例だけで位置とラベルの回収を測る。失敗した要求の対象も分母に含める。Open Imagesの `.local/data/openimages/{bbox,classes}.csv` はConfidence 1、群と描画物を除く。1対1の対応でIoU 0.5以上、クラスの別名は測定コードに固定。I4は質問語に該当する正例枠のある画像について上位1・3個の候補枠との重なりも測る。保留中の候補も含むため、個体・時刻・経路の完全正解とは区別する。未注釈の物品を誤りに含めない。

## 4　単独での検索と採点

入力はJSONLで1行1観測とする。予測のIDは評価専用の正解IDから分離する。以下は命名と形式だけを示す例。`frame_id` はコマ台帳に存在し、利用する条件で採用されている必要がある。

~~~json
{"event_id":"e1","entity_id":"p1","frame_id":"a_0:00000000","kind":"place","features":{"name":"机"},"bbox":[0.1,0.1,0.9,0.9]}
{"event_id":"e2","entity_id":"x1","frame_id":"a_0:00000000","kind":"item","features":{"name":"ケーブル","color":"青","aliases":["コード"]},"bbox":[0.4,0.3,0.6,0.4],"parent_id":"p1","relation":"on"}
~~~

`kind` は `place / container / item / text`。`relation` は `inside / on / part_of / located_in`。`status` は `observed / inferred / removed / unknown`。`coverage` は `complete / partial / closed / unseen`。`valid_until_ms` は排他的な有効期限。`knowledge_ms` は同定に使った最も新しい時刻。`evidence_ids` に親子を裏付ける追加コマも指定できる。時刻をまたぐ確定期間を直接登録する場合は、遮蔽・期限切れと推定経路の扱いを確認する。

~~~json
{"query_id":"q1","at_ms":800,"text":"青いケーブルを最後に見た場所"}
{"query_id":"q2","at_ms":800,"text":"机の直下"}
~~~

[検索処理](history.py)の質問解析は表記正規化、別名、定型的な日本語表現を使う簡易方式。入力で `mode, target, filter` を指定したものは構造化済み質問として区別する。`from_ms` は移動前の時刻を指定する。時刻は自然言語から推定せず数値で指定する。`scope` は確認範囲を指す予測側の場所ID。対象が見つからなくても、対象時刻の指定範囲で全点確認の記録がない場合には「不在」と返さない。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/history.py build .local/recordings/frames.jsonl .local/recordings/events.jsonl .local/recordings/index.json
.local/sgg-env/Scripts/python.exe -B experiments/016/history.py ask .local/recordings/index.json .local/recordings/questions.jsonl .local/recordings/answers.jsonl
.local/sgg-env/Scripts/python.exe -B experiments/016/evidence.py .local/recordings/sources.json .local/recordings/frames.jsonl .local/recordings/answers.jsonl .local/recordings/questions.jsonl .local/recordings/proof
~~~

[採点](evaluate.py)の単体CLIには `search <回答> <評価用の解答> <出力>` と `detection <コマ台帳> <観測> <評価用の枠> <出力>` がある。正解の対応IDが必要な検索採点は、別担当が予測と正解を照合して評価側の許容IDに変換する。未照合の画像や合成の理想IDをモデルの個体IDとして使わない。解答・枠の具体的な行は合成データの `evaluation/` を参照する。

現段階で独立実写の物理的な棚卸し・各質問の人手審査、前後照合によるID統合、専用OCR、埋め込み検索、I5・I6の追加推論はこの手順では未検証。生成した図の成功例をそのまま現場での精度と解釈しない。
