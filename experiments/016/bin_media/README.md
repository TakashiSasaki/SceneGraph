# 016 箱の中の同型品と重なった日用品

[実写と個体の対応を見る](reference/gallery.html) ｜ [DINOの実測](RESULTS.md) ｜ [WISDOMの取得記録](reference/wisdom.json) ｜ [ARMBenchの取得記録](reference/armbench.json)

既存のYCB-Videoとは別に、実際の収納容器を撮った公開写真30枚と、画面で区別できる延べ205個体の位置を開発用に準備した。日用品を重ねた配置を2台のカメラで撮る場合と、同型品が並んだ場合を別々に扱う。公式テスト、独立評価、完全に隠れた品を含む実物台帳の検証には使わない。確認ページはローカルの原画像を参照する。図形はページ上で切り替えることができる。

|データ|採用範囲|画像数|画像内の個体数の合計|利用できる正解|
|---|---|---:|---:|---|
|WISDOM-Real|公式 train の12配置、高解像度|12|79|可視マスク、マスク外接矩形、数量|
|WISDOM-Real|同12配置、低解像度|12|80|同上|
|ARMBench Same-Object-Transfer-Set|公式 val の6画像|6|46|配布された矩形、輪郭、数量|

同じ配置の2画像は独立した別の在庫ではない。WISDOM の配置380では高解像度で11件、低解像度で12件の注釈がある。カメラ間の個体の同一性は仮定しない。ARMBench の画像444では箱内の同じ形の缶が4個ずつ3列に並んでいる。この「缶」は写真を確認した際の説明で、公開カテゴリは Object のみ。WISDOM にも種類ごとの正解がない。DINOの予測名や色、文字、容器との関係は採点しない。

## 出典と利用条件

