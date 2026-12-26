# 質問時刻までの映像で調べた机2本・箱1本の照合用データ

[結果と個別の比較](https://github.com/TakashiSasaki/SceneGraph/tree/evidence-deadline-first-20261227/reproduce/inventory/deadlines/first) ｜ [必要な範囲だけを取得する手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-deadline-first-20261227/reproduce/DEADLINES.md)

- `deadline-cpu-first` は机2本、途中3時点の各2通りと終端、計14試行のE5・SigLIPの要求、応答、ベクトル、実行と読み込みの記録です。箱の7試行は既存の `016-bin-video` から読みます。
- `deadline-recheck` は箱の第1時点の2条件をCPUで独立に計算した記録です。132ベクトルと320列の順位が一致しました。元の21試行に再計算分を加えません。
- 同じ10問を各収録3時点で比較し、親を推定する条件の順位統合では延べ90問中35問で先頭の観測が変わりました。実際の所在の正誤は未判定です。これら3収録は全14本の部分集合です。

同じタグの `reproduce/restore.py` と `reproduce/assets.json` を使ってください。原画を載せた比較画面と検算用の集計はGitの同じタグにあります。
