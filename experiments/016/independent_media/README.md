# 016　独立検証の候補となる公開映像

**撮影者の異なる9グループから11本を取得し、86,237フレームをCPUで読み出した。** [写真一覧](gallery.html)から各映像の3〜4時点のPNGと配布動画を開ける。実写を収めた約51分26秒の公開ファイルをそのまま保存し、短時間の点検用に36枚を抜き出した。保存した映像は634,857,105バイト、PNGは31,520,093バイト。探索で採用しなかった候補、資料、縮小見本を含むローカルフォルダの合計も約790 MB。

全て `independent_candidates` として開発用の記録から分離した。撮影場所・個体の独立性、各画像の正解、連続性や移動の有無は未確定。**現物の収納台帳、人手による正解付け、独立審査はない。** ここでの観察は映像を選ぶためにAIが抜き出し画像で確認した範囲で、モデルの出力を見て選んだものではない。人が撮り直す試験のT0・T1・T2に相当する3回の撮影が揃ったとは扱わない。

## どの時点で何を点検できるか

時刻は各ファイルの先頭映像フレームを0とする秒数の目安。長い元動画では指定時刻の前後も確認する。同一グループの動画はすべて同じ分割で扱う。1つの動画のシーン切替、同じ箱の別角度や別撮り、同じ書店の複数の棚を別の場所に数えない。

| ID | 注目する秒数 | 点検できる内容と限界 |
|---|---|---|
| h01 | 61.8、252.1、394.9 | 電子機器倉庫。引き出し、通路、棚上の機器を異なる角度から見る。暗さと手ぶれがあり、番地・全容器の内容は追えない。 |
| h02 | 1.6、7.9、13 | 4Kの洋書の背表紙。似た装丁のローマ数字と左右の並びに注目。被写界深度が浅く、本棚全体・全書名は見えない。 |
| h03 | 134、196、227 | 書店内。壁の多段棚、表紙、ガラス棚、平積みと下段の本。前半は人物と机、後半には別の展示もある。同じ本の追跡は未確認。 |
| h04 | 4.8、20.8、36.8 | 卓上で文字のある箱からケースと機器が現れる。後半には機器の画面内に映像が出るため、画面内の像を物品として重ねて数えないか点検できる。 |
| h05 | 69、92、108 | 製品名のある白い箱、ケーブル類、本体を取り出す手。箱のそばの付属品まで同じ箱から出たとは決めない。 |
| h06 | 2.2、9.4、16.6 | 外装から茶色い内箱を出す場面。製品名、外箱と内箱の区別に有用。内箱の中身の全数は確定できない。 |
| h07 | 70、124、178 | 大きな梱包箱、透明袋、紙と小物。前後にカットや字幕が含まれ、袋の中の全品を追えるとは限らない。 |
| h08 | 81.6、144.5、207.3 | 卓上の白い箱、似たノートPC、付属品。画面外へ出た個体の同一性は保留。 |
| h09 | 41、77、94.6、130.3 | 印字した段ボールの開封と内側の梱包。箱が変形したり、手で一部が隠れる。 |
| h10 | 2.2、9.7、32.1、54.5 | 段ボール、黒いディスクケース、ページのポケット、複数の盤面。見えていないページやケース全体の枚数は推測しない。 |
| h11 | 3.2、14、57.3、68.1 | 収納台の再生機、トレー、手に移るディスク。h09〜h11は同じ公開記録の3ファイル。撮影間の空白があり、同じディスクを連続して追えたとは扱わない。 |

### 初期計画との対応

[計画](../PLAN.md)の8種類×各3場面、各場面3時点という条件を全て確認できた場面は現時点で0。下の候補は複数行に重なり、合算しない。新しい場所の数も9と断定できない。

| 種類 | 参考になる入力 | なお必要な記録 |
|---|---|---|
| 棚 | h01、h03 | 区画と奥行きの正解、同一配置の再撮影 |
| 多数の物が入った箱 | h07、h10 | 20〜50点の全品、層を順に開ける前後 |
| 部屋 | h01、h03、h07の一部 | 同じ部屋の反対視点、家具を基準にした場所 |
| 雑多な机 | h04、h05、h08 | 物が重なる机、机上とトレー内の対照 |
| 本棚 | h02、h03 | 和書、複数の段を網羅した書誌と順序、移動後の照合 |
| 倉庫 | h01 | 番地、似たコンテナ6個以上の外観・内容、容器移動 |
| 箱ごとの内容 | h05、h06、h07、h09 | 同型の箱4〜8個の比較と空箱対照 |
| 多段の入れ子 | h04、h06、h09〜h11 | 容器間の関係の現物確認、外箱移動前後の連続撮影 |

