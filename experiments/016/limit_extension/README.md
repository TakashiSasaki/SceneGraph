# 016　Gemma の再確認で上限を変えたときの追加比較

[先行の24件](../measurements/HOUSEHOLD_LIMIT.md)を再利用する。[比較規則](PROTOCOL.md) と [追加要求の一覧](preflight/requests.jsonl) は追加推論より前に固定した。新規は元打ち切り分の延長39件と推論予算ゼロ276件で合計315件。全景と切り出しは同じ物体を含むため、独立した300物体の結果とは扱わない。

## 手順

リポジトリ直下の PowerShell から実行する。元画像、先行の候補・再確認・24件追試の生台帳、固定した票・検索結果、公開注釈を保存したローカル環境が必要。prepare は初回のみで実施済み。[設定](preflight/config.json) の要求一覧 SHA-256 は `77a6b84fa034946a815169fb0f9d6658fe485f0f6f6392c7166ee452c4bf3b26`。

```powershell
$p = '.local/sgg-env/Scripts/python.exe'
$x = 'experiments/016/limit_extension'
& $p -B -X utf8 "$x/extension.py" check
& $p -B -X utf8 "$x/test_extension.py" -v
```

上は CPU の照合と試験。ネットワークへの送信は行わない。モデルの重みは保存された設定のハッシュを使い、実ファイルとの照合は run で行う。テストは元の保存応答を模擬HTTPクライアントで返して315要求の専用一時台帳を作り、手順通りに採点する。一時台帳や模擬順位は測定に使わない。

```powershell
& $p -B -X utf8 "$x/extension.py" run
& $p -B -X utf8 "$x/extension.py" rank
& $p -B -X utf8 "$x/extension.py" score
& $p -B -X utf8 "$x/extension.py" score --verify
```

- **run** だけが GPU とローカルサーバーを使う。Gemma のみを起動し、元のサーバー設定に対する起動引数とHTTP本文の変更を照合する。台帳はこのフォルダ内の `.local/limit-extension-v1/`。中断時は同じ run で未開始分から再開する。開始済みで確定出力がない場合は interrupted とし、再送しない。元の台帳を変更しない。
- **rank** は完了した全要求の出所とハッシュを確認し、既存の Qwen 応答、DINO 枠、SigLIP の商品名判定をそのまま使う。全4方式について回答、各14方式×21問×4規則の順位と照合情報を `.local/rankings/` に保存する。注釈を読み込む前に全方式を固定する。
- **score** は全順位を再構成して照合してから、既存の固定枠と公開注釈で集計する。A は既存の [固定枠](../measurements/household-search-vote-v1-fixed.json) と [検索](../measurements/household-search-vote-v1.json) に一致する必要がある。`--verify` では報告を作成せずに保存済みの全バイトと比較する。各段階で食い違いがあれば停止する。

## 報告

|ファイル|内容|
|---|---|
|`reports/summary.json`|policies の A〜D に、固定枠 fixed、A からの増減 vs_A、カタログ検索 search を記載。inference に設定別・抽出群別の件数と費用|
|`reports/changes.jsonl`|300行。元の枠と視点ごとの応答、先行・追加の区別、選んだ設定、台帳の試行ID、参照への対応|
|`reports/pairs.jsonl`|4方式×163行。対応した107物体、未回収13物体、未対応43枠を区別。150枠の候補を間引いても位置対応を取り直さない|
|`reports/questions.jsonl`|4方式×1,176行。質問ごとに上位1・3、収録ごとの最終時刻と位置、未確認の候補を記録|

たとえば `policies.C.fixed.G-crop` は元の切り出し150枠すべてで Gemma の zero 応答を使った場合の集計。`policies.C.search["oneproduct/majority-crop/product"]` は同じ条件で既存の多数決を用いた商品名検索。入力は同じ DINO の枠で、Gemma 単独の物体検出の評価にはならない。

`inference.arms` のキーは `抽出群/元の終了状態/視点/設定`。例として `remaining276/truncated/whole/extend` は追加17件に対応する。all と各内訳を重ねて数えない。`inference.recorded` は元の Gemma 300件、先行72件、今回315件の実測を一度ずつ集計する。先行の repeat は自動再試行と分けた意図的な同条件の再送。採用した回答以外も含む。対して `inference.policy_cost` は各方針を単独で使った場合の記録上の試行時間とトークン数の合計。B・D は元の打ち切り分も含め347件、C は最初から全て zero として300件を計上する。
