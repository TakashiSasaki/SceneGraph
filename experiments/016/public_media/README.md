# 016　収納と所在確認に使う公開写真

[写真一覧](gallery.html)から画像をクリックすると取得時の解像度で開く。[作者・配布条件](ATTRIBUTION.md)と[取得先とハッシュ](assets.jsonl)を写真ごとに記録した。JPEGは `.local/data/scene016/` 内にあり、[入力一覧](still_sources.json)からの相対パスで参照できる。

**38枚をすべて開発用の単独静止画とする。** 1枚を1つの独立した入力にし、各画像の相対時刻0は処理上の基準点とした。撮影順、時系列での移動、同じ物の再登場は評価しない。[016全体](../PLAN.md)の撮影回、連続映像、独立評価24場面には数えない。正解の収納台帳や人手による個体同定は付いていない。

- [Open Images V6](https://storage.googleapis.com/openimages/web/download_v6.html) のvalidationから、公式のクラス一覧・枠と題名で候補を抽出した。Bookcase、Shelf、Box、Drawer、Desk、Computer keyboard、Closet、Cupboard で枠数の多い順に重複を避け各7枚、倉庫・収納箱等の題名から3枚を追加。59枚を見比べて31枚を選んだ。CC BY、作者、写真ページは公式の画像情報CSVで確認した。[CVDF](https://github.com/cvdfoundation/open-images-dataset)配布のJPEGを変更せず使用した。
- [Wikimedia Commons](https://commons.wikimedia.org/)から倉庫、日本語の本棚、パーツ箱、ビーズ、端子、カトラリーを7枚。APIの画像情報で作者、利用条件、元版を確認した。ビーズは原本、それ以外は配布元の1280pxサムネイル。再取得は原本のSHA-1と区別し、実際のJPEGのSHA-256を照合する。Commonsの一部動画は取得制限があり、時系列データとして採用していない。
- 旧実験の画像と候補、015の採用外を含む候補画像とのID・SHA-256重複を除外。独立した撮影場所が38か所あるとは仮定しない。検索用の索引作成には題名、選定メモ、作者を入力しない。

## 先に確認できる例

| 写真ID | 試せること |
|---|---|
| wm72563072 | 青い部品箱の列を区別し、番号と内容が同じ箱を指すか |
| wm106783997、wm79893511、wm169630575 | 仕切りを越えて隣の小物を混ぜていないか |
| wm12172994、407f17aef1998eae | 背表紙と表紙での読取の違い、同じシリーズと別巻 |
| wm9436500、wm195963620、cd3101fc619e97c1 | 倉庫のラック・段・パレットと外箱を区別できるか |
| 9afab31afacbba12、eb816b440550f451 | 扉やふたが閉じた収納の中身を断定しないか |

## 再取得・検査

リポジトリ直下で `.local/sgg-env/Scripts/python.exe -B experiments/016/public_media/stills.py` を実行する。未取得分のみをダウンロードし、固定ファイルのバイト列、寸法、重複を再検査する。配布版が変わった場合は固定版へ混ぜない。配布元の待機指定がある場合はその間、取得できない。

[フレーム一覧](still_frames.jsonl)は `frames.py` で生成した。別の出力先で再作成する例を示す。

```powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/frames.py experiments/016/public_media/still_sources.json .local/data/scene016/replay.jsonl
```
