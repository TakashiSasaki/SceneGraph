# 公開版の追試

## 予測した物体と関係をCPUで採点し直す

Gitに含めた[予測グラフ](graphs/)から検出した物体、関係、向きを採点し、1件ごとに[015の記録](../experiments/015/measurements/)と[016の記録](../experiments/016/scope_grid/reports/)に照合します。Python 3.12で実行します。依存ライブラリの導入後、この検算はオフラインで動作します。GPU、モデル、元の実験を実行したPCのフォルダーは不要です。

```powershell
git clone https://github.com/TakashiSasaki/SceneGraph.git
cd SceneGraph
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r reproduce/requirements.txt
.venv\Scripts\python.exe -B -X utf8 reproduce/check.py
```

macOSやLinuxでは、仮想環境を `python3.12 -m venv .venv` で作成し、最後の2行の実行ファイルを `.venv/bin/python` に置き換えます。動作を検証した環境はWindows x64、CPython 3.12.16です。

|対象|採点を確認する単位|2026年12月21日時点の期待値|
|---|---|---|
|[015 開発用](../experiments/015/RESULTS.md)|40枚 × 36方式|1,440件一致|
|[015 独立画像](../experiments/015/replication/INDEPENDENT.md)|60枚 × 36方式|2,160件一致。B-JGD-PQで指定した関係17枚、うち逆向きも出た4枚|
|[016 入れ子収納](../experiments/016/scope_grid/RESULTS.md)|1配置6枚、両しきい値の検算済み20実行|360/432グラフ、完成44、種類・位置・向きが合う直接の関係0|

[check.py](check.py) は引数 `015`、`016` で片方だけを実行できます。不一致では終了コードが0以外になります。端末への表示は015の5方式に絞り、全36方式で物体の回収数、両端、正方向、逆方向、辺の数を検査します。015は画像ごとに指定した一つの正例を用いており、出力した全関係の適合率は分かりません。016は未完成のグラフも分母に残しています。

## 元の記録との対応

[書き出しコード](export_graphs.py)は015で元の試行台帳から採用された候補集合と各方式の辺を取り出します。016は推論の最終出力を元の順序で格納し、解凍した内容のSHA-256を採点時の記録と照合します。再利用した2実行に含まれるOCR等は[登録した範囲](../experiments/016/scope_grid/registration/units.tsv)に従って除外します。参照物体は可視マスクを用いて抽出しています。

ここでの一致は、**保存した予測から得点を再現できたこと**を示します。モデルの推論をもう一度行った場合の一致、動画の追跡、実物の所在の正しさ、人手審査の完了を表すものではありません。
