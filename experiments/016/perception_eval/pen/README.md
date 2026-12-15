# ペンの時刻と位置の診断

[分析結果](RESULTS.md) ／ [事後分析の計画](PLAN.md) ／ [元の最終目撃評価](../last_seen/PLAN.md)

実験016の既存の4条件のみを読み、CPUで追加の集計を行った。新しいモデルの実行、元のデータ・成績の書き換えは行わない。入力の画像・生配列は既存のローカル台帳にある。

## 保存結果の再照合

リポジトリ直下で実行する。7テストは人工入力と保存済みの診断結果を対象にする。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/perception_eval/pen'
& $p -B "$d/diagnose.py"
& $p -B "$d/test_pen.py" -v
~~~

初回保存時だけ diagnose.py に --save を付ける。保存済みファイルが違っていれば停止する。再照合に成功すると集計記録のハッシュ `a5a64450f11a4375543f7d963ff99f5955b549f2033eefc246af2ed547472645` を表示する。

## 再生範囲

- [extract.py](extract.py) は元の登録・保存結果のハッシュ、25本の締切と順位を確認する。ペンという単独名を登録した要求は各コマで、50語側の4番目と単語別の5番目。合計1,240要求について画像、元の要求と応答、選択試行ID、生配列を照合する。他の要求はペンの登録がないため、生配列の再復号対象外。
- [配列再生](../../objects_replica/record/reconstruct.py) で900行のスコアと座標、保存対象の元の文字列を検査する。元の0.20を超えた行の最大得点はGPUの丸めを保持する。元の保存対象外で最大得点が0.20以下の行は文字閾値0.25を超えない。文字列を空として扱えることを検査する。探索の pen 得点はCPUの sigmoid から取り出す。
- 元のペン候補を再現し、探索では元のペン要求ごとに該当する1トークンの得点を使う。元の画像の画素寸法、座標の正規化とクリップを再現する。採用順は得点の高い順、同点なら矩形と元の行番号で決める。重複抑制は同名 IoU 0.50 以上。より低い得点の候補が既に採用した枠を除くことはないため、0.05超での抑制後に各得点を超える部分だけを取り出す。この性質も人工例で確認する。
- 元の4条件と探索10条件のペンの順位を [ranked/lock.json](ranked/lock.json) と照合してから、[diagnose.py](diagnose.py) で公式の注釈と映像時刻を読み込む。元の4条件×25本×2締切×3順位規則の600行が [既存結果](../last_seen/tables/queries.tsv.gz) と全列一致することを確認する。探索はこの標本を調べるために選んだ条件で、独立試験の推定値は含まない。

## 根拠をたどる

|データ|調べられること|
|---|---|
|[summary.tsv](reports/summary.tsv)|締切・条件ごとの到達件数、最初に失った段階、候補数の内訳|
|[positive.tsv](reports/positive.tsv)|既存4条件の正例80行。最終時刻と1位の時刻の差はマイクロ秒で、first_gap_us が負なら公開最終注釈より後|
|[questions.tsv.gz](reports/questions.tsv.gz)|全14条件と2締切、25本の700行。順位 hit_rank は1秒以内で位置一致した最初の順位、score_rank は得点順の同じ判定|
|[windows.tsv.gz](reports/windows.tsv.gz)|1秒以内の各観測機会で公開枠との IoU が0.30以上の生候補。1件もないコマは最大IoUの1件を残す。track、gold、bbox、raw、得点、元の復号名を収録|
|[sources.tsv.gz](ranked/sources.tsv.gz)|clip、frame、group から image、元の画像ハッシュ、request に対応する task、attempt、応答の相対パス、配列のハッシュ、pen のトークン列を辿れる|
|[orders.jsonl.gz](ranked/orders.jsonl.gz)|候補の順位、位置、元の要求と0始まりの生配列行番号。中央締切では後半のコマを含めない|

たとえば video_3667 の単語別で30番のコマの候補を調べるときは、sources の clip が video_3667、frame が30、group が single の行を使う。path は `perception_eval/.local/runs/uniform-v1/` からの相対パス。output.json と同じフォルダに input.json と raw.npz がある。元画像は image を [入力表](../../perception_media/inputs.jsonl) の id と照合する。公開枠との位置一致は同じコマ・同種のいずれかでよく、個体の追跡成功や動作の判定を意味しない。
