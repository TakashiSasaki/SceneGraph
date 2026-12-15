# 入れ子収納の映像を全期間・3収録横断で探す

[結果と解釈](RESULTS.md) · [元資料と質問の範囲](../nested_media/README.md) · [出典・権利表示](../nested_media/attribution.jsonl) · [質問原文](../nested_media/queries.jsonl)

各秒1枚の全画面と質問文を SigLIP で検索する開発実験。質問の対象動画を指定せず、日本語原文、同じ意味の別表現、既存の英訳をそれぞれ独立して検索する。3本とも全期間を候補にした。元資料のAIが選んだ30枚を検索候補に追加していない。

対象物を直接見たとする6問、親らしき入れ物を見たとする3問について、参考コマの近くを検索できるかを照合する。仮注釈は網羅的な正解ではない。3問は置き先・総数を確認できず、得点を付けない。出現場所、内容物、正しい親や個数、収納経路、質問への回答の正しさを示す試験ではない。

## 原資料と加工

既に取得済みの [出典一覧](../nested_media/attribution.jsonl) にファイル名、原URL、取得日、ハッシュ、ライセンスがある。該当の配布記録と作者表示に従う。

|収録|作品名と出典|作者|表示|
|---|---|---|---|
|n01|[Galaxy Z Fold3: Official Unboxing &#124; Samsung](https://archive.org/details/youtube-JpArpq8yEYY)|Samsung Saudi Arabia|[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)|
|n02|[Playstation Vita Japanese Launch Day Hardware Unboxing (17th Dec)](https://archive.org/details/PlaystationVitaJapaneseLaunchDayHardwareUnboxing17thDec)|PSRUK Team|[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)|
|n03|[Cheap 100MHz oscilloscope probes from eBay, unpacking, testing](https://archive.org/details/probes_201503)|phlogister|[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)|

原本を変更せずにPyAVでRGBに復号し、毎秒先頭に相当する画像を符号化した。音声・タイトル・元サイトの説明・別の文字認識結果は用いない。画面内の字幕や印刷はそのまま残る。このディレクトリには映像・画像の複製を収録しない。

## 検索と照合の分離

1. [video_index.py](video_index.py) は原動画3本と時計情報を読み、[既存の1 Hz選択](../probe_video_index.py) と同じ方式で、最初の映像コマに対する整数秒以降の最初のコマを採る。複数の秒をまたいでも同一コマを重ねない。n03に既知の4 ms逆行が2回あるため、直前までの最大時刻を使う。元コマ番号、PTS、time base、相対ms、選択前の最大値、RGBのSHA-256を記録する。全コマの時計ハッシュ、逆行箇所、総数、最終時刻を [元の検証結果](../nested_media/verification.json) と照合する。質問ファイルも参考コマ一覧もこの段階では読まない。
2. [search.py](search.py) は原文 text、別表現 alternate、英語 english の文字列だけを残し、UTF-8文字列のSHA-256で並べる。メモ、対象名、英語の手掛かり、質問ID、参考コマ、締切、収録IDを除く。フレーム識別子には動画SHA-256と元番号から生成したハッシュだけを使う。検索関数に渡すのは順序をハッシュで並べ替えた2種類のベクトルと識別用のハッシュ。検索時には問題と映像の対応表を渡さない。全36要求の全順位と得点を保存し、ハッシュを確定する。
3. [score_video.py](score_video.py) は順位を検証後に初めて参考コマと照合する。clip_idが一致し、元の visible_frames または parent_frames のいずれかに対する絶対差が許容幅以内なら一致。複数参考コマでも1問として数える。主結果は±1秒、補助は±3秒。上位1・3・10件のほか、[既存の重複抑制](../probe_video_rank.py) と同じく同じ収録で先に選んだ候補の前後3秒以内を除いた上位3件も報告する。異なる収録で相対時刻が同じ場合は一致にならない。MRRは最初の±1秒一致の順位の逆数の平均で、一致なしは0とする。
4. 採点対象外の unknown 3問にも順位は付く。背景説明用の context_frames を肯定例に使わない。参考時刻の得点も収録の一致得点も空欄扱いとする。回答不能の判別器や棄権の機能はない。

この全期間検索は、後から映像を探す設定である。指定時刻までの情報で答える試験には使えない。ある質問の参考時刻より後の候補も含む。指定時刻を検索から隠す理由は、元の設問で9問すべての cutoff_ms が参考時刻の最大値と一致するため。時刻の漏洩を意図した対照を分けて示す。

## 対照と候補

|範囲・方式|意味|
|---|---|
|all|主比較。すべての画像を対象にし、ユーザー指定の収録や時刻がない状態で検索|
|known_clip|補助比較。全順位を確定した後に、質問が由来する1収録だけを抜き出して順位を詰める|
|earliest / latest|時刻だけの対照。相対時刻が早い順・遅い順。異なる長さの映像を横断するため、遅い順は長い動画に偏る|
|middle|各収録の索引上の最終時刻の半分に近い順|
|hash|フレーム識別ハッシュ順。質問に依存しない固定順|
|chance|各質問の全候補から復元なしにk枚を引くときの一致件数の期待値。該当する枚数 h、総数 n を使い、1 − C(n−h, k) / C(n, k) を問ごとに合計|
|leak / leaked_tail|意図的に収録と締切を渡し、締切以前の最も遅い画像を選ぶ。この値を検索の成績に混ぜない|

画像・文章はどちらも既存の [rerank.py](../rerank.py) と [重み一覧](../encoder_assets.json) の google/siglip-base-patch16-224 を使用。各ベクトルは768次元のfloat32にL2正規化し、float64の内積が高い順、同値ならハッシュの昇順とした。日本語、別表現、英訳の原文には追加の指示を付けない。テキストは64トークンまで。事前の長さと同点は [tokens.tsv](results/tokens.tsv) に残す。BOS・EOSの構成値が語彙外との警告が発生した。実際のトークナイザーのEOS・padは双方1。既存処理で送信IDが語彙内か検査している。

## 再現

リポジトリ直下のPowerShellで、既存の実験用Pythonを使う。保存した画像・質問のベクトルから全順位と集計を照合する場合、重みを読み込まない。

~~~powershell
$py = ".\.local\sgg-env\Scripts\python.exe"
$nv = "experiments/016/nested_video"
& $py -B -X utf8 "$nv/video_index.py" verify
& $py -B -X utf8 "$nv/search.py" verify
& $py -B -X utf8 "$nv/score_video.py" verify
& $py -B -X utf8 "$nv/whole_text.py" verify
& $py -B -X utf8 "$nv/test_video.py" -v
~~~

ローカルに元の動画3本がある場合には、次のコマンドで原本ハッシュ、全コマの時計、採用した画像とRGB画素のハッシュまで照合できる。

~~~powershell
& $py -B -X utf8 "$nv/video_index.py" decode
~~~

最初から構築する場合は、結果ファイルが存在しない別の作業コピーで、同じ動画・重み・ライブラリを使って実行する。CPU最大2スレッドで符号化し、GPUとネットワークを使用しない。画像と文章の処理は同じロックで直列化し、完了後の重複実行は拒否する。中断した画像処理では記録済みバッチの入力と出力を照合して再利用する。再符号化では処理時刻が変わるほか、環境によって数値丸めが変わることがある。

~~~powershell
& $py -B -X utf8 "$nv/video_index.py" encode
& $py -B -X utf8 "$nv/search.py" rank
& $py -B -X utf8 "$nv/score_video.py" save
& $py -B -X utf8 "$nv/whole_text.py" build
~~~

whole_text.py は検索後にトークン長を見て追加した補助診断。全質問を [probe_segments.segment](../probe_segments.py) で文字単位の分割にかけ、1片の文は元の配列、複数片は各片の類似度の平均または最大で順位付けする。各片の長さ・テキストと追加ベクトルを whole/ に記録した。画像の再符号化は行わない。whole/order.npz は元の質問ハッシュ順ごとに、対応する index/frames.json.gz の行番号を0始まりで並べた配列。

index/frames.json.gz と index/vectors.npz は同じ行順。rank/prompts.json と rank/vectors.npz も同じ行順。rank/order.json.gz は質問キーごとの全画像キーと得点。results/tokens.tsv が質問IDと質問キーの対応表で、results/cases.tsv から1位の原動画のコマ番号と時刻、最初の時刻一致順位をたどれる。各段階の complete.json と results/manifest.json にSHA-256を残す。
