[追試手順と資料の出典](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-finder-20261222/reproduce/cases/finder/README.md) ｜ [軽量クローン](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-finder-20261222/reproduce/MINIMAL.md)

- Gitから検索目録3,349行を復元。「箱を最後に見た場所」を13秒までで検索すると12.267秒の候補を返します。
- `python reproduce/restore.py finder` と `python reproduce/finder_replay.py --save` で元の集計を照合し、根拠画像181枚を開ける画面を作ります。画像、記録、出典の計1,764ファイルです。ZIPは281,603,416バイト。照合値は[台帳](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-finder-20261222/reproduce/assets.json)にあります。
- 希望する場合は[動画の取得手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-finder-20261222/reproduce/cases/finder/README.md)で配布元から29映像を再構成し、画素と時刻を検算できます。動画の原本、モデル重みはこのZIPに含みません。

仮の収納履歴は明示的に選んだ場合だけ表示します。検索候補が現物の現在地や在庫数と一致する保証はありません。素材ごとの利用条件は上記手順と復元先の `experiments/016/finder/.local/credits.json` に記載しています。
