# Open Images 収納用品・第2セット

2026年12月15日19:05〜19:07 JSTに、Open Images V6 validationから**60枚**を取得した。前の [56枚](../../objects_media/README.md)とは別の写真を使い、同じ10種類・選定ルールで後続の開発比較をする。画像は .local/images/ のGit管理外に保存した。これは同じ公開データセットのvalidationからの探索用追加であり、新しい場所の代表性やモデル学習データとの非重複、独立した人手審査を保証しない。

## 選定条件と結果

対象語は box、bottle、book、shelf、bookcase、drawer、table、chair、desk、suitcase。各種について公式の同一クラスIDの個別矩形がある画像6枚と、公式画像単位の人手不在がある画像3枚を目標とした。一つの画像に複数種の正例・不在があればそれぞれに加算する。全種で最低数を満たし、不足はなかった。[件数と不足](counts.json)。

| 種類 | 個別矩形がある画像 | 明示不在の画像 |
|---|---:|---:|
| box | 6 | 3 |
| bottle | 6 | 3 |
| book | 6 | 3 |
| shelf | 8 | 3 |
| bookcase | 6 | 3 |
| drawer | 6 | 3 |
| table | 10 | 12 |
| chair | 6 | 3 |
| desk | 6 | 4 |
| suitcase | 6 | 3 |

60枚の対象10種類の600組のうち、公式の個別矩形または画像単位正ラベルで存在72組、人手不在40組、未確認488組。矩形は延べ180個。未確認を不在としない。bboxは公式の同一クラスIDについて IsGroupOf・IsDepiction・IsInside を除いた個別矩形で、座標は元画像に対する [xmin,ymin,xmax,ymax]、遮蔽は公式フラグ。公式の人手注釈を引き継いだもので、この作業で独立した人が画像を採点したという意味ではない。クラス階層や同義語は展開していない。

## 候補順と除外

[事前固定した候補](candidate_order.json)は、前回の objects016-v1: と画像IDの連結から求めたSHA-256の順序、前回の希少クラス順をそのまま使用。前回の採用56枚・不採用記録、実験015の画像・選定済みや不採用を含むデータセット記録、001・003、016の公開画像等の入力・出典台帳に記録されたIDとSHA-256を収集して先に除外した。媒体台帳以外の予測・採点表は選定に使わない。過去の媒体に記録された330の16桁IDを候補から除外し、対象台帳と元CSVのSHA-256も固定した。以前に登場したIDや同一JPEGのSHAを除く方法であり、別圧縮の同一画素・同一撮影場所や類似場面までは網羅的に除外できない。

実取得前の残り候補は最も少ないsuitcaseで個別矩形12、不在15。これは取得・権利確認・SHA照合前の数である。前回と同じ順に希少群から正例6・不在3に到達するまで処理し、同一画像を複数回取得しない。[採用と選定時の理由](selection.jsonl)、[試行した不採用候補](exclusions.jsonl)。不採用の内訳は404が14件、403が1件、すでに他クラスで選択済みが6件。該当時点で確認できないライセンスや作者、以前の画像と同じSHAの写真は採用しない。

## 出典・ライセンス

画像の配布メタデータは[Open Images V6](https://storage.googleapis.com/openimages/web/download_v6.html)、画像本体は[CVDF配布](https://github.com/cvdfoundation/open-images-dataset)のvalidation JPEG。各写真について、データセットに記録された作者・題名・原画像URL・写真ページ・配布時CC BY 2.0と、Flickrの個別ページのJSON-LDに表示された現行CC BY 2.0・作者・確認時刻を[出典台帳](credits.jsonl)に保存した。各写真は作者に帰属する。利用・再配布の際は該当行の作者、写真ページ、[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)を表示する。

Open Imagesは画像ごとのライセンスを保証しておらず、[公式も個別確認を求めている](https://github.com/openimages/dataset/blob/main/READMEV1.md)。今後再利用する際は最新の個別ページを再確認する。公式注釈は画像本体と別の[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)で提供される。

## 再照合

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/objects_replica/media'
& $p -B -X utf8 "$d/verify.py"
& $p -B -X utf8 "$d/test_media.py" -v
~~~

60枚のJPEG・寸法・SHA、公式CSV由来の対象全矩形・状態、事前候補順に対する採用と不採用、旧媒体台帳のハッシュ、作者・ライセンス記録をCPUで照合する。結果は60枚・180矩形、テスト3件成功。prepare.py と collect.py は選定時の記録であり、ネットワークとライセンスの変化により再取得結果は変わり得る。既存の凍結ファイルに異なる内容を上書きしない。
