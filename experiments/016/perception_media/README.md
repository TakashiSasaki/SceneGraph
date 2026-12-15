# ペンを箱に入れるとき、取り出したとき、入れるふりをしたとき

[動画と時刻を開く](gallery.html) ｜ [出典と利用条件](CREDITS.md)

[Perception Test](https://github.com/google-deepmind/perception_test)から、入れ物を扱う25本を選び、合計17,540コマを復号した。公開の動作区間に対し、30コマ間隔では対象の78動作のうち76動作、15コマ間隔では78動作全てに少なくとも1枚が残る。**ペンを箱に入れた2回は、30コマごとにしか見なければ動作中の画像を全て飛ばす。** これは抽出した画像が動作時間に含まれるかの検証である。物体が見えるか、何をしたかが分かるかは[検出試験](../perception_eval/PLAN.md)と[時系列の動作試験](../perception_eval/ACTIONS.md)で別に測る。

## データと出典

Copyright 2022 DeepMind Technologies Limited. [配布元とライセンス表示](https://github.com/google-deepmind/perception_test/blob/main/README.md#license-and-disclaimer) ・ [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ・ [データセットの論文](https://arxiv.org/abs/2305.13786)。[動画ZIP](https://storage.googleapis.com/dm-perception-test/zip_data/train_videos.zip)から対象のMP4だけをバイト範囲指定で取得し、圧縮情報、CRC、SHA-256を[動画別に記録](fetch_receipt.json)した。合計291,613,132バイト。[訓練分割の注釈](https://storage.googleapis.com/dm-perception-test/zip_data/train_annotations.zip)と配布説明のファイルハッシュは[選定記録](sampling.json)にある。著作権表示・作者・出典・加工内容を引き継いで利用する。

- [選定](pick.py)は2,184本から、カップゲームを除き、二者の動作で本をかばんから取り出すか入れるふりをした全17本を選ぶ。本と箱、ボトルと箱、ペンと箱、かばん同士について、同じ映像を再使用せず、投入動作が多い上位2本ずつを追加。同数なら動画IDと固定文字列のハッシュを使う。映像の選定では正解ラベルを利用した。撮影場所やモデルの学習データとの重複は未確認。今回の実験に対する第三者の採点はない。
- [変換](decode.py)は音声を使わず、先頭フレームを0として表示順に復号し、15コマ間隔と末尾を原寸JPEGに変換。時刻は各動画内の相対値。**25収録の中の1,204枚**で、静止画の独立枚数には加算しない。[全時刻に対する検証記録](reproduction.json)に原ファイル、抽出したコマのRGB、PTSと時間単位を記録。検出用は30コマ間隔と末尾の620枚、動作用は2行4列に縮小した連続8枚で204区間。動作用の区切りは90コマごとで、同じコマを前後の文脈として再使用する。
- 新25本同士でファイル完全一致なし。対象20台帳の471ファイルの記録と比較し、新MP4の同一ハッシュなし。旧17,289種類のRGBハッシュと新1,204枚との重複0、新抽出間の完全一致も0。再圧縮、編集、再撮影の検出には使えない。
- [フレーム番号と時刻の対応](alignment.json)を公開の全9,007枠、関連する3種類の動作の268端点について確認。公開のマイクロ秒表示と元動画のPTSの差は最大507、366マイクロ秒。**video_2629だけは公開400コマ、MP4の格納数と実復号はともに399コマ**。最後の物体枠は390番、時刻差は最大12マイクロ秒。欠けた399番の画像は作らず、実最後の398番を採用した。[唯一の例外](frame_exceptions.json)が変わった場合は再検証を求める。
- 公式の parent_objects は動作の参加者。容器に残った全個体、動作後の継続的な収納先を保証するものではない。動作の番号38、46、53をそれぞれ「入れるふり」「入れる」「取り出す」として使う。映像をまたぐ時刻や実物の移動は仮定しない。

## 再現

既存のローカル環境では取得物を上書きせず、以下で照合する。fetch の検査は配布元の ZIP 索引と照合するためネット接続を使う。映像本体は `.local/data/perception016/videos` にある。原画・フレームごとのPTS・注釈の抜粋はこのディレクトリ内の `.local/`。初回再取得時は pick、decode、alignment に `--save` を足し、fetch から `--check` を外す。同じバイト列か確認できない場合は凍結済み結果に混ぜない。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/perception_media'
& $p -B "$d/pick.py"
& $p -B "$d/fetch.py" --check
& $p -B "$d/decode.py"
& $p -B "$d/alignment.py"
~~~
