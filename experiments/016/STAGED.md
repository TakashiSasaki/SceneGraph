# 実験016　物品の列挙と位置・関係の確認を段階に分ける

[実行プログラム](staged.py)は開発用の追加条件を別の実行IDに登録する。既存の一括生成の結果を上書きしない。ここで報告する検証は[模擬テスト](test_staged.py)で、実モデルの精度や速度は測定していない。

## 実行例

TUMの最初の1クリップの代表コマについて、Gemmaで全6条件を開始する場合の例。各行は前のプロセスの正常終了後に別プロセスで実行する。試験を分ける際は新しい実行IDを指定する。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/staged.py prepare tum-stage-example tum pilot G --modes r1-global r1-local r5-global r5-local reading ocr-reading --limit 1
.local/sgg-env/Scripts/python.exe -B experiments/016/staged.py propose tum-stage-example
.local/sgg-env/Scripts/python.exe -B experiments/016/staged.py D tum-stage-example
.local/sgg-env/Scripts/python.exe -B experiments/016/staged.py verify tum-stage-example
.local/sgg-env/Scripts/python.exe -B experiments/016/process_predictions.py tum-stage-example --report experiments/016/measurements/tum-stage-example.json
~~~

- 素材は public、synthetic、tum、ego。モデルは Q または G。pilot は各クリップの入力の中央付近を1枚、合成のみT0に絞る。walk は各クリップ先頭3枚まで、all は入力台帳の全件。公開写真では各1枚なので、pilot でも38枚。TUMとEgoVizの入力はK2のコマ。任意の --limit はその選択後の先頭から実行する件数。
- prepare は条件、モデルとプログラムのハッシュ、入力、最終成果物の予定を固定する。既存IDを拒否する。再開は同じIDで未完の段階から行う。propose は区画・物品・自由語の列挙と必要なOCR。D は R5 のときだけ使用する。verify は元のVLMで関係、文字などを確認する。認識処理は質問、正解、棚卸し台帳を参照しない。
- 既定は r1-global、r1-local、r5-global。--modes で組み合わせる。読み取りだけの場合も propose を実行し、D を省く。モデルの混在を避けるため段階ごとにGPUの排他制御を行う。別の実行がGPUを使っていれば、そちらの終了後に再開する。
- --tiles で各辺60%の重複する四隅4領域を全景に追加する。--max-depth 0、1、2 で上限後の追加分割を設定する。既定は2。--box は D の枠閾値0.20または0.30。--batch は関係判定で主に扱う候補数1～24、既定は12。検出候補の総数に12件の上限は設けていない。12件で打ち切る対照は既存 R2-cap12。
- VLMの実行設定とDINOの入力処理には既存の実行プログラムを使う。実行IDの下に保存したレシピと一致しなくなった場合は新しい実行IDを使う。

## 比較する処理

|指定|候補|確認|
|---|---|---|
|r1-global / r1-local|同じVLMで区画を列挙し、全景と検出した各区画で物品を再列挙|候補に関係を付け、同じモデルで元の候補と仮の結果を再確認|
|r5-global / r5-local|同じVLMが列挙した自由な英語名ごとにGrounding DINOで全景と各区画を再探索|元のVLMが採否、名称、属性、関係を判定|
|reading|画像を直接読取|原文、部分読取、書名、巻号、型番、箱番号と枠を保存|
|ocr-reading|同じ画像に既存OCRの原寸、拡大、左右回転、縦書きの候補を添付|同じVLMが画素に基づいて文字を再確認|

R5では固定辞書に限定せず、短い英語の句を正規化して重複を省く。複数語を含む1名称も1回のクエリとする。各枠にその要求の名称を付け、DINOが復号した実際の語と生配列も保存する。R2の複数語照合と異なるため、語彙の違いだけを検証するには、同じ名称付与方式の R2-single-fixed 系も併記する。通常のDINO要求数は自由語数×領域数で、混雑時の再探索によりさらに増える。VLMの列挙漏れはDINOで自動的には回復しない。

