# Perception Test 動画・コマの出典

[ローカル閲覧ページ](gallery.html)で25動画と保存済みコマを確認できます。動画と静止画の本体はGit管理外です。このページは開発・照合用であり、モデルの予測は掲載していません。

## 権利と配布元

- データセット名：[Perception Test: A Diagnostic Benchmark for Multimodal Video Models](https://github.com/google-deepmind/perception_test)。
- 権利表示：Copyright 2022 DeepMind Technologies Limited。
- 動画と注釈は公式の説明に従い [Creative Commons Attribution 4.0 International（CC BY 4.0）](https://creativecommons.org/licenses/by/4.0/) の下で利用します。再利用の際は出典・権利表示・ライセンスへのリンクと加工内容を引き継いでください。公式リポジトリのソフトウェアのApache 2.0とは別です。
- 出典は公式 [train動画ZIP](https://storage.googleapis.com/dm-perception-test/zip_data/train_videos.zip) と [train注釈ZIP](https://storage.googleapis.com/dm-perception-test/zip_data/train_annotations.zip) です。選択した25件の動画だけをZIPの該当バイト範囲から取得しました。動画ごとのZIP内パスとSHA-256は fetch_receipt.json を参照してください。
- 個別動画の撮影者名・出演者名は、この素材のメタデータからは確認できていません。映像の人物が誰かは推測していません。
- 表題は閲覧用に選定条件を日本語で付けたもので、公式が個別の作品タイトルとして付けた名称ではありません。video_… は公式IDです。

公開動画を抽出してMP4としてローカル保存し、そこから一定間隔のフレームを抽出してJPEG（品質95、subsampling 0）へ変換しました。画像は inputs.jsonl に記録されたものだけです。動画・JPEGへの抽出と変換が加工内容です。掲載される動作名・時刻は公式注釈から引用していますが、注釈で動作に参加する物体の並びは、親子関係や確定した収納状態を示すものではありません。ラベル自体の独立した人手審査は行っていません。

## 動画一覧

| 閲覧用タイトル | 動画ID |
|---|---|
| 本・バッグの動作 | [video_10068](gallery.html#video_10068) |
| 本・バッグの動作 | [video_10112](gallery.html#video_10112) |
| 本・バッグの動作 | [video_106](gallery.html#video_106) |
| 本・バッグの動作 | [video_11085](gallery.html#video_11085) |
| 本・バッグの動作 | [video_11304](gallery.html#video_11304) |
| バッグ同士の動作 | [video_120](gallery.html#video_120) |
| 本・バッグの動作 | [video_2262](gallery.html#video_2262) |
| 本・バッグの動作 | [video_2558](gallery.html#video_2558) |
| 本・バッグの動作 | [video_2629](gallery.html#video_2629) |
| 本・バッグの動作 | [video_3667](gallery.html#video_3667) |
| ペン・箱の動作 | [video_3680](gallery.html#video_3680) |
| ボトル・箱の動作 | [video_3741](gallery.html#video_3741) |
| 本・バッグの動作 | [video_4207](gallery.html#video_4207) |
| 本・バッグの動作 | [video_5418](gallery.html#video_5418) |
| バッグ同士の動作 | [video_5532](gallery.html#video_5532) |
| 本・バッグの動作 | [video_6583](gallery.html#video_6583) |
| 本・バッグの動作 | [video_6782](gallery.html#video_6782) |
| 本・バッグの動作 | [video_7290](gallery.html#video_7290) |
| 本・箱の動作 | [video_7356](gallery.html#video_7356) |
| 本・バッグの動作 | [video_930](gallery.html#video_930) |
| 本・バッグの動作 | [video_9367](gallery.html#video_9367) |
| 本・箱の動作 | [video_9684](gallery.html#video_9684) |
| ボトル・箱の動作 | [video_9690](gallery.html#video_9690) |
| 本・バッグの動作 | [video_9785](gallery.html#video_9785) |
| ペン・箱の動作 | [video_9872](gallery.html#video_9872) |

原本、注釈の選定、フレーム数・時刻・SHA-256は sampling.json、selected_ids.txt、inputs.jsonl、reproduction.json にあります。ページはリポジトリ直下から gallery.py をPythonで実行して再生成でき、--check で入力との一致を検証できます。
