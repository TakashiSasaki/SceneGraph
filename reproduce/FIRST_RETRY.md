# Gemmaの品名が途中で繰り返された1枚を検算する

[実験016の登録](../experiments/016/frame_stage/first_retry/PLAN.md)では、1枚から切り出した6領域を使用。元の実行で生成が打ち切られた3件と、既に正常だった3件を対象に、短い名前を要求する指示、反復ペナルティ1.1、両方の変更を比べる。新たな要求は18件。物品の正解台帳がないため、応答が閉じたことや物品の数は検出精度に換算できない。

元の画像はHumaidの [EgoViz-120](https://huggingface.co/datasets/humaidtech/EgoViz-120) の動画からPNGに変換した先頭フレーム。[出典、利用条件とハッシュ](../experiments/016/ego_attribution.json)と[配布元からの復元手順](cases/finder/README.md)を参照。

## 元の応答を調べる

[保存済みの18応答と元の6応答を配布中](releases/evidence-field-order-20261226.md)。[実測した改善と限界](../experiments/016/frame_stage/first_retry/RESULTS.md)。配布されている版は[台帳](assets.json)で確認できる。

[軽量クローンの手順1〜3](MINIMAL.md)で用意したフォルダーで実行する。最初の行は軽量クローン専用。1枚の画像、元の要求と応答の6組、元の設定、先頭画像の終了までの台帳を復元する。元動画やモデルの重みは不要。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-first-retry.txt | git sparse-checkout add --stdin
$p = ".\.venv\Scripts\python.exe"
& $p -m pip install -r reproduce/replay.txt
& $p -B -X utf8 reproduce/restore.py first-retry-source
& $p -B -X utf8 reproduce/replay_first_retry.py source
& $p -B -X utf8 reproduce/test_first_retry.py
~~~

動画ファイルを取得しない場合も、元のフレーム読込コードがPyAVを読み込むため `reproduce/replay.txt` のインストールが必要。追加推論を行う場合は同じ依存関係をGPU用の環境にも入れる。

[検算コード](replay_first_retry.py)で `6 original responses and 18 registered requests verified` が出れば、元の6応答と比較用18要求の登録が一致。テスト内の18応答には模擬サーバーを使う。実測結果の検算は次の手順で行う。

## 比較用に保存した応答から再集計する

~~~powershell
& $p -B -X utf8 reproduce/restore.py first-retry-v1
& $p -B -X utf8 reproduce/replay_first_retry.py verify
~~~

元の6応答と追加18要求の結果を別々にたどり、領域別の表と集計、応答、トークン数、処理時間を照合する。復元先は `.local/replay-frames/runs/` で、元の120グラフ分の実行フォルダーには書き込まない。実験対象は最初の1枚の6領域だけ。

## 同じ画像をGemmaに再送する

`first-retry-source` だけを復元した状態からでも実行できる。[GPU用環境とモデルを用意する手順](order/REPEAT.md)に沿って `reproduce/models.py D Q G runtime` まで進める。元の環境の重みを全て照合し、モデルを起動するのは `run` のGemmaだけ。他のGPUジョブの終了後に実行する。

~~~powershell
& $gpu -B -X utf8 reproduce/replay_first_retry.py runtime
& $gpu -B -X utf8 -u reproduce/replay_first_retry.py run --label trial1
& $gpu -B -X utf8 reproduce/replay_first_retry.py verify --label trial1
~~~

新しい記録は `.local/repeat-first-trial1/` に作る。再開時は同じラベルを使い、別の試行では変更する。新しい試行の再採点はその試行自身の結果と比較する。公開版の実行入口からGPUで同じ18件を再推論し終えたことは確認していない。
