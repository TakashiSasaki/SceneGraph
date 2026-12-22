# 包みを探すとき、その前後で見つかった品物を使えるか

[全期間の3収録横断検索](../nested_video/RESULTS.md)から派生した追加の開発実験。対象は[開封3本](../nested_media/README.md)、合計1,353コマ。SigLIPの全画面画像ベクトルを固定し、品名の短縮、別名、時間方向を比較。初回の質問文での結果を見てから設計した。独立した精度の推定には使わない。

## 根拠をたどると判定が変わる例

|原コマ|照合した内容|
|---|---|
|[148秒](frames/148000.png)|外装に印刷された携帯ゲーム機の画像。実物を取り出した証拠にはならない|
|[217秒](frames/217000.png)|手が保護材を持ち上げている。中身は確認できない|
|[375秒](frames/375000.png)|保護材と机上のケース。AIが最初に選んだ参考時刻には入っていない|
|[379秒](frames/379000.png)|黒い本体と操作ボタン。短い日本語の品名で1位。参考は378.520秒|
|[422秒](frames/422000.png)|本体の近景。379秒から43秒離れていても同じような見え方がある|

包みの前180秒を調べる方式は217秒を1位に選んだが、品物側に使ったのは148秒の印刷だった。後180秒を使うと217秒は2位、1位は375秒と422秒の組。時刻一致だけでは、包装から実物への連続性、すでに取り出された物が袋に残るかどうかは判断できない。ここでの画像確認もAIによる開発用の点検。

5枚は[PSRUK Teamの開封動画](https://archive.org/details/PlaystationVitaJapaneseLaunchDayHardwareUnboxing17thDec)（[配布元のメタデータ](https://archive.org/metadata/PlaystationVitaJapaneseLaunchDayHardwareUnboxing17thDec)の表示は[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)）から元の解像度400×224のRGBをPNGに保存したもの。音声は含まない。[取得記録](../nested_media/attribution.jsonl)の n02。

[軽量な追試手順](../../../reproduce/MINIMAL.md)の1、2の後、以下で1,353コマの索引と5枚の画素を照合できる。通常のクローンでは1行目を省略する。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-nested-frames.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/nested_frames.py
~~~

元の映像からも照合する場合は、次の手順で約19.8 MiBの原本を使う。映像のSHA-256、各コマの時刻、直前までの最大時刻、画像のSHA-256を検査する。

~~~powershell
& $p -m pip install --only-binary :all: -r reproduce/movies.txt
$n = Get-Content -Encoding utf8 experiments/016/nested_media/attribution.jsonl | ConvertFrom-Json | Where-Object { $_.clip_id -eq 'n02' }
New-Item -ItemType Directory -Force -Path .local/downloads | Out-Null
$video = ".local/downloads/n02.flv"
if (!(Test-Path -LiteralPath $video)) { Invoke-WebRequest -Uri $n.url -OutFile $video }
& $p -B -X utf8 reproduce/nested_frames.py --movie $video
~~~

## 参考時刻の前後1秒に候補がある問数

[全表](reports/v1/scores.tsv) ｜ [順位と時刻](reports/v1/cases.tsv) ｜ [前後のコマの対応](reports/v1/time.tsv) ｜ [設定と入力](reports/v1/plan.json)

|方式|1位 / 9|上位3 / 9|上位10 / 9|包みの上位10 / 3|
|---|---:|---:|---:|---:|
|元の日本語質問文（前回）|0|0|0|0|
|日本語の品名|1|1|1|0|
|英語の品名|0|1|3|0|
|英語で近景を指定|0|1|2|0|
|英語の品名・別名の平均または最大|0|0|2|0|
|元の英語質問文を再現|0|1|3|0|
|近景と英語質問文の平均|0|0|3|0|
|包みを問うときだけ一般的な包装表現に置換|1|1|4|1|
|前または後の3秒、30秒の品名も使用|0|0|3|0|
|前180秒の品名も使用|1|1|4|1|
|後180秒の品名も使用|0|1|4|1|

一般的な包装表現だけを使うと**3問全ての1位が同じ217秒**。該当する包みを見分けたとは言えない。前後の手掛かりで新たに上位10件に入った包みはなかった。英語の品名は携帯ゲーム機、折りたたみ端末、計測用ケーブルで上位10。日本語を短くした場合の1件は携帯ゲーム機だった。

- 参考は物自体6問、包み3問。置き先や個数を確定できない3問は順位を残すが採点しない。検索に参考時刻、正解の収録、締切を与えない。品名と別名は事前に用意した語。日本語から対象名を自動抽出した場合の評価とは分ける。
- 時刻付きの比較は、質問に包みを示す表現がある場合に限る。一般的な包み4表現の平均と、同じ映像内で前後いずれかの指定秒以内に最も高い品名の近景得点を等重みで平均する。同時刻は除き、近傍なしは品名側を −1 とする。向きや窓幅は別々の結果として扱う。後のコマを参照するのは全期間を使える回顧検索に限る。包みを問わない場合は英語質問文と近景の平均を維持する。
- 全14方式×12問の順位を保存してから参考時刻と突合。追加で符号化した50文は最長38トークン。モデル設定の語彙外BOS/EOSの警告があり、実際のトークナイザーのEOSとパディングはともに1。元の映像の警告と全コマ照合は[元試験](../nested_video/RESULTS.md)に記録。

## 再現

```powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/nested_cues'
& $p -B "$d/cues.py" verify
& $p -B "$d/test_cues.py"
& $p -B "$d/inspect_frames.py"
```

初回は `build` で設定、ベクトルと順位を固定し `score` で採点。完了済みの実行は上書きしない。`verify` は既存ベクトルと元の英語質問の順位から全順位・スコア・対応時刻を照合する。
