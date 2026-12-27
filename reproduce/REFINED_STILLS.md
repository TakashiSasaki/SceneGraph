# 静止画38枚に対する再判定を追試する

[8通りの再判定と従来15方式](inventory/public-stills/refine/README.md) ｜ [呼び出しと処理時間](inventory/public-stills/refine/service/README.md) ｜ [元の検出・説明文・直接生成](inventory/public-stills/README.md) ｜ [追加の記録を取得](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-refined-stills-20261227)

## 1. 公開した結果から採点を再現する

Windows PowerShellとPython 3.12を使用します。既存の完全な作業コピーでは仮想環境の作成から始めます。GitのファイルとCPUだけで、モデルに渡した候補と返答、正解枠、検索順位、時間を検査できます。ここではモデルの重みは読み込みません。

~~~powershell
git clone --depth 1 --filter=blob:none --no-checkout --branch master https://github.com/TakashiSasaki/SceneGraph.git still-review
Set-Location still-review
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
Get-Content -Encoding ascii reproduce/sparse-stills.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv\Scripts\python.exe'
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -B -X utf8 reproduce/test_refinement.py -q
& $p -B -X utf8 reproduce/still_refine.py
& $p -B -X utf8 reproduce/repeat_refine.py check
& $p -B -X utf8 reproduce/continued_replies.py public-v1 --decode --prefix
& $p -B -X utf8 reproduce/refine_view.py
~~~

`still_refine.py` は先の8条件304行と再判定の8条件304行を結び、最初に保存した384行のハッシュと照合します。直接生成・DINOの13通りのグラフと再判定の8通りを比較します。説明文の2通りは位置を採点できないため別に表示します。

`continued_replies.py` は、先に解析した記録から引き継いだ232件の視覚言語モデルの処理と、追加の224件を区別します。`--decode` で元の応答からグラフを読み直し、`--prefix` で反復が初めて検出できる位置の前後を照合します。生成を打ち切る処理は実行しません。

## 2. 元画像・生の要求と検出配列を照合する

新しい作業コピーで実行します。原画は既存の `016-images` を使います。追加分のログが不要なら `016-final-public-v1-logs` と `dispatch-467-467` は省けます。

~~~powershell
$parts = '016-images','016-final-public-v1','016-final-public-v1-logs','dispatch-467-467'
& $p -B -X utf8 -S reproduce/estimate.py @parts
& $p -B -X utf8 -S reproduce/restore.py --link @parts
& $p -B -X utf8 -S reproduce/restore.py --offline --verify @parts
& $p -B -X utf8 reproduce/repeat_refine.py inputs
& $p -B -X utf8 reproduce/refine_archive.py --replay
& $p -B -X utf8 reproduce/still_refine.py --runs
& $p -B -X utf8 reproduce/continued_replies.py public-v1 --raw --decode --prefix
& $p -B -X utf8 reproduce/refine_view.py --local
~~~

`.local/reports/public-refined.html` を開きます。最初の `refine_archive.py --replay` は必要に応じて検出器のトークナイザーを取得します。取得後は `--offline` を追加できます。画像は[出典と帰属](../experiments/016/public_media/assets.jsonl)を参照してください。公開写真の注釈の出典と評価範囲は[最初の報告](inventory/public-stills/README.md)にあります。

この実行は以前の `public-v1` を継続しています。復元先を `.local/recognition-full-016/runs/public-v1` として、先の `.local/recognition-016/runs/public-v1` と分けました。両者は一部の試行ID、物体とグラフを共有するため、件数を加算しないでください。分割や単語別検出の原出力は[15方式の手順](inventory/public-stills/README.md)で別に復元できます。

## 3. 元画像で認識を実行し直す

手順2の原画に加え、[推論環境](README.md)のGPU用Pythonを `$gpu` に設定して使います。重みと推論用の実行環境は公開した取得先と照合値から用意します。試行名 `trial01` は新しい名前に置き換えられます。[直接生成のみの追試](inventory/public-stills/README.md)と異なる名前を指定してください。

~~~powershell
& $gpu -B -X utf8 reproduce/models.py D Q G runtime
& $gpu -B -X utf8 reproduce/repeat_refine.py inputs
& $gpu -B -X utf8 reproduce/repeat_refine.py run trial01 D
& $gpu -B -X utf8 reproduce/repeat_refine.py run trial01 Q G verifyQ verifyG
& $p -B -X utf8 reproduce/repeat_refine.py score trial01
~~~

DINOを先に別プロセスで実行し、QwenとGemmaそれぞれの直接生成を終えてから候補を統合します。新しい認識結果には元の公開時と異なる試行IDを使い、採点結果を `.local/refine-repeats/trial01` に書きます。再実行の16条件には検出の4通りとVLMの12通りが含まれます。別実行の単語別・分割検出はここでは再計算しません。再判定の出力から親候補の競合を調べる事後の試算は、元の得点とは別に `parent-diffs.tsv`、`parent-cases.tsv`、`parent-queries.tsv` に書き出します。