**UC Berkeley** の [Warehouse Instance Segmentation Dataset for Object Manipulation, WISDOM-Real](https://sites.google.com/view/wisdom-dataset/dataset_links)。画像と注釈のライセンスは [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。日用品を黒い容器に入れ、静止後に撮影し手作業で注釈した手順は [Danielczuk ほかの論文](https://goldberg.berkeley.edu/pubs/depth-segmentation-icra-2019.pdf) にある。公式掲載の [実写用アーカイブ](https://drive.google.com/file/d/1-llS4fyJ2WIHx06_VdHd6uyyN6n02CHJ/view?usp=sharing) と [README](https://drive.google.com/file/d/1_BXTk7tgINMlDu_t96_PV7yFffqL-S9I/view?usp=sharing) を利用した。

**Amazon.com, Inc.** の [ARMBench Object Segmentation](https://huggingface.co/datasets/amazon/armbench-segmentation) の Same-Object-Transfer-Set。[Amazon Scienceの説明](https://www.amazon.science/code-and-datasets/amazon-robotic-manipulation-benchmark-armbench) と [Amazonの配布時のライセンス](https://huggingface.co/datasets/amazon/armbench-segmentation/blob/4444a1cc2c592afc3eea2b7da63aff11328e9aea/License-CC-BY.txt) を参照。採用したサブセットに同梱された License-CC-BY.txt でも [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) を確認した。

両資料とも2026年12月15日に登録・個別同意なく取得できた。CC BY 4.0 では表示条件を守って利用、改変、再配布ができる。上記の提供元と出典、ライセンスへのリンク、変更内容を示す。提供元の推奨と誤解される表示や追加の利用制限を避ける。変更は画像の抽出とファイル名の置換、公開注釈からの外接矩形・数量・重なりの算出、座標の正規化、確認用の図形の追加。写真そのものは加工せず、原本のバイト列と一致する。配布画像と圧縮データをGitに含めない。

## 採用範囲と検査

- [wisdom.py](wisdom.py) で582,264,228バイトの RAR と README の SHA-256 を確認する。2解像度で train の100配置と test の300配置がそれぞれ一致し、重複がないことを検査。train だけの2カメラ計200マスクを読み、背景0を除く異なる画素値を個体とした。1個体が複数の離れた領域に分かれても同じ値なら1件。座標は右下を含まない。
- 選択は[100配置の記録](reference/wisdom-selection.jsonl)から順に、2視点の少ない方の個体数が多い4配置、残りから公開外接矩形の IoU 0.10 以上の組数を両視点で合計して多い4配置、残りから2視点の多い方の個体数が少ない4配置。選定に正解を使った開発用の意図的な抽出で、母集団の平均や未知画像の性能は推定できない。重なりは矩形の交差なので物体の前後や実際の遮蔽率までは表さない。
- [armbench.py](armbench.py) は [Amazonの固定リビジョン](https://huggingface.co/datasets/amazon/armbench-segmentation/tree/4444a1cc2c592afc3eea2b7da63aff11328e9aea/archive) の19,814,367,023バイトの配布物から、18,200,189,081〜18,250,189,080バイト目の50,000,000バイトだけを取得。オフセットは0始まりで両端を含む。HTTP 206 と Content-Range、取得範囲の SHA-256 を確認し、辞書を必要としない DEFLATE ブロック境界から復号、完全な TAR ヘッダから読む。ファイル全体の SHA-256 は配布者のLFSメタデータとして記録しており、全体をダウンロードして検算していない。
- この範囲に完全に入った同型品の写真6件を全て使用。配布側の val のID 444、453、458、459、460、469 が該当し、順に12、8、5、10、1、10件。全てが多数の物品を含むわけではない。LabelMeの各輪郭を閉じた点列がCOCO形式の点列に一致し、座標の最小・最大点を含む外接矩形が配布側の xywh と一致することを全46件で確認した。輪郭の面積と実物の表面積は区別する。
- 両資料の配布物、入力画像、照合用の原注釈などの保存量は合計653,576,832バイト。取得先はリポジトリ直下の .local/data/bin016/。原画像から SHA-256 を介して匿名IDを決め、rgb/ にそのまま保存。EXIFは30枚とも空。匿名化の範囲はファイル名と入力項目で、画面内の表示は消していない。

## 入力と正解を分ける

[推論用24行](inputs/wisdom.jsonl) と [推論用6行](inputs/armbench.jsonl) に含めるのは画像ID・フレームID・時刻0・匿名パス・画像ハッシュ。1枚を1クリップとして扱う。外部物体ID、画像順序、配置名、解像度の種別、物体数、枠、カメラの対応、質問は渡さない。推論計画は[日用品](plans/wisdom.json)と[同型品](plans/armbench.json)を別に固定した。

[WISDOM照合用](reference/wisdom.jsonl) と [ARMBench照合用](reference/armbench.jsonl) は画像IDで接続できる。scene は配布元の配置・画像番号、view は視点、source_image はアーカイブ内の名前。objects の id は同じ画像内に限って個体を指す。rect は画素座標、bbox は幅と高さで割った xyxy。quantity は注釈された個体の数。物品のセマンティックな分類や、収納の前後で同じ個体を追うための正解は含まない。

[推論器](bin_probe.py) は入力の項目、パス、ハッシュを照合し、既存の recognition.py の共通50語・5問い合わせを使う。DINOの生候補は各画像で共用し、R2-D、R2-low、R2-cap12 の3条件を計算する。[採点器](bin_eval.py) はタスクと選択試行の関連、原本、保存済みの得点ファイル、候補の復号、全候補数を検査してから正解側を開く。正解の読み取りを別工程にし、模擬推論中の読取り禁止もテストした。OSによる隔離環境は使用していない。

## 再現手順

リポジトリ直下から実行。初めてローカルの画像を準備する場合は Windows の tar.exe を利用し、下の2つの取得コマンドを実行する。既存の異なるファイルは上書きしない。元資料の配布が変更された場合は不一致で停止する。

~~~powershell
$p='.local/sgg-env/Scripts/python.exe'
$d='experiments/016/bin_media'
& $p -B -X utf8 "$d/wisdom.py" --download --save
& $p -B -X utf8 "$d/armbench.py" --download --save
~~~

ローカルでの読み直し、入力照合、模擬テスト、確認ページの再作成結果の照合はCPUで行う。

~~~powershell
& $p -B -X utf8 "$d/wisdom.py"
& $p -B -X utf8 "$d/armbench.py"
& $p -B -X utf8 "$d/gallery.py"
& $p -B -X utf8 "$d/bin_probe.py" both check
& $p -B -X utf8 "$d/test_bin.py" -v
~~~

D が実モデルの実行段階。both は順に2実行を処理し、wisdom または armbench に替えると片方だけを対象にする。既存GPU排他制御と実行台帳を使用し、終了済みの要求は再送しない。原本はこのフォルダの .local/runs/bin-wisdom-v1/ と .local/runs/bin-armbench-v1/ に残る。採点は --save で新規保存、指定なしで再計算と全バイトの比較を行う。

~~~powershell
& $p -B -X utf8 "$d/bin_probe.py" both D
& $p -B -X utf8 "$d/bin_eval.py" both --save
& $p -B -X utf8 "$d/bin_eval.py" both
~~~
