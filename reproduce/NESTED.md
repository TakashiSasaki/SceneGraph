# 開封画像から物品や包みを探す実験を検算する

[開封実験の結果](../experiments/016/nested_lookup/README.md) ｜ [同点を並べ替えた結果](../experiments/016/nested_lookup/shared_ties/README.md) ｜ [配布ファイル](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-nested-20261226) ｜ [照合値](assets.json)

## 何を分析できるか

|知りたいこと|最初に見る記録|集計時の注意|
|---|---|---|
|端末やケーブルが見えるコマを見つけられるか|[開封の12問](../experiments/016/nested_media/queries.jsonl)、[元の4,704順位列](../experiments/016/nested_lookup/reports/all-v1/rankings.jsonl.gz)|直接見える6問と包み3問を分ける。確認できない3問は候補を返した数を見る。同じ問の言い換えは独立した標本に数えない|
|Qwen・Gemma・DINO単体と併用でどこに差が出たか|[認識と検索の比較](../experiments/016/nested_lookup/compare_outputs.py)、復元した `predictions.jsonl` と `tasks.jsonl`|同じ写真と問を対応付ける。16条件×30枚の480件のうち正常373件、不正15件、打ち切り17件、上流失敗75件。失敗を分母に残す|
|検索1位が並んだときに写真全体の特徴は効くか|[質問別の変化](../experiments/016/nested_lookup/shared_ties/reports/cases.tsv)、[同点の比較](../experiments/016/nested_lookup/shared_ties/reports/comparison.tsv)|16条件×12問×5方式の960順位列。標準DINOでAI参考コマが上位3枚に入る数は、ID順の2/9から英語質問との類似度順の4/9に変化。9問の開発比較で、人の検品結果はない|

AIが選んだ30コマで、検索語も12問に合わせている。ここで測れるのは後から見直すコマの選びやすさ。実物の現在地、袋の中身の確定、時系列を通した個体追跡には別の正解が必要になる。[1秒ごとの映像の試験](../experiments/016/nested_video/README.md)は選んだ時点が異なる。

## 最小限の取得

Windows、PowerShell、Python 3.12を想定する。[軽量な追試の手順1・2](MINIMAL.md)でクローンと仮想環境を作り、リポジトリ直下で実行する。公開時点に固定するには `--branch master` を `--branch evidence-nested-20261226` にする。フルクローンでは1行目を省く。

~~~powershell
Get-Content -Encoding ascii reproduce/sparse-nested.txt | git sparse-checkout add --stdin
$p = '.venv/Scripts/python.exe'
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
$packs = @('016-nested','016-nested-logs')
& $p -B -X utf8 -S reproduce/estimate.py @packs
& $p -B -X utf8 -S reproduce/restore.py --link @packs
& $p -B -X utf8 -S reproduce/restore.py --offline --verify @packs
~~~

3 ZIPの合計は18,657,724バイト。ログを読まない場合は `$packs = @('016-nested')` でよい。写真は `experiments/016/nested_media/.local/frames`、台帳・応答は `experiments/016/nested_media/runs/nested-v1` に復元する。異なる既存ファイルを上書きしない。ハードリンクを使えない環境では `--link` を外す。

## CPUで元の記録から検算

~~~powershell
& $p -B -X utf8 reproduce/nested_archive.py
$f = 'experiments/016/nested_lookup'
& $p -B -X utf8 "$f/compare_outputs.py"
& $p -B -X utf8 "$f/rank.py" d score
& $p -B -X utf8 "$f/test_nested_rank.py"
& $p -B -X utf8 "$f/shared_ties/photo_rank.py" --raw
& $p -B -X utf8 "$f/shared_ties/photo_score.py"
& $p -B -X utf8 "$f/shared_ties/test_photo.py" -v
~~~

1. 初回にGrounding DINO Tinyの固定版から `tokenizer.json` を取得し、SHA-256を確認する。2回目以降は `nested_archive.py --offline` も使える。モデルの重みやGPUは使わない。元の写真と150件の検出配列、285件の応答から条件別の480件を照合する。台帳の630タスクには検出150件も含まれる。`summary.json` の `pending` 75件は全て `states.upstream_failed` に対応し、未実行の残りは0件。
2. 全16条件の4,704順位列と認識480行、対比300行、検索192行を検算する。DINO側の1,248順位列は4,704件の内数。時間順の対照も含む。
3. 同点処理はGitに収録した言語・画像ベクトルを使用し、元の192件から960順位列を検算する。埋め込みの再生成やVLMの再推論は行わない。

実験時の検出要求には `experiments/001/results/dino-smoke/model.json` の改行を含むハッシュが記録されている。配布時にこのファイルだけCRLFに指定した。更新前からのクローンでLFが残った場合、検算ではGitの登録内容と一致するLF版に限り、メモリー上でCRLF版のSHA-256を再計算する。内容の変更や改行の混在があれば停止する。

## 画像の出典

3作品から指定時刻の映像を抽出し、元の解像度でRGBのPNGに変換した。音声と動画本体は含めていない。再利用時は作品名・作者・出典・利用条件・加工内容を引き継いでください。

- n01 は Samsung Saudi Arabia の [Galaxy Z Fold3: Official Unboxing | Samsung](https://archive.org/details/youtube-JpArpq8yEYY) から10枚。[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) ／ [元の掲載先](https://www.youtube.com/watch?v=JpArpq8yEYY)
- n02 は PSRUK Team の [Playstation Vita Japanese Launch Day Hardware Unboxing (17th Dec)](https://archive.org/details/PlaystationVitaJapaneseLaunchDayHardwareUnboxing17thDec) から12枚。[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)
- n03 は phlogister の [Cheap 100MHz oscilloscope probes from eBay, unpacking, testing](https://archive.org/details/probes_201503) から8枚。[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)

[取得記録](../experiments/016/nested_media/attribution.jsonl) ｜ [採用コマの識別子・時刻・SHA-256](../experiments/016/nested_media/inputs/nested.jsonl) ｜ [元動画からの準備と制約](../experiments/016/nested_media/README.md)
