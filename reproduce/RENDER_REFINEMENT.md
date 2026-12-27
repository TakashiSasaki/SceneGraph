# 3D画像で検出・検索・収納の経路を追試する

[基本画像144枚](inventory/render-v1/refine/README.md) ｜ [別の角度から撮った54枚](inventory/render-v1/refine/views/README.md) ｜ [配布内容](releases/evidence-render-rechecks-20261228.md) ｜ [結果カタログ](../catalog/README.md)

## 1　Gitで公開した記録から順位と採点を再計算する

CPUとPython 3.12で実行できます。WindowsのPowerShellでの例です。既存の作業に干渉しないよう、新しいフォルダーを使います。

~~~powershell
git clone --depth 1 --filter=blob:none --no-checkout --branch master https://github.com/TakashiSasaki/SceneGraph.git render-repeat
Set-Location render-repeat
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
$lists = 'sparse-render','sparse-perception'
$lists | ForEach-Object { Get-Content -Encoding ascii "reproduce/$_.txt" } | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv/Scripts/python.exe'
& $p -m pip install -r reproduce/requirements.txt
& $p -B -X utf8 reproduce/test_render_refine.py -q
& $p -B -X utf8 reproduce/test_render_paths.py -q
& $p -B -X utf8 reproduce/test_render_view.py -q
& $p -B -X utf8 reproduce/render_queries.py
& $p -B -X utf8 reproduce/render_observations.py
& $p -B -X utf8 reproduce/render_refine.py both
& $p -B -X utf8 reproduce/render_paths.py
& $p -B -X utf8 reproduce/render_view.py
~~~

- 最初の6方式と再判定8方式で、グラフから過去の画像を検索し、質問後のコマが順位に影響しないことを確認します。順位の照合後に台本から物品・時刻・経路を採点します。14方式 × 2表現 × 4索引 × 240問です。91対の比較は同じ質問を使います。
- `render_paths.py` は最初に条件を満たせなくなった段階と、直接の親までの一致を調べます。元の質問文とI4を使う120問に限ります。後から加えた分析で、元の判定と別のファイルを使います。
- [画像と質問の比較画面](inventory/render-v1/refine/view.html)には部屋1の6枚が入っています。全画像は次の手順の `render` だけを復元しても表示できます。ダウンロードしたHTMLを別の場所に保存した場合は、画面下部から手元のPNGファイルを選ぶこともできます。

## 2　カラー画像・マスク・検出配列・生の応答から検算する

基本144枚のうち配置 `r22` は確定済みの予備6枚、残り138枚は今回完了した実行、追加の54枚は別の実行です。別名で配布した途中経過はこの検算に不要です。入力やモデルの重み、時系列の説明は[公開の手引き](README.md)を確認してください。

~~~powershell
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
$packs = @('render','016-render-views',
           '016-snapshot-render-pilot-v1','016-snapshot-render-pilot-v1-logs',
           '016-final-render-v1','016-final-render-v1-logs',
           '016-final-extra-views-v1','016-final-extra-views-v1-logs',
           'dispatch-469-471')
& $p -B -X utf8 -S reproduce/estimate.py @packs
& $p -B -X utf8 -S reproduce/restore.py --link @packs
& $p -B -X utf8 -S reproduce/restore.py --offline --verify @packs
& $p -B -X utf8 reproduce/render_refine_archive.py
& $p -B -X utf8 reproduce/render_refine.py both --source
& $p -B -X utf8 reproduce/test_repeat_render.py -q
& $p -B -X utf8 reproduce/repeat_render.py inputs
& $p -B -X utf8 reproduce/repeat_render.py check
~~~

初回の `render_refine_archive.py` は照合値を固定した検出器のトークナイザーを取得します。その後は `--offline` を付けられます。予備分と直接生成の途中記録の復元先は `.local/recognition-016/runs/`、完了分は `.local/recognition-full-016/runs/` です。`repeat_render.py check` は3つの公開実行から、追加の推論を行った場合と同じ集計処理を通して検算します。

## 3　新しい推論を実行する

2のうち入力に必要なのは `render` と `016-render-views` です。[推論環境の準備](README.md)を済ませ、CUDA用のPythonを `$gpu` に設定します。新しい試行ごとに `trial01` を変更してください。

~~~powershell
& $gpu -B -X utf8 reproduce/models.py D Q G runtime
& $gpu -B -X utf8 reproduce/repeat_render.py run trial01 D
& $gpu -B -X utf8 reproduce/repeat_render.py run trial01 Q G verifyQ verifyG
& $p -B -X utf8 reproduce/repeat_render.py score trial01
~~~

- 同じ入力を基本と追加の計198枚にまとめて推論します。DINOを先に走らせ、次のコマンドでQwenとGemmaが画像の説明とグラフ生成を行い、その両方が終わってから候補を再判定します。準備したマスクや正解の経路をモデルに入力しません。3Dレンダリングの再実行と中間画像のEXRは不要です。
- 実験記録は `experiments/016/runs/repeat-render-trial01/`、採点は `.local/render-repeats/trial01/` に分かれます。検索の入力に戻すのは基本の144枚です。残る54枚は `extra.json` で比較します。入力を処理する順序や環境によりモデルが異なる応答を返しても、別試行として採点します。
- 検算の範囲は、過去の記録を使ったCPUでの再集計、入力画像、元の出力、実行名と順序のテストまでです。新しいGPU推論での出力の再現性は別途評価が必要です。
