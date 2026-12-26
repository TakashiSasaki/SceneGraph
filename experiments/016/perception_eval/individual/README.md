# 1語ずつ検出した候補で出し入れの回答が変わるか

[追加計画](PLAN.md) ｜ [元の4条件](../ACTIONS.md) ｜ [登録した408要求](registration/individual/tasks.jsonl) ｜ [設定と入力指紋](registration/individual/config.json) ｜ [素材と出典](../../perception_media/CREDITS.md)

2026年12月15日 JST に QS と GS を実行前登録した。DINO での同時検出結果を見て追加した開発用の探索である。今回の作業は実入力の登録と CPU 上の検査まで。実モデルの動作回答は採点していない。

|質問に添える情報|Qwen|Gemma|候補0件の時点|提示する枠|
|---|---|---|---:|---:|
|8コマの画像のみ|Q|G|対象外|対象外|
|画像と grouped-30 の候補|QD|GD|320 / 612|392|
|画像と single-30 の候補|QS|GS|0 / 612|3,732|

1モデルにつき204区間 × 3時点。末尾の繰り返しを含め延べ612時点、異なる画像IDは608件。QS/GS は1時点あたり12枠の上限で6時点から計10枠を除いた。既存の QD/GD とは204区間すべてで候補の記載が変わる。情報量が増えたこと自体で、動作や最後の出し入れの回答が改善したとはいえない。

## 登録と実行

リポジトリ直下で実行する。既存の solo、augmented の登録と合成画像、検査済みの [DINO出力](../predictions/receipt.json) が必要。既存の共有画像は読み取り専用で、照合した画像だけをこのフォルダの `.local/grids/` にコピーする。`freeze` は既存ファイルを上書きせず、不足分を作る。`check` は再計算と照合だけを行う。

```powershell
$python = '.local/sgg-env/Scripts/python.exe'
$dir = 'experiments/016/perception_eval/individual'
& $python -B -X utf8 "$dir/single.py" freeze
& $python -B -X utf8 "$dir/single.py" check
& $python -B -X utf8 "$dir/test_single.py" -v
```

登録設定の SHA-256 は `ab02fb494dffa36e764e45d4bdde56c9fa4d9544ab6240f243f05b182ca1fdbb`。既存の2つの登録と画像、モデル、指示、出力形式、画像順、実行コードを照合し、DINOの検出条件・要求ID・保存ファイル・時刻・スコア順を確認する。画像に添える情報は [action.py](../action.py) の `hints` で作成する。モデルの入力に正解や他条件の回答は渡さない。

次の Q と G だけがモデルを起動する。既存の共通GPUロック、512トークン上限、再開、HTTP記録、照合を使用する。追加台帳は `.local/runs/interactions-individual-v1/` に分離した。両方が完了したら `derive` で要求と応答を確認し、選択結果を `predictions/individual/` に作る。DINOを再実行する工程はない。

```powershell
& $python -B -X utf8 "$dir/single.py" Q
& $python -B -X utf8 "$dir/single.py" G
& $python -B -X utf8 "$dir/single.py" derive --save
& $python -B -X utf8 "$dir/compare.py" all --save
```

## 採点と検証

- `compare.py all` は元の `predictions/solo/` と `predictions/augmented/` の出力も揃ってから使う。`individual` は QS/GS だけ、`solo` は Q/G と QS/GS を採点する。`derive` と `compare.py` の再照合は `--save` なしで実施できる。
- [採点器](../assess.py)の判定を共用する。各条件で公開動作78件の厳密な一対一対応と、動画25本 × 4品目の最終動作100問を確認する。最後の実動作が注釈された33問を条件間の質問比較に使う。残り67問について注釈なしを物の不在と解釈しない。
- `assessment/all/summary.json` の `comparisons` は同じ単位での維持、獲得、脱落、双方未回収、差。主比較は `QD/QS` と `GD/GS`。明細は `events.jsonl`、`presented.jsonl`、`last.jsonl`、`paired.jsonl` に保存する。
- CPUテスト6件で、全204区間のヒント、上限、末尾の反復、空と失敗、模擬HTTP応答の保存と再生、時刻と応答の改変拒否、模擬6条件と既存4条件の採点の一致、登録と予測の照合を確認した。テスト用回答・台帳は一時領域で破棄する。

[6条件の結果と追試](RESULTS.md)。
