# 016 人手による候補枠の再点検

## 管理者の準備

審査者に渡すのは同一端末の `.local/kit/` の中身のみ。親フォルダ名、本文書、集計、モデル出力には選定に使ったクラスの手がかりがある。厳密に伏せる場合は `kit` 一式を端末内の中立な名前の場所に複製し、そこから開く。元画像・近景・HTMLを公開せず、クラウド共有や外部送信もしない。画面に写った物や場所から撮影場面を推測できる可能性は残る。

リポジトリ直下から実行する。既存の内容が生成結果と異なる場合は上書きせず停止する。生成・検証は原本を保管する端末で行う。

```powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/bottle_review/prepare.py --build
.local/sgg-env/Scripts/python.exe -B experiments/016/bottle_review/prepare.py
.local/sgg-env/Scripts/python.exe -B experiments/016/bottle_review/test_review.py --browser 'C:/Program Files/Google/Chrome/Application/chrome.exe'
```

最後のコマンドは個別の一時プロファイルで Chromium を起動し、全41枠を表示して枠の切り替え、未記入への移動、CSVの出力・読み戻し処理を検査する。ブラウザ用の引数を省くと画像照合とCSVの4試験を実行する。

## 審査手順

1. `review.html` をブラウザで開く。`media` は同じ場所に置く。全景と拡大画像の黄色い枠は同じ位置を示す。「枠を表示」を切り替えると境界の下も見える。
2. 枠内の対象を選ぶ。選択肢にない物と判断できれば「その他」、視覚的な根拠が足りなければ「判別できない」を使う。迷って後で見直す場合は空欄のまま進める。
3. 「CSVを保存」で `answers.csv` を端末内に保存する。自動保存はない。再開時は「保存したCSVから再開」でそのファイルを読み込む。原票は書き換えない。審査者ごとに別々の回答ファイルを保存する。

CSV は UTF-8 BOM 付きで、見出しは `slot,label,note`。`slot` は16桁の識別子を文字列のまま保持する。`label` は `bottle`、`box`、`hand`、`electronic_device`、`other`、`uncertain` のいずれか、または未記入。備考は任意の1行。原票と回答の照合は識別子で行い、行番号に依存しない。回答は `kit` の外で保管する。検証時は対象外・欠損・重複・無効な区分を拒否し、回答数と空欄数を報告する。

```powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/bottle_review/prepare.py --answers experiments/016/bottle_review/.local/answers.csv
```

## 管理者の照合記録

`bottle_check.registered()` で3実行のマニフェスト、原応答、画像のハッシュ、条件と候補の対応を再検証する。`R2-low` の `label == "bottle"` に該当する全41枠が対象。`box-k2-v1` の5枠、`box-gap-v1` の17枠、`storage-v1` の19枠が34コマに分布する。同一コマの複数枠もそれぞれ残し、`sg_log.digest([run_id, frame_id, node_id, bbox])[:16]` で結合する。表示順は識別子を再ハッシュして固定。予測クラス、条件、出力得点、動画名、コマ番号、時刻、元パスは審査画面・CSVの項目に含めない。

PNG は元のRGB画素、匿名の連番でローカルに保持する。近景は両側に枠幅・高さの75%ずつを追加し、画像境界で切った領域をブラウザ内で表示する。41枠とも `vision.crop` の `context` と切り取り位置を照合した。モデル用JPEGへの変換は画面表示時に行わない。`verification.json` に原票、HTML、画像一式、対象台帳のハッシュと検証件数を記録した。画像のない原票 `review.csv` も保存した。41行は全て未記入。人手判定は未実施であり、候補外の見逃しや実物の個体数はこの資料から推定できない。
