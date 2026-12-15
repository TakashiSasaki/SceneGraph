# 016 本棚・巻号・ケースの文字検索

[正解枠と24問の一覧](gallery.html) はこの作業コピーで開く。撮影者8人の静止画8枚を追加した。[既存の単独写真38枚](../public_media/README.md) と分離し、開発用の追加探索として扱う。巻号の隣り合う背、似た書名やシリーズ、二段棚、CDやDVD等のケースを含む。表紙を並べた写真や積み重ねもあり、全てが本棚の全景ではない。

**公開注釈が裏付けるのは文字列と画面内の位置まで。** 表紙、巻、ケースを丸ごと囲む物品枠ではない。撮影場所の網羅性、複本のID、時刻、移動、現在の所在、上下段を含む収納経路の正解はない。日本語の設問とどの注釈を尋ねるかは画像と公開注釈を見てAIが設定した。現地の台帳や独立した人の審査はない。同じ写真内に複数の設問があるため、24の独立した試行として扱わない。

## 追加した写真と出典

各行は [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) の写真。Open Images train の作者・URL・利用条件と各Flickrページの公開ライセンス表示が一致することを2026年12月15日に調べた。元のタイトル・作者ページ・取得先・確認日を [credits.jsonl](credits.jsonl)、配布物と参照ページのハッシュを [lock.json](lock.json) に記録した。Flickr原寸ファイルの代わりに配布元が公開するCVDFのJPEGを使用。写真はローカルのみに保存し、一覧では画像に別レイヤーで枠を重ねた。

