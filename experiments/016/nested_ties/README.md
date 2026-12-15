# 開封画像30枚でDINOの同点を解消する

[追試の事前登録](PLAN.md) ／ [結果](RESULTS.md) ／ [条件別集計](reports/scored.tsv) ／ [全問の照合](reports/cases.tsv)

元の [nested_lookup](../nested_lookup/README.md) の得点が同じときに、最初に見直す画像や上位3枚がどう変わるかを確認した。事前登録のコミットは 6a7789dd。先行実験で同点が多いことを確認してから設計した開発用の追試である。

## 入力と範囲

- [開封画像の抽出記録](../nested_media/README.md) と [出典・配布条件](../nested_media/attribution.jsonl) にある原寸PNG30枚を使う。n01は Samsung Saudi Arabia の [Galaxy Z Fold3](https://archive.org/details/youtube-JpArpq8yEYY)、n03は phlogister の [計測用プローブ](https://archive.org/details/probes_201503) で、ともに [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)。n02は PSRUK Team の [PlayStation Vita](https://archive.org/details/PlaystationVitaJapaneseLaunchDayHardwareUnboxing17thDec) で [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)。同点に関係する領域を切り出し、全景とともに特徴量を計算した。画像自体はこのディレクトリに含めない。
- [元のDINOの記録](../nested_lookup/reports/d-v1/) の1,248行を再生し、library / text / container かつ4認識条件の48行を採用した。ID順は既存の得点列が高い順、その後にフレームIDと物体IDの文字列順。IDには収録順・撮影時刻順の偏りが残る。新たな得点の同点にもこの順を使う。
- [短い名前など](../nested_cues/reports/v1/) と [英語の質問文](../nested_video/rank/) の文字列・テキストベクトル・バッチ照合値を再利用した。包装は元の4表現との内積の平均。質問文・名称・入力ベクトルの個数とハッシュ・長さを検査する。元の英語文と短縮名はすべて64トークン以内だった。
- 画像のベクトルは元PNGから新しく作った。毎秒索引の画像、スコア、コマの前後や撮影時刻を使わない。両者の重み・設定が同じかは保存済みのメタデータで照合した。google/siglip-base-patch16-224 のローカル重みと [既存の符号化処理](../rerank.py) を利用。BOS・EOSの設定値が語彙外との警告が出た。実効EOS・padは各1だった。新しい処理は画像の符号化のみ。
- 30枚の全景、先頭同点群の異なる切り出し98件のうち、2件は全景と同じ画素範囲であり、計126領域をCPUの最大2スレッドで処理した。役割や質問間で共有される画素範囲は一度だけ符号化した。対応する正規化座標の面積は画素への丸め前に計算した。

## 再現

リポジトリ直下の PowerShell で以下を実行する。親の30枚の元画像、既存のDINOとテキストの記録、保存した索引が必要。画像の再符号化は行わない。

~~~powershell
$py = ".\.local\sgg-env\Scripts\python.exe"
$nt = "experiments/016/nested_ties"
& $py -B -X utf8 "$nt/ties.py" verify
& $py -B -X utf8 "$nt/evaluate_ties.py" verify
& $py -B -X utf8 "$nt/test_ties.py" -v
~~~

元のローカル実行台帳とDINOの応答・配列まで照合するときは次のコマンドを使う。元台帳は読み取り専用で、並行する更新を検出した場合は停止する。

~~~powershell
& $py -B -X utf8 "$nt/evaluate_ties.py" verify --raw
~~~

同じコードで再符号化する場合は、索引や順位をまだ保存していない別の作業コピーが必要。同じ動画・重み・元台帳を使用する。GPU、ネットワーク、既存の実行キューを使わない。既存の出力を上書きしない。

~~~powershell
& $py -B -X utf8 "$nt/inputs.py"
& $py -B -X utf8 "$nt/ties.py" rank
& $py -B -X utf8 "$nt/evaluate_ties.py" save --raw
~~~

## 出力の読み方

- reports/inputs.json には抽出元のハッシュ、画像と画素領域、対象の48行・各先頭候補のDINO得点・面積・語群を記録した。regions のキーの辞書順が vectors.npz の行順。index.json に符号化設定とバッチごとの検査値を保存した。
- rankings.jsonl.gz は全1,248行。parent は元の1行のハッシュ。order は元候補列に対する0始まりの並べ替え順。possible は先頭スロットと交換可能な元候補番号。values は元の先頭同点群に対する今回の得点で、同じ得点なら元の順を保つ。sealed.json で順位を固定してから採点する。
- cases.tsv は1候補を1枠として並べ替えてから同一コマを重複除去した結果。上位3件、1位の枠ID、該当の参考コマと順位を載せる。unknown の3問の正誤欄は「-」。top_frames は最高の既存得点を持つ異なる画像の枚数、can_be_first は先頭に来ることができる画像の枚数。metric_top_ties は再順位付け後に先頭と同じ追加得点になった交換可能な枠数。
- summary.tsv は状態別、scored.tsv は採点9問分。同じ語だけの主比較を word、同じ既存得点なら異なる語も交換する比較を score とした。gain と loss はID順からの変化で、対象の問IDも保存してある。proof.json で元集計と各出力のハッシュを照合する。
