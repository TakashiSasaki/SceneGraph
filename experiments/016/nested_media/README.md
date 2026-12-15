# 016　箱の下段や包みから取り出す過程を追う実写

[ローカルの画像一覧](gallery.html)で12問から参考コマに移動できる。開発用の映像3本から30枚を抽出した。特に n02 には、箱の中の包みを脇へ移す過程、下の区画のケーブル、包みを開いて端末を出す場面がある。抽出時に映像を目視できる形で確認した AI による事前選定である。人による審査、現物の台帳、連続した追跡の正解はない。

## 出典と利用条件

2026年12月15日 JST に Internet Archive で公開された各作品の作者欄、配布条件、ファイル情報を取得した。全て配布元が original としたファイルを無変更でローカルに保存した。カメラから直接得た未編集素材であることまでは確認していない。

|記号・採用数|作品・作者表示|表示条件と確認先|
|---|---|---|
|n01　10枚|[Galaxy Z Fold3: Official Unboxing](https://archive.org/details/youtube-JpArpq8yEYY) ／ Samsung Saudi Arabia|[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · [配布情報](https://archive.org/metadata/youtube-JpArpq8yEYY) · [元サイトの記録](https://archive.org/download/youtube-JpArpq8yEYY/JpArpq8yEYY.info.json)|
|n02　12枚|[Playstation Vita Japanese Launch Day Hardware Unboxing (17th Dec)](https://archive.org/details/PlaystationVitaJapaneseLaunchDayHardwareUnboxing17thDec) ／ PSRUK Team|[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) · [配布情報](https://archive.org/metadata/PlaystationVitaJapaneseLaunchDayHardwareUnboxing17thDec)|
|n03　8枚|[Cheap 100MHz oscilloscope probes from eBay, unpacking, testing](https://archive.org/details/probes_201503) ／ phlogister|[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · [配布情報](https://archive.org/metadata/probes_201503)|

[出典一覧](attribution.jsonl)に元URL、配布ファイル名、配布 SHA-1 と取得 SHA-256、抽出指定時刻を記録した。n01 は保存された元サイトの投稿者名と再利用可の表示も照合した。別の候補で [配布情報](https://archive.org/metadata/youtube-Kqj6TYbWGXI) の CC 表示と[元サイトの保存記録](https://archive.org/download/youtube-Kqj6TYbWGXI/Hawkeye_Firefly_8S-_Unboxing_and_First_Impressions-Kqj6TYbWGXI.info.json) の Standard YouTube License が一致しないものは外した。第三者の権利、ロゴや商品図案の利用、人物の同意等を別途確認した資料ではない。

音声を除き元の解像度の映像コマを RGB の PNG に変換した。画像の利用時には上記の作品・出典・作者・条件・加工内容も引き継ぐ。映像・PNG・配布メタデータ原本は当フォルダの `.local/` 配下に保存し、Gitには含めない。

## 何が確かめられるか

|映像|経過秒と場面|限界|
|---|---|---|
|n01　1280×720|5.005秒に黒い外箱、10.510秒に開ける場面、15.115秒に端末が持ち上がる。17.851秒に下の薄い黒い入れ物、18.752秒に白い紙の先、20.587秒に紙面|短い広報映像でアングルが切り替わる。端末を手にした後の置き先は分からない|
|n02　400×224|紙に印刷された端末と実物の区別が必要。213〜219秒に箱内の白い包みが脇へ移る。228〜232秒に下の区画とケーブル。363.360〜378.520秒に包みを開き黒い本体を示す|低解像度で手の遮りがある。232秒以降は抽出間隔が長い。同じ包みや本体であること、箱に残った物の全数は確定できない|
|n03　320×240|83.363〜87.263秒に発泡材、89.864〜91.160秒に透明な袋と中の一部、145.040秒に巻いたコード、169.728〜180.524秒に白い紙・ケーブル・色付きの小片が見える透明な小袋|逆光と重なりがあり、小片の種類と数は未確認。配送情報が写る前半は標本に含めていない|

[照合用の質問](queries.jsonl)は全12問、各問に日本語原文、言い換え、英訳、6品目ごとに統一した名称と英語の手掛かりを記録した。各質問の時間上限 `cutoff_ms` はその映像の先頭映像フレームからの相対ミリ秒。後の場面や他映像の時刻と混ぜない。

- **visible の6問**は対象の見え方まで指定した問い。visible_frames にその様子が見えるコマだけを選んだ。すべての出現を列挙したものではない。
- **parent_only の3問**は中身の直接確認前に容器や包みを探す問い。parent_frames に候補だけを置き、中身を直接目撃した件数へ加えない。
- **unknown の3問**は未確認の置き先や総数を問う。context_frames は不明とした背景で、答えの正例ではない。

画面に写っていないというだけで物品の不在とはみなさない。正解枠は設定していない。選んだ開発映像の収納過程と質問を使う補助比較で、独立評価には含めない。

**時間上限を使う比較には強い偏りがある。** visible と parent_only の全9問で、締切までの末尾コマが参考コマの一つと一致する。このため質問文も画像も使わず、時刻だけで末尾を返しても9/9になる。この9問の締切を使った順位は参考に限る。内容による検索を比較するときは締切を隠し、対象収録の全標本を候補にした順位と時刻だけの対照を併記する。全標本を使う比較では、締切時点で知り得た情報だけから答えられたかは測れない。

## 再現と照合

リポジトリ直下から実行する。PyAV 19.1.0 は016の既存環境を参照する。保存済みの材料を使う場合、次の4行は外部通信も推論も行わない。原本がない作業コピーでは最初に `acquire.py` を `--check` なしで実行し、配布元にある同じ版の取得と再抽出を行う。

```powershell
$p = '.local/sgg-env/Scripts/python.exe'
$x = 'experiments/016/nested_media'
& $p -B -X utf8 "$x/acquire.py" --check
& $p -B -X utf8 "$x/gallery.py" --check
& $p -B -X utf8 "$x/nested_run.py"
& $p -B -X utf8 "$x/test_nested.py" -v
```

[検証記録](verification.json)では配布原本109,048,583バイトと30枚のPNG 3,077,553バイトを照合済み。全22,291フレームの時刻を再読し、指定時刻に到達した最初のコマを採用した。[抽出表](sample_frames.jsonl)には0始まりのデコード番号、PTS・時間単位、経過時刻、PNGと展開後の画素のSHA-256を残した。n03 で353.152秒から353.148秒、408.628秒から408.624秒への逆行があった。いずれも採用区間終了後で、推論入力の時刻は昇順。

独立候補の11本とは配布者名、アイテムID、原本 SHA-256 に一致がなく、既存36枚と今回30枚の RGB 完全一致もなかった。撮影者の別名、圧縮し直した動画や同一場所での別撮影までは検証していない。独立側のファイルには書き込まない。

## 認識を行う場合

[実行器](nested_run.py)は [入力30枚](inputs/nested.jsonl)のコマ情報7項目だけを渡す。映像名や作者、質問・答え、対象名、正例、時間上限は入力しない。既存の `recognition.py` の16条件、通常の5つの検出語群と共通 GPU ロックを利用し、このフォルダの `runs/nested-v1/` に出力する。CPUの一時台帳で630タスクの計画を確認した。実測とは区別する。

```powershell
& $p -B -X utf8 "$x/nested_run.py" prepare D
& $p -B -X utf8 "$x/nested_run.py" Q G
& $p -B -X utf8 "$x/nested_run.py" verifyQ verifyG
```
