# 写真から検出、物品の選択、収納先の判定までをCPUでつなぐ

[試験計画](PLAN.md) ｜ [検出だけを追試](../detector/README.md) ｜ [候補を固定して追試](../README.md) ｜ [実行と照合のコード](../../../linked.py)

実写16枚と合成8枚を使います。対象と相手の枠や識別子が変わることを想定し、2つの検出結果でそれぞれ参照との対応を作ってから、同じ写真での正誤の変化を比べます。位置規則とGemma・Qwenの8条件で216組です。

## 自分で検出から推論する

Windows x64、Python 3.12。[軽量な導入手順](../../../MINIMAL.md)で `master` を使い、手順1と2に続けて実行します。24画像と以前の140応答を復元します。追加実験の準備と実行に元のGPU用の検出配列は不要です。最初のテストは新しい推論をせず、応答の再利用、変更、候補がなくなった場合、再開、破損の検知を確認します。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-locate-first
& $p -B -X utf8 -m unittest discover -s reproduce -p test_linked.py -v
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -m pip install -r reproduce/inference.txt
& $p -B -X utf8 reproduce/models.py D G Q cpu
& $p -B -X utf8 -u reproduce/location_detector.py local --threads 4
& $p -B -X utf8 reproduce/linked.py --detector local
& $p -B -X utf8 reproduce/linked.py local --detector local --prepare-only
& $p -B -X utf8 -u reproduce/linked.py local --detector local
& $p -B -X utf8 reproduce/linked.py local --detector local --verify
~~~

- `--detector local` は直前の `cpu-detector-local` を指定します。試行名のない `linked.py --detector local` では、元の140応答と新しい456検出、質問、写真を照合し、同じ内容の要求と再推論する要求を数えて終了します。
- 次の `local` は関係判定の試行名です。途中で停止したら同じ実行コマンドをもう一度使うと、保存済みの応答を照合し、残りを処理します。モデルと入力が同一なら以前の無効応答もそのまま使用します。以前の応答は比較の基準にもなります。
- **全ての固有要求を新たに推論**する場合は、関係判定の試行名を別の名前にして、実行時に `--fresh` を指定します。たとえば `& $p -B -X utf8 -u reproduce/linked.py fresh1 --detector local --fresh` です。再開時にも同じオプションを使います。
- `.local/cpu-still/cpu-linked-local/` の `design.json` に質問と要求の対応、`manifest.json` に再利用と新規処理の一覧、`pairs.tsv` に写真ごとの前後、`comparison.json` に集計と各判定の詳細が残ります。`selected` の `reused` が真なら試行IDは `cpu-locate-first` の記録、偽ならこの試行の記録です。生の応答は各試行の `raw/先頭2文字/試行ID/response.bin` にあります。

同じ要求を使った分は独立した再推論に数えません。開発に使った写真、語彙、位置規則を固定した追試で、初めて見る写真での精度を測る試験とは区別します。
