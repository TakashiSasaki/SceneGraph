# 実験016　I5・I6の質問時再検索

[再検索CLI](requery.py)は開発用の独立した動画1本を対象とする。EgoViz と TUM の各10問の「最後に見た場所」に対応する。実装の確認には[模擬テスト](test_requery.py)を使用した。実モデルの結果は新しい実行IDの記録から別途判断する。

## 比較対象

|方式|見るコマ|質問を渡す相手|
|---|---|---|
|I4|質問前に検出したK2から基準時刻までの索引を再構築|既存の文字列・履歴検索|
|I5-Q / I5-G|I4上位3候補の直接の根拠コマそれぞれの前後3秒。重複区間を統合し、基準時刻で切る|各コマの原解像度画像と同じ質問をQwen、Gemmaに別々に渡す|
|I6-D-Q / I6-D-G|基準時刻までの全コマを質問ごとにGrounding DINOで検索|DINO候補のあるコマだけを各VLMが確認|
|I6-Q / I6-G|基準時刻までの全コマ|候補を与えず各VLMに直接質問|

I5はI4による区間選定の効果を見る。VLMには過去の仮回答や別モデルの出力を見せない。初回の検索で対象が見つからなければ no_seed として保存する。I6は先行する物品索引がなくても実行できる。質問の語と別名は既存の辞書に固定する。同じ質問に対するDINOの候補をQwenとGemmaで共有し、改めて質問したときにはその検出や回答を使い回さない。

## 開発用の起動例

最初の box-requery-v1 は起動記録の処理で停止した。修正後は box-requery-v2 で実施中。[DINO単独部分の記録](measurements/box-requery-v2-D.json)と照合する。以下の box-requery-fresh は新規試行用の例。既存の実行を再開するときは prepare を繰り返さず、status で確認して未完の段階から実行する。

対象は EgoViz-120 の ego_7115c084e3af、質問 q03「箱を最後に見た場所」。終端は18.967秒。K2は60コマ、原動画は570コマ。この例では質問前に記録した box-k2-v1 の R2-low をI4の入力にする。まずDINOの全60コマの予測が出力されていることを確認する。別の試行には新しい実行IDを指定する。

モデルを読み込まず、ファイルを変更せずに予定を確認する。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/requery.py prepare box-requery-fresh ego ego_7115c084e3af --source box-k2-v1 --questions q03 --dry-run
~~~

すべての方式を実行する場合は、次の各行を前の段階の終了後に別プロセスで実行する。prepare で予定と元のI4結果を固定し、D で質問時のDINO検出、Q と G で各モデルの確認を行う。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/requery.py prepare box-requery-fresh ego ego_7115c084e3af --source box-k2-v1 --questions q03
.local/sgg-env/Scripts/python.exe -B experiments/016/requery.py D box-requery-fresh
.local/sgg-env/Scripts/python.exe -B experiments/016/requery.py Q box-requery-fresh
.local/sgg-env/Scripts/python.exe -B experiments/016/requery.py G box-requery-fresh
.local/sgg-env/Scripts/python.exe -B experiments/016/requery.py status box-requery-fresh
~~~

1つの質問でDINOの追加要求は570回、VLM直接質問は各570回。DINO候補への確認は各最大570回。これにI5で選んだコマ数が各モデルに加わる。DINOで候補がないコマも、VLMを呼ばなかったことを記録する。予定コマ数と実際のモデル要求数は別集計。

- --questions に q03 q04 のように複数指定できる。省略するとその動画の全10問。--baseline は R2-D、R2-low、R2-geo、R2-cap12 のいずれか。
- I5だけなら prepare に --methods I5-Q I5-G を追加し、D を省く。I6だけなら --source は省略可能。--methods I6-Q I6-G ならDINOの起動も不要。
- D、Q、G に --budget 20 などを指定すると、その段階で未完の最大20コマ分の処理を行う。同じIDで同じ段階を繰り返すと続きから再開する。予算はフレーム単位のタスク数で、モデルを呼ばなかった判定も含む。DINO併用を含むときはDが完了してからQ、Gに進む。
- --through-ms 6000 で6.000秒までに制限すると、この映像では全コマ方式の対象は181コマ。I5を使うときは期限内だけでK2を決め直す。再選定したK2の予測が指定元に足りなければ停止し、欠けたフレームIDを表示する。全期間の選定を途中で切った結果で埋め合わせない。

質問時の全コマ探索を6秒まで、索引を使わず予定確認する例。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/requery.py prepare box-prefix-v1 ego ego_7115c084e3af --questions q03 --methods I6-D-Q I6-D-G I6-Q I6-G --through-ms 6000 --dry-run
~~~

## 記録と注意点

- 元の実行、索引、質問は読み取り専用。K2は期限内の画像差分と鮮明度から再選定する。該当するコマごとの予測に対して元画像のハッシュ、画素、元応答のハッシュ、内容と時刻を照合する。期限内のコマだけで同一性とI4の索引を作り直す。再解析では原動画から正しい時刻、PTS、画素、解像度を確認したコマを可逆PNG化して渡す。
- DINOのクエリは対象の英語名と別名を1要求にまとめる。枠スコアが既定の0.20を超えた候補を対象にする。--box 0.30 も設定可能。単語の復号結果が空でも幾何学的な枠は確認候補に残す。IoU 0.80以上の重複を抑え、スコア順で上位24枠までをVLMに渡す。復号前の配列と生の出力を保存する。候補の超過、生成上限、DINO失敗、入力の不備や形式不正があれば不完全な質問として扱う。
- VLMは対象物の枠、識別文字、色、場所の記述、画面内で直接判断できた親と親の枠を返す。同じコマの物品を別個に保持する。1.5秒以内、IoU 0.50以上で識別文字や親・関係の記録が矛盾しない目視を仮にまとめる。最終直接目視の新しい順、目視回数、安定IDで並べる。別個体や同一個体の人手照合、画面外の移動、物理的な不在は判定しない。
- 新規実行の manifest.json に設定とスナップショット、conditions.jsonl と requests.jsonl に予定、before.jsonl に元の順位と根拠、answers.jsonl に終了した質問単位の順位と生の応答への参照、answer_status.json に未処理件数を保存する。tasks.jsonl、attempts.jsonl、artifacts.jsonl は内部処理の台帳。raw 以下に生の応答と検出配列、checks.jsonl に段階の開始・終了・エラーを保存する。
- candidate は候補がある状態、ambiguous は最終時刻が同じ複数の候補、unknown は一致を確認できなかった状態。incomplete は欠測や出力上限があり、判定できた範囲を候補として残したもの。処理秒数は採用した試行についての参考値で、モデル起動、全再試行、動画復号などを含む総経過時間とは異なる。DINO共有分を両モデルで二重加算しない。

## CPUの模擬確認

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/test_requery.py
~~~

テスト5件で、基準時刻より後の根拠を参照しないこと、上位3件と前後3秒の区間統合、原本の不変性、同じ質問の別試行間での非共有、段階別予算と再開、候補なし、生成上限・検出失敗、改変拒否を確認した。元の検出を再現する代替データと擬似応答を使う。テスト結果をモデルの成績には含めない。