全景判定と局所判定では同じ候補プールと同じ分割前のグループを使う。左上寄りの候補から順にまとめ、領域外の家具・容器・区画を最大3件まで親候補として追加する。局所判定では対象全体を含む領域に12%の余白を設け、画像座標を局所座標に換算する。採用後は全景上の元の枠へ戻す。片方だけが生成上限に達すると、再分割後のグループ構成も違ってくる。全候補間の総当たり試験とは分けて解釈する。R5ではDINOの段階に種別の情報がないため、親の追加は行わない。

## 上限・失敗の扱い

- 区画16件、物品24件、名称32件、文字18件の上限や追加候補ありの申告、生成打切りでは画像を四分割する。OCRヒントは領域あたり上位48語。超過時も分割する。DINOでは1名称の1領域で枠通過24件以上を混雑の目安にする。関係生成は192辺への到達または生成打切り時に主対象の候補を二分する。
- 中断した文章は候補に流用しない。正常に構造化された上限到達分と、その子領域の結果は両方保存する。候補は同じラベルで枠IoUが0.80以上の場合に統合する。重複除去前の一覧、採否と対応、親子の依存、原出力をたどれるようにする。
- 上限が解消しない場合や、箱の座標不正、DINO要求の失敗、OCR失敗などは最終出力を incomplete とし、途中の候補は元の応答ファイルに残す。成功した空配列と失敗を区別する。複数の親は保存し、検索処理が矛盾を記録して単一の経路として採用しないようにする。
- 最終レコードの予定は conditions.jsonl、requests.jsonl、進捗は record_status.json。動的に決まる内部処理の総数は別管理で、tasks.jsonl、attempts.jsonl、artifacts.jsonl、summary.json に記録する。内部タスクが全件終了しても最終レコード未出力の場合がある。checks.jsonl は段階の開始、中断、終了を記録する。raw 以下の出力には局所画像、要求、応答、生配列、OCRのTSVも含まれる。predictions.jsonl は実際に終わった最終レコードだけを既存の検索・測定処理に渡す。

## 模擬テスト

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/test_staged.py
~~~

8件のテストは仮のVLM応答、DINO配列、OCR語を使い、実行台帳をローカルの一時ディレクトリに作成する。QとGの座標順、全景・局所の候補一致、固定辞書外の名詞、再開時の二重処理防止、DINO失敗、不正座標、上限での回復と未回復、OCR候補超過、改変検出、段階の順序と4素材の入力形式を確認した。GPU、実モデル、OCRエンジンの起動は行っていない。

## 開発実行に使うv2

モデル実行前に物品列挙の受信処理を確認した。旧実行器は要求種別 `objects` を015の固定クラス・12枠の処理にも渡す。テスト用の自由名 tea strainer 1件が不正とされ、13枠も処理できなかった。016の物品列挙は24件・自由名が仕様。旧版の合成画像用 `render-stage-{Q,G}-v1` はそれぞれ登録のみで推論0件。採点に使わない。TUMの段階方式も旧版では未実行。

[stage_v2.py](stage_v2.py) は受信時の処理を選ぶ引数のみを分離。要求本文、台帳側のタスク種別、入力、上限、016本来の位置・重複・必須欄の検査は維持する。既存の照合資料が参照する旧ファイルは保持。Q/Gの合成画像をそれぞれ36件ずつ別名登録し、設定差が追加スクリプトのハッシュ1件だけであることを確認した。受信部の[4テスト](test_stage_v2.py)では実際のHTTP送信直前までのバイトが同じこと、自由名1件、13・24・25件、途中終了、変更範囲を検査した。

```powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B experiments/016/test_stage_v2.py -v
```

新規の合成資料用登録は `stage_v2.py prepare-render render-stage-G-v2 G` 等。登録済みのものは再作成せず、[実行キュー](../development-01.txt)の `016/stage_v2.py` の行を使用する。TUMの新規登録と実行段階の引数は前節の `staged.py` と共通。旧版を使った模擬試験と新しい実測は別に保つ。