## 出典と利用条件

Internet Archive の各アイテムの `creator`、`licenseurl` とファイル情報を2026年12月15日 JSTに確認した。表の作品名から出典ページへ、[出典一覧](attribution.jsonl)の `metadata_url` から配布メタデータへ移動できる。配布者の権利表示を記録しており、第三者の権利や人物の同意の有無は確認していない。人名・顔・配送先・個人識別用の情報は検索や正解の対象にしない。

| ID | 出典 | 作者・提供者 | 表示された条件 |
|---|---|---|---|
| h01 | [Warehouse of Old Electronics Equipment](https://archive.org/details/QuickWalkThroughAnOldWarehousePackedWithElectronicEquipment) | Patrick Jankowiak | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| h02 | [Old Books on a Bookshelf](https://archive.org/details/mariojrmatosoldbooksfreestockfootage) | Mário J.R. Matos | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| h03 | [Domy Books Austin Tour, with Sarah](https://archive.org/details/Cote-DomyBooksAustinTourWithSarah357) | Michael Coté | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| h04 | [recursive unboxing](https://archive.org/details/2013-05-recursive_unboxing) | fcrdam | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| h05 | [Pipo T9 Talk Quick Unboxing](https://archive.org/details/PipoT9TalkQuickUnboxing) | Ryo | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| h06 | [Corsair TX750 PSU Unboxing Video](https://archive.org/details/corsair-tx-750-psu-unboxing-video) | The Jeremy Kellerman Advice Hour | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| h07 | [Samsung Digital Home Entertainment System HT-D455](https://archive.org/details/JuusonTurhaVideoDiary-Unboxing-SamsungDigitalHomeEntertainmentSystem) | Paussinappula Foundation | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| h08 | [MacBook Pro 2021 Unboxing](https://archive.org/details/mac-book-pro-2021-unboxing) | Chris Mytton | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| h09〜h11 | [DVD-RAM unboxing](https://archive.org/details/DVD-RAM-unboxing) | Golha | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |

映像の配布ファイルは無変更。Internet Archiveで変換された配布版を使った場合は元のファイル名を `derivative_of` に記録した。抜き出しは音声を使わず、元解像度のフレームをRGBのPNGとして保存した。各画像にも対応する元作品の表示・条件を引き継ぐ。公開用の映像編集や外部への再配布はこの作業に含めていない。

### 探索で外したもの

- [Microfilm Warehouse Shoot](https://archive.org/details/MicrofilmWarehouseJanuary2019) は建物外観、[Bookstore Categories in a Public Library](https://archive.org/details/DeWittCommunityLibraryBookstoreCategoriesinaPublicLibrary) はPC画面が中心で、ラックや書棚の記録には選ばなかった。DVD-RAMの他の動画では配送ラベルの近景や操作パネル中心のものを除外した。
- [Wikimedia Commonsの開封映像](https://commons.wikimedia.org/wiki/Category:Unboxing_videos)も調べたが、配布側の取得制限で採用を見送った。採用外のメディアは入力一覧に含めていない。

## 入力・再現・重複点検

- [sources.json](sources.json) は全11動画、[sample_sources.json](sample_sources.json) は同じ動画の36枚を撮影順で参照する。どちらも [frames.py](../frames.py) で読める。**両者を連結して二重に数えない。** [sample_frames.jsonl](sample_frames.jsonl) は点検用の抜き出しに対して生成した。全動画に対するフレーム選択法の成績には使わない。
- [acquire.py](acquire.py) は配布SHA-1、取得ファイルSHA-256、バイト数、動画全フレームの再生時刻順を照合する。指定時刻以降で最初のフレームを抽出し、実際の相対時刻、元のPTS、時間単位、0始まりのフレーム番号を記録する。時刻の基準は動画別で、他の動画との共通時計を作らない。
- [検査結果](verification.json) に開発側のTUM 6本、EgoViz 8本、公開写真38枚の参照一覧のハッシュを保存。採用した映像ファイル同士と開発ファイルのSHA-256一致は0件。36枚のRGBを相互に、また開発側の16,900フレームと照合して完全一致は0件。全動画の全画素比較、圧縮・切り抜きの近似一致、同じ場所の別視点の排除までは行っていない。

ローカルの動画とPNGは `.local/data/independent016/` にある。リポジトリ直下で、保存済みの出力を変更せず再検証するには以下を使う。PyAVは016の既存環境を参照する。初回の再取得では `--check` を外し、配布版のハッシュが変わった場合は固定資料に混ぜない。

```powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/independent_media/acquire.py --check
```
