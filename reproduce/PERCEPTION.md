# 公開動画50本の判定を追試する

[収納動作の結果](../experiments/016/perception_eval/individual/RESULTS.md) ｜ [検証側の最終目撃](../experiments/016/perception_valid/RESULTS.md) ｜ [実験001〜016の索引](inventory/README.md)

「物と容器が同じコマで見つかったか」「実際に出し入れしたか」「最後に見えた時刻と位置を答えられたか」は別々に検算する。開発25本と検証25本は動画IDが異なる。検証側で評価したのは検出と検索で、開発側の出し入れ6条件を再実行したものではない。公式注釈に基づく補助試験なので、現物の現在地や不在の正答率として使わない。

## GitとCPUだけで再採点する

[軽量取得の手順1](MINIMAL.md#1-対象を絞って取得する)を済ませ、リポジトリのルートから実行する。Windows、PowerShell、Python 3.12を使用する。既に全体を取得した場合は先頭の1行を省く。検算で作る時刻表、選定記録、注釈は各 `.local` 内に置く。既存ファイルの内容が異なる場合は上書きせず停止する。

~~~powershell
Get-Content -Encoding ascii reproduce/sparse-perception.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv/Scripts/python.exe'
& $p -m pip install -r reproduce/perception.txt
& $p -B -X utf8 -S reproduce/video_pairs.py
& $p -B -X utf8 reproduce/action_scoring.py
& $p -B -X utf8 reproduce/valid_scoring.py --offline
& $p -B -X utf8 reproduce/video.py --train-check
& $p -B -X utf8 experiments/016/perception_valid/search/test_selection.py
& $p -B -X utf8 reproduce/test_perception_replay.py
~~~

|処理|確認するもの|
|---|---|
|`video_pairs.py`|標準ライブラリだけで条件ごとに拾えた動作を数え、候補を変えたときの質問ごとの得失と照合|
|`action_scoring.py`|17,540コマ分の時刻表と参照注釈、8枚組204区間の抽出順、6条件の予測から78動作と最後の実動作を問う33問を再採点。対応のある18比較を照合|
|`valid_scoring.py`|18,062コマ分の時刻表、選定記録、参照注釈、640枚への7,040件の検出要求と3,840件の出力を照合。通常1,500件と裏付け条件500件の順位、23表を再生成して比較|
|`video.py --train-check`|同じ検索・採点コードを開発側にも適用し、順位と17表を検査。1表は行順だけを無視|
|テスト2本|選定層と出典の混同、時刻・画像の差し替え、誤った保存先、注釈の欠落・既存ファイルとの衝突等を検出|

順位の件数には同じ問いの条件違いを含む。検証側の主比較の分母は68問。ここまでの採点は保存済みの予測を使う。開発側の時刻検査は保存したPTSからサンプル位置と注釈の時刻誤差を再計算し、公式フレーム数と復号件数の既知の差1件を含めて照合する。MP4そのものや動画の解像度の再確認は含まない。画素、モデル本体、サーバーの応答を照合するには、さらに対応する入力や生記録を使う。

## 生記録と入力画像まで照合する

[配布台帳](assets.json)に該当のZIPがある版で、必要な組だけ取得する。復元用のZIPは `.local/downloads` に残る。再取得を禁止する場合は復元コマンドに `--offline --verify` を付ける。

~~~powershell
& $p -B -X utf8 reproduce/restore.py 016-perception-frames perception-actions-v1 --link
& $p -B -X utf8 reproduce/action_scoring.py --raw
~~~

開発側のJPEG 1,204枚から8枚組204区間の画像を作り直してSHA-256を照合する。さらに保存されたQwen・Gemmaの生応答1,224件を読み直し、登録済みの予測と比べる。

~~~powershell
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -B -X utf8 reproduce/restore.py perception-valid-frames perception-valid-dino --link
& $p -B -X utf8 reproduce/valid_scoring.py --arrays
& $p -B -X utf8 reproduce/valid_scoring.py --arrays --offline
~~~

検証側の抽出済みJPEG 1,237枚のうち検出用640枚を照合し、7,040件の保存配列から出力を再構成する。初回は [Grounding DINO Tiny の tokenizer.json](https://huggingface.co/IDEA-Research/grounding-dino-tiny/blob/a2bb814dd30d776dcf7e30523b00659f4f141c71/tokenizer.json) だけを取得し、登録版のSHA-256を検査する。推論用の全重みは取得しない。配列の検算では登録時のモデルファイル一覧を使用し、重みそのものを検証しない。

元動画の閲覧用には `restore.py 016-perception-video perception-valid-video` を使う。開発側のMP4のハッシュ、フレーム数、解像度も照合する場合は、復元後に `& $p -B -X utf8 experiments/016/perception_valid/search/check_train.py` を実行する。動画からの再抽出やモデルを動かす追試は[開発側の取得記録](../experiments/016/perception_media/CREDITS.md)、[検証側の取得記録](../experiments/016/perception_valid/media/README.md)、[検出と検索の再現](../experiments/016/perception_valid/README.md)、[動作の比較条件](../experiments/016/perception_eval/individual/PLAN.md)を参照する。再推論は検算用のコピーと分けて行う。

## 公開写真38枚の単語別検出

同じ配布回に含めた別の静止画試験。動画の検証側25本とは別に扱う。上記の `--arrays` と同じ環境を使い、`public_single.py` が含まれる版で実行する。

~~~powershell
& $p -B -X utf8 reproduce/restore.py 016-images public-single-v1 --link
& $p -B -X utf8 reproduce/public_single.py
& $p -B -X utf8 reproduce/public_single.py --offline
~~~

単語別に各50回、計1,900件の要求と検出配列から4条件×38枚の152件を再構成する。入力画像、保存したトークン列、しきい値の比較、領域の座標、語、重複除去と結果を照合する。初回に上記のトークナイザーがなければ取得する。CPUでスコアを計算し直し、許容差0.000001以内で両しきい値の判定が一致することを確認してから、同点付近の順序には保存時のGPUの値を使う。

|検出語の扱い|0.30超|0.20超|
|---|---:|---:|
|検出器の復号語に基づき選別|2,379|3,671|
|照会した単語を割り当てる|2,396|5,933|

数値は38枚の重複整理後の候補数の合計。各条件で空の写真は0枚だった。該当する物品が実在したか、正しい名称だったか、収納場所が検索できるかの判定は含まない。

## 出典と加工

[Perception Test](https://github.com/google-deepmind/perception_test) — Copyright 2022 DeepMind Technologies Limited. 動画と注釈は [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。公式の [train 動画](https://storage.googleapis.com/dm-perception-test/zip_data/train_videos.zip)・[注釈](https://storage.googleapis.com/dm-perception-test/zip_data/train_annotations.zip)、[valid 動画](https://storage.googleapis.com/dm-perception-test/zip_data/valid_videos.zip)・[注釈](https://storage.googleapis.com/dm-perception-test/zip_data/valid_annotations.zip) から対象を選び、MP4を抽出し、フレームをJPEGへ変換した。時刻表、対象の動作と組に絞った参照注釈、検証側の選定経緯は [video-inputs.json.gz](video-inputs.json.gz) と [valid-inputs.json.gz](valid-inputs.json.gz) に分けて収録した。質問、方式、予測と採点は本実験で作成した。再利用時は出典、権利表示、ライセンスと加工内容を引き継ぐ。