| 設問 | 撮影者と原本ページ | 見分けるもの |
|---|---|---|
| 01～03 | [Jin](https://www.flickr.com/photos/jinthai/3330298992) | 同じ装丁の百科事典の4・5・6巻 |
| 04～06 | [Ron Bailey](https://www.flickr.com/photos/rjbailey/20739245095) | 密集したコミックの黒い背にある1・2巻と白い背の書名 |
| 07～08 | [Robert](https://www.flickr.com/photos/jemimus/6855179480) | 同一著者の黒い装丁の異なる書名 |
| 09～10 | [Gwydion M. Williams](https://www.flickr.com/photos/45909111@N00/2999484412) | 正面を向いたポーランド語のシリーズの副題 |
| 11～13 | [Anne-Lise Heinrichs](https://www.flickr.com/photos/snigl3t/5838452699) | 著者と書体が共通する表紙と別の表紙にある広告文 |
| 14～18 | [liz west](https://www.flickr.com/photos/calliope/2312914003) | 上段の録音図書、下段の活字本、末尾が共通する書名 |
| 19～21 | [Tim Douglas](https://www.flickr.com/photos/octavaria/6257130462) | 積んだ映像やゲームのケースの名称と番号 |
| 22～24 | [opethpainter](https://www.flickr.com/photos/opethpainter/4140105081) | 横一列のCDの薄い背の文字 |

- [Open Images 取得手順](https://storage.googleapis.com/openimages/web/download_v7.html) と [表示・利用条件](https://storage.googleapis.com/openimages/web/factsfigures_v4.html)。画像台帳は Google LLC の [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。以前の実験015の既存IDと選定候補、および016の公開静止画に対しID・ファイルのSHA-256を照合し、016の公開静止画は原本ページも比較した。動画との類似画像や同一撮影場所の網羅的な照合は行っていない。
- [TextOCR v0.1 validation](https://textvqa.org/textocr/dataset/) の語と輪郭・外接矩形を8枚分だけ [words.jsonl](words.jsonl) に抽出した。A. Singh ほか、Facebook AI Research、[論文](https://arxiv.org/abs/2105.05486)、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。判読不能を示す単独のピリオド311件を含む。878件全てで輪郭から計算した外接矩形が配布値の x、y、幅、高さに一致した。座標は画像左上が原点。[24問の正解](truth.jsonl) は0～1の左右・上下端と元のピクセル輪郭、参照用の語IDを持つ。
- [TextVQA v0.5.1 validation](https://textvqa.org/dataset/) の画像ID、元画像URL、寸法、質問IDも照合した。A. Singh ほか、[論文](https://textvqa.org/assets/paper/TextVQA.pdf)、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。公開質問を候補探しに使った。公開回答は推論・採点に渡さなかった。
- 他候補では [Library Dataset](https://github.com/llabres/library-dataset) はGitHubのソフトウェア用MITライセンスが別配布の写真一式に及ぶことを確認できず、[Open Shelves](https://github.com/capjamesg/open-shelves) は非商用・継承の制限があるため採用しなかった。

## CPUでの予備試験

[日本語24問](questions.tsv) は写真8枚を共通の検索範囲とする。各問で「」内の1語を明示した。[実行コード](rank.py) はこの語だけを検索し、周囲の日本語、色、前後の語、隣接関係を使わない。日本語の文章理解の評価とは分けて読む。

Tesseract 5.5.4 の jpn+eng、SPARSE_TEXT を使用。[既存OCR](../ocr.py) の設定と逆回転を利用し、全画面で抽出した結果を画面の元の向きに戻した。NFKC、英字の大小、両端の英数字以外を正規化して完全一致のみで検索。信頼度順、同点は写真ID・設定順・出力順。同一写真で先に採用した同じ語とのIoUが0.5以上なら後の候補を落とした。正解、撮影者、タイトル、公開質問や回答は順位付けに使わず、[96件の順位](ranks.jsonl) を [固定](frozen.json) した後に [採点](score.py) した。

| OCR入力 | 567語の位置一致 | 位置と語が一致 | 24問で候補あり | 先頭の写真が一致 | 先頭の語位置が一致 | 上位3件内で語位置が一致 |
|---|---:|---:|---:|---:|---:|---:|
| 元の向き・原寸 | 33 | 11 | 4 | 1 | 0 | 0 |
| 元の向き・2倍 | 39 | 16 | 6 | 1 | 0 | 0 |
| 2倍で元の向きと左右90度 | 104 | 60 | 10 | 5 | 3 | 3 |
| 上記に原寸も追加 | 119 | 68 | 10 | 5 | 3 | 3 |

[集計](summary.json) の567語は単独のピリオドを除いた写真全体の注釈で、表紙や書名以外の文字も含む。原寸・回転ごとのOCR結果をそれぞれ候補とし、位置だけの照合と文字一致を要求した照合で別々に一対一の最大対応数を求めた。重なりは外接矩形のIoU 0.5以上で、丸め誤差として10のマイナス12乗まで許容。候補数も211件から2,109件へ増えた。誤読を含む全出力の適合率や同じ計算量での比較には使えない。

[設問別の結果](scores.jsonl) は先頭の写真と、質問で指定した個別の公開注釈への一致を区別した。4条件統合で位置まで合ったのは下段の MEMORY、SURVIVOR とCDの AMORPHIS の3件。全て左90度で読み取った。残りは14問で候補なし、2問で別写真のみ、5問は該当写真に候補があっても閾値未満だった。

[問別の失敗内訳](diagnosis.tsv) では、未回収21問中18問で位置が合うOCR枠がなく、3問で位置が合っても読みが違った。巻号5問は全て未回収で、q05 のコミック第2巻は同じ写真に数字の2を返したが、最も重なる枠もIoU 0.454だった。q04・05・11・14・19の5問は公開転写にも同じ語が複数ある。単語が完全に読めた場合にも、別の本の紹介文や別作品の数字を拾う可能性が残る。次は背ごとに切り出して向きをそろえ、巻号と直前の語、著者と書名を同じ背の中で照合する対照を置く。

## 再現

C:\SceneGraph の既存環境と [OCRの重み](../ocr_assets.json) を使う。--fetch は未取得の台帳・注釈・写真だけを .local/data/books016 に取得する。大半は写真8枚を選び出す画像台帳約638 MB。通常の検証は --fetch を外せばオフラインで行える。Flickr側の現時点の公開表示を再確認する場合だけ prepare.py に --pages を付ける。撮影者ページにログインが必要な場合は使用を中止する。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/books_media'
& $p -B "$d/prepare.py" --fetch
& $p -B "$d/rank.py"
& $p -B "$d/score.py"
& $p -B "$d/diagnose.py"
& $p -B "$d/gallery.py"
& $p -B "$d/test_books.py" -v
~~~

保存済みのOCRから順位を検証するだけなら rank.py に --cached を付ける。既存結果を保護するため、--save は足りない出力のみ作成し、異なる場合は失敗する。標本作成後のCPU再実行でOCR全件と順位・採点の一致を確認した。
