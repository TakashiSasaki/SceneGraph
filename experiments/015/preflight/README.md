# 独立画像の入力と予定表の事前点検

[仮の台帳](provisional.tsv)は、[画像別の出典](../dataset/ATTRIBUTION.md)のある60枚を対象に、審査待ちの選定を仮定した実行前の照合用。各行は処理または出力先を示す。実行済みの数や実推論回数ではない。推論を許可する freeze.json はこの手順では作らない。採点用の画像群や正例を推論側へ渡さない。

| 種別 | 行数 | 対象 |
|---|---:|---|
| base | 360 | Qwen、Gemmaの物体、同時生成、説明 |
| detector | 660 | 10語ごとのDINOと各画像の集約 |
| graph | 2,160 | 固定36条件。単体は各7方式。14×60と併用22×60 |
| extended | 2,180 | V00〜02、共通20枚のV03、BUD1〜2、審査待ちで事前指定したD07全景＋タイル、H05の座標置換とT03 |

[検証結果](preview.json)は画像IDとSHA-256を旧実験と016の公開写真にも照合し、群別の固定順、共通20枚、83件の負例候補の範囲も確認する。写真の内容が似た別カット、事前学習での露出は排除できない。負例は人間が否定した件数と分ける。

[追加試験](../test_extensions/README.md)の審査待ち規則を使用。実行前に開発結果と選定・審査範囲、適用したコードと元資料のハッシュを確定する。参照用の仮台帳をそのまま独立実行の判断には使わない。選定が変わったときは別の版で照合する。元の検出結果を必要とする画像別のペア数や再検証、再試行、人手判定、[BUD3](../BUD3.md)の単独計時はここには含まれない。GPUキューでは開発8枚で全36条件の単独計時を指定した。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/015/test_preflight.py --check
.local/sgg-env/Scripts/python.exe -B experiments/015/run_budget.py dev8-v1 budget-dev8-v1 dev8 core --plan-only
~~~
