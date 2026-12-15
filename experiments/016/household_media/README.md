# 実験016　YCB-Videoの実写と物体マスク

日用品を異なる角度から撮った実写3場面、各8枚、計24枚を開発用に抽出した。RGBとは独立に、公開されている個体の姿勢、物体全体の投影、可視部分を照合できる。物品が同じ位置にある状態で視点を変える試験に使う。収納先の親子関係や箱を開閉する動きには正解がない。

[点検ページでトマトスープ缶の例を開く](../../../.local/data/household016/inspection.html#y050:00000653/y050-o04)　｜　[RGB入力](inputs.jsonl)　｜　[照合用注釈](truth.jsonl)　｜　[集計](summary.json)

## 何が測れたか

| 場面 | 抽出した連続2コマの先頭番号 | 個体と例 |
|---|---|---|
| y049 | 300、900、1249、2101 | 砂糖の箱、ツナ缶、肉の缶、ボウル。[1249番](../../../.local/data/household016/inspection.html#y049:00001249/y049-o09)では肉の缶が3,210 / 9,942画素 |
| y050 | 240、653、1198、1677 | クラッカーの箱、スープ缶、マスタード瓶、バナナ、電動ドリル。[653番](../../../.local/data/household016/inspection.html#y050:00000653/y050-o04)ではスープ缶の可視部分が731 / 9,696画素。左右に断片が残り、外接矩形には手前の黄色い瓶が大きく入る |
| y059 | 233、698、1164、1425 | クラッカーの箱、スープ缶、ツナ缶、肉の缶、電動ドリル、マーカー。[1425番](../../../.local/data/household016/inspection.html#y059:00001425/y059-o02)ではクラッカーの箱の投影42,505画素が画面外。公開可視率は21.48%、画面内の投影を分母にすると56.18% |

- **24枚、延べ120件の物体、2種類で240枚のマスク。** 場面内の個体IDは計15個で、場面をまたいで重複する物体モデルをまとめると10種。大分類は7種。複数場面に現れる同じモデルが物理的に同じ品物かは決めていない。
- 画面内の投影画素を分母にした可視率が50%未満の物体は6件、10%未満はそのうち2件。画面の端で切れている物体は4件。完全に隠れて可視0画素の例は選択した24枚にも、調べた12動画の公開注釈にもなかった。
- 全24枚で複数の可視マスクが一部重なった。重なりのある画像内座標の数は延べ63,728画素。単一のID画像にまとめると一方の画素を上書きするため、個体別の2値マスクを維持する。
- この注釈は評価対象の検出器やVLMの出力を使っていない。[原論文の第4節](https://arxiv.org/pdf/1711.00199#page=5)では、初期姿勢の人手指定、深度での追跡と最適化、カメラの同期などによる誤差が説明されている。マスク上の1画素や微小な断片だけでは、品名や印字を人が識別できたとは結論できない。机やキーボードなど注釈対象外の物も写るため、全未対応予測を誤検出とは扱えない。

## 原典・権利と取得条件

2026年12月15日 JST に確認。原典は Yu Xiang、Tanner Schmidt、Venkatraman Narayanan、Dieter Fox の [PoseCNN と YCB-Video](https://rse-lab.cs.washington.edu/projects/posecnn/)、[論文](https://arxiv.org/abs/1711.00199)。[著者の配布案内](https://github.com/yuxng/YCB_Video_toolbox/tree/d08b645d406b93a988087fea42a5f6ac7330933c) はデータセットを MIT License と明記し、[著者のライセンス](https://github.com/yuxng/YCB_Video_toolbox/blob/d08b645d406b93a988087fea42a5f6ac7330933c/LICENSE) は Copyright (c) 2017 Yu Xiang を掲げる。

[BOPのデータセット一覧](https://bop.felk.cvut.cz/datasets/#YCB-V)、[BOP公式配布](https://huggingface.co/datasets/bop-benchmark/ycbv/tree/5c2c4aa229800355648cd268040aa814f8dc94f0)、その `ycbv_base.zip` 内の `dataset_info.md` もMIT表記。後者は Copyright (c) 2017 Robotics and State Estimation Lab at The University of Washington を掲げる。両方の[著作権・許諾・免責の全文](YCB_LICENSE.txt)を資料と原画像の保存先に付けた。コピーや相当部分を共有する際もこの表示を保持する。

[HOPE-Videoの原配布元](https://github.com/swtyree/hope-dataset)は CC BY-NC-SA 4.0 と記載し、[BOPのHOPE配布](https://huggingface.co/datasets/bop-benchmark/hope)は CC BY-SA 4.0 と記載する。版と収録範囲が異なるため、BOP側の表記を原動画に適用せず、今回はHOPE素材を使用しなかった。

## 抽出方法と制約

1. 登録・ログイン・追加規約への同意操作なしでBOP公式配布にアクセスした。`ycbv_test_all.zip` は14,969,383,039バイト。HTTP Rangeによる分割取得で中央ディレクトリ、公開メタデータと選択ファイルを含む50区間、計52,069,970バイトを保存した。全ZIPは取得していない。範囲にはファイル境界に隣接するデータが含まれる。小さなベースZIPと権利資料は別途保存した。
2. [選択表](selection.json)はBOPの公開テスト12場面20,738コマの注釈を集計した。食品箱と缶が両方ある場面のうち、物体の最小 `visib_fract` が小さい順に3場面を選んだ。1動画をコマ数で4等分し、最小値を含む区間ではそのコマから2枚、ほかでは中央から2枚を選んだ。区間末尾に当たる場合は1枚前から取る。画像やモデル出力を見る前に注釈で遮蔽・画面外切れのある例を優先した。研究用の開発資料であり、無作為標本や独立した性能評価には使わない。
3. [BOP形式](https://github.com/thodan/bop_toolkit/blob/master/docs/bop_datasets_format.md)に従い、`scene_gt.json` の配列位置 `gt_id` で画像内の各マスクに対応付けた。各動画で `obj_id` はフレーム内で一意かつ全期間で集合が変わらないことを確認した。場面内の個体識別には動画番号と `obj_id` の組を使う。品名は [著者のクラス一覧](https://github.com/yuxng/YCB_Video_toolbox/blob/d08b645d406b93a988087fea42a5f6ac7330933c/classes.txt) とBOPの対応表を照合し、`category` は [selection.py](selection.py) で大分類にまとめた。
4. [原論文の公称30 fps](https://arxiv.org/pdf/1711.00199#page=5)を使い、先頭の画像番号1を時刻0とし、`(image_id - 1) / 30` 秒から経過時刻を計算した。実測のPTSは付属していない。各組の2枚は連続し、組と組の間は未抽出である。
5. [出典・ハッシュ](provenance.json)に版、URL、取得区間のSHA-256、各ZIPエントリーの位置・CRC32・展開後のSHA-256を記録した。全ZIPのSHA-256は配布目録の値であり、全体を再計算していない。画像は元のPNGをそのままコピーし、RGBとマスクを別のディレクトリに置いた。実データをGit管理しない。

## データを使うとき

画像認識側は `inputs.jsonl` の `path` をリポジトリ直下から解決してRGBだけを渡す。対応する `truth.jsonl` には原名、姿勢、カメラ、正規化した可視矩形 `bbox`、可視マスク `mask`、画面内の全投影 `full_mask`、各ファイルのハッシュを保存した。台帳の `id` で突き合わせる。点検ページと正解は入力側に渡さない。

可視矩形 `rect` はマスクを集計した画素単位の左上・右下の順で、右端と下端を含まない。今回のBOPの `bbox_visib` は幅と高さが実際の画素数より各1小さいことを全120件で確認し、原値も `bop_info` に残した。`pixels / all_pixels` を画面内の `fraction` として保存し、公開注釈で画面外も含む `bop_pixels_all` と `bop_fraction` を併記した。`in_frame_difference` は2つのマスクの差であり、隠した物の正体や接触関係は示さない。

## 再現

リポジトリ直下で実行する。`prepare.py` は不足する公開ファイルだけを取得し、異なる出力があれば上書きせず停止する。再取得時は、取得済みの記録と区間・ファイルのハッシュも一致する必要がある。

```powershell
$py = ".local/sgg-env/Scripts/python.exe"
$dir = "experiments/016/household_media"
& $py -B "$dir/prepare.py"
& $py -B "$dir/inspect_media.py"
& $py -B "$dir/prepare.py" --check
& $py -B "$dir/inspect_media.py" --check
& $py -B "$dir/test_media.py" --check-pixels -v
```

`--check` は通信も書き込みもせず、保存済み資料から照合する。既存7台帳の2,624行とファイルハッシュの重複は0件。同じ640×480画素の1,185件はRGBに展開して比較し、同一の配列はなかった。残る1,439件は画像サイズが異なる。切り出し・拡縮された類似画像や一般の事前学習データとの重複までは判定していない。6件のテストを実施し、点検ページで全120件の選択と矩形表示も確認した。
