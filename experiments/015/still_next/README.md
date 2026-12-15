# 固定36条件が揃った時点で残りの作業を整理する

[静止画優先の計画](../../REMAINING.md)と対で使用する。継続の指示に従い、開発40枚の組み立て、要求の照合、追加試験前の再集計と再照合の後、`report.py --save` で `NEXT.md` と `summary.json` を作成する。引数なしで同じ2ファイルの一致を確認して次の推論へ進む。失敗時はキューがエラーを記録して停止する。既存の停止印や保存済みの異なる出力は上書きしない。

再確認は `.local/sgg-env/Scripts/python.exe -B experiments/015/still_next/report.py`。手動で区切る場合のみ `--handoff` で停止印を作る。再開時は現在のプロセスとイベント記録を確認し、`report.py --release` でこの集計に対応する停止印だけを解除する。未起動なら `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 同じ画像で一方の成功と他方の失敗を追う

`.local/sgg-env/Scripts/python.exe -B experiments/015/still_next/evidence.py dev40-v1 --save` を実行し、`--save` なしで再計算する。固定したログの範囲内で全画像・全36方式を採点し直し、原画像、グラフ、出力されなかった判定も含む対象ペアの切り出しと要求・応答をハッシュで確認する。対象ペアは正例の両端に対応する候補の組。元の候補で両端がそろわない場合は検出段階から調べる。グラフのリンク先は保存された採用試行、画面の辺と判定は初回のみ。再試行で回収の有無が変わった場合は明示する。

[変化した画像の一覧](CHANGES.md)から対象を直接開くか、`.local/still-evidence/dev40-v1.html` をブラウザーで開く。左右を入れ替えたり、両側で正解した例、両側とも未回収、右側で回収・喪失、どちらかが反転した例に絞り込める。画像はローカルの元ファイルを参照するためHTMLの単独配布には対応しない。開発8枚の動作確認は `dev8-v1` を指定する。未使用の独立画像を読む経路は設けていない。
