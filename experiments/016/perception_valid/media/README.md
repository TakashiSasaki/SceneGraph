# Perception Test validation の取得記録

公式 validation の注釈が利用できることを確認し、5,900 動画から、[事前計画](PLAN.md)に従い対象動作と物体の組に該当する 300 動画を候補として、25 本を層別に選定した。動作の個数、画像やモデル出力を選定順に使っていない。対象の順序は公開注釈に記録された参加物体の順であり、包含方向の確定を意味しない。

Copyright 2022 DeepMind Technologies Limited. [公式説明とライセンス](https://github.com/google-deepmind/perception_test#license-and-disclaimer)、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)、[validation 注釈](https://storage.googleapis.com/dm-perception-test/zip_data/valid_annotations.zip)、[validation 動画 ZIP](https://storage.googleapis.com/dm-perception-test/zip_data/valid_videos.zip)。公式注釈から対象の二物体の組と動作に基づいて抽出し、動画本体は ZIP の該当バイト範囲のみを取得した。注釈 ZIP の SHA-256 は [sampling.json](sampling.json) に記録する。個別動画の参照注釈と層対応、MP4 は Git 外に置く。

train で選んだ開発 25 動画と ID の重複はない。公式の別分割だが、出演者や類似場面、モデル学習データとの重複は未確認で、厳密な独立評価や独立の人手審査ではない。

再現時は既存の Python 環境を使い、先に注釈を照合してから選定を照合する。動画の照合にも配布元へのネット接続が必要。動画の再取得では `--check` を外す。記録されたハッシュと異なる場合は凍結した結果へ混ぜない。

```powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/perception_valid/media'
& $p -B "$d/get_annotations.py"
& $p -B "$d/pick.py"
& $p -B "$d/fetch.py" --check
& $p -B -m unittest discover -s $d -p test_pick.py -v
```

注釈本体は `.local/data/perception_valid016/valid_annotations.zip`、動画は `.local/data/perception_valid016/videos/`、参照注釈はこのフォルダの `.local/reference.jsonl` に置く。[fetch.py](fetch.py) は既存の `perception_media/fetch.py` を呼び、206 応答・範囲・配布物の版・ZIP CRC と SHA-256 を照合する。選定の詳しい動画別監査は `.local/selection_audit.json`、公開可能な集計とハッシュは `sampling.json` にある。
