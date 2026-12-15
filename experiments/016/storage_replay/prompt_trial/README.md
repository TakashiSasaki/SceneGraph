# 収納5収録の引用指示を変えた40要求

[比較規則](PROTOCOL.md) と [事前登録](registration.json) を参照。旧版で複数時点の根拠が必要だった10問のみに適用する。各問 Qwen、Gemma と頭部、頭部＋手首の4条件。元の直接回答 SEQ の対照は同じ画像・同じ制約で、指示文だけが異なる。第1問と既存の結果は変えない。

## 実行

リポジトリ直下の PowerShell で行う。元の環境、`storage_media/.local/frames` の静止画と `storage_media/.local/runs/storage-qa-v1` の台帳が必要。既存の採点資料とコードも登録したハッシュで照合する。

```powershell
$py = '.local/sgg-env/Scripts/python.exe'
$dir = 'experiments/016/storage_replay/prompt_trial'
& $py -B "$dir/register.py"
& $py -B "$dir/execute.py" check
& $py -B "$dir/test_trial.py" -v
```

ここまでは CPU のみ。事前登録は推論前に `register.py --save` で作成済み。登録済みファイルは上書きしない。照合した登録ファイルの SHA-256 は `4a9f246e8434d81009471e359bc8e17c51d5210a400f4ea7b2e3caa97a296d3e`。テストは一時台帳と模擬応答を使い、実際の送信用 JSON の組立・受信処理を通す。実行結果と混ぜない。

GPU を使う処理は次のコマンドだけ。元の実行と同じローカルサーバーと重みを利用する。同じ GPU で別のモデルを動かしていないときに実行する。

```powershell
& $py -B "$dir/execute.py" Q G
```

Q と G の分割実行も可能。専用台帳はこのフォルダの `.local/ordered-v1` に作る。途中で止まった場合は同じコマンドで開始していない要求のみ送る。開始済みで出力が確定しなかったケースは interrupted。エラーの自動再試行はない。`execute.py prepare` は任意で台帳のみ準備する。台帳を削除すると開始済み件数を追跡できなくなる。

40件の処理が終了したら、CPU で採点・再照合する。

```powershell
& $py -B "$dir/score.py" --save
& $py -B "$dir/score.py"
```

`--save` は不足する報告ファイルのみを新規作成する。引数なしはファイルを作らず全バイトを照合する。両方とも途中の台帳、事前登録した比較対象の変更、画像・応答の破損を検出すると停止する。

## 読み方

|出力|内容|
|---|---|
|`reports/summary.json`|全体とモデル別・視点別の件数。`groups.all.results.pair_cited` が主要指標の分子。母数は40。対応比較は `groups.all.paired.SEQ.pair_cited`|
|`reports/ordered.jsonl`|40件。原文の回答・引用とカメラ別のコマ ID、参照終点、不足した入力・引用、本文中の ID、台帳の照合情報。無効時の引用を再利用しない|
|`reports/paired.tsv`|主比較 SEQ と補助比較 CHECK の各40件。gain は追加指示だけが該当、loss は元回答だけが該当。invalid は少なくとも片方が無効|
|`reports/transitions.tsv`|同じ2コマの引用状況。3方式×40件。どちらかの画像が入力にない場合は available が False|

`pair_cited` は指定の最後の直接観測と別の終点を引用した場合に加算する。`ordered_pair` はさらに配列の時刻が非減少のもの。`chain_covered` は問ごとの全終点の引用。入力にある数は旧40件で最後の直接観測と別の終点が36件、全終点が30件。集計中の available 系項目は有効な回答に限る。失敗数と合わせて読む。`available_seconds` は台帳に残った各試行の処理秒数の合計で、起動時間や欠測時間を含まない。

引用 ID が適切でも、コマの意味や物の所在まで正確に理解したとは限らない。5収録に対する AI 作成の補助指標であり、人による照合や独立試験は別途必要。
