# 開封動画の再生用抜粋

検索結果の静止画と前後の動きを照らし合わせる補助資料。検索用の30枚や順位は変えず、抜粋と作者情報を検索には渡さない。抜粋には該当時点より後の動きも含むため、時刻制限付きの検索でそれ以前の証拠として扱わない。

|元作品と配布ページ|作者|配布条件|抜粋本数|延べコマ数|
|---|---|---|---:|---:|
|[Galaxy Z Fold3: Official Unboxing &#124; Samsung](https://archive.org/details/youtube-JpArpq8yEYY)|Samsung Saudi Arabia|[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)|10|890|
|[Playstation Vita Japanese Launch Day Hardware Unboxing (17th Dec)](https://archive.org/details/PlaystationVitaJapaneseLaunchDayHardwareUnboxing17thDec)|PSRUK Team|[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)|12|900|
|[Cheap 100MHz oscilloscope probes from eBay, unpacking, testing](https://archive.org/details/probes_201503)|phlogister|[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)|8|223|

3作品とも配布原本を保存したまま、該当コマ前後約1.5秒を抜粋した。音声を除き、画面全体を元の画素数で H.264 MP4 に再圧縮した。出典の確認範囲は[元資料](../../../nested_media/README.md)と[取得時の記録](../../../nested_media/attribution.jsonl)を参照。画面での再利用時は作品名、作者、配布ページ、条件とリンク、加工内容を引き継ぐ。

## 時刻と映像の対応

[index.jsonl](index.jsonl) の `frame_id` をキーにして `inspect/` からの相対パス `path` を開く。例は `n01:00000617` → `preview/.local/n01_00000617.mp4`。元の先頭コマからの時刻 20.587 秒に対し、抜粋開始は 19.119 秒、抜粋内の位置は 1.468 秒。プレーヤーの秒指定には `anchor_ms / 1000` を使える。PNG は [sample_frames.jsonl](../../../nested_media/sample_frames.jsonl) の同じ `frame_id` から確認できる。

- 元の表示時刻を先頭からの整数ミリ秒に丸め、該当時刻の1,500 ms前以上、1,500 ms後未満にあるコマを残した。最後のコマは次の時刻まで表示する。n03 は発送ラベルを避けるため83.363秒以降に限定し、最初の抜粋だけ該当コマから始めた。
- n03 の同一時刻で重なるコマは先頭を採用した。除外番号は 880、903、1458、1473、1715、1826。`first_number` から `last_number` までのうち `skipped_numbers` を除いた順に、元の `source_pts` と抜粋の `output_pts_ms` が対応する。元の時刻単位は `source_time_base`。`anchor_index` は0始まりで、30本とも `start_ms + anchor_ms = source_ms`。
- 原本の該当コマ30枚の RGB は保存済みの検索用 PNG と完全一致。抜粋は非可逆圧縮で、元の解像度を維持し、全2,013コマの表示時刻、表示長、キーフレーム指定、Iピクチャ、音声なしを検証した。各コマで YUV420p の全サンプル値の絶対差を平均した最大値は 1.678637（8ビット、検査上限5）。重複する区間を含む延べ数であり、独立の評価標本数には加算しない。

## 再現

リポジトリ直下で実行する。原本と配布情報、検索用PNGは [nested_media の手順](../../../nested_media/README.md)で用意したものを使う。PyAV 19.1.0、libx264、NumPy、Pillow のローカル環境を使用し、CPU のデコードとエンコードは各1スレッド。下記のコマンドは通信も推論も行わない。

```powershell
$python = '.local/sgg-env/Scripts/python.exe'
$dir = 'experiments/016/nested_lookup/inspect/preview'
& $python -B -X utf8 "$dir/test_preview.py" -v
& $python -B -X utf8 "$dir/preview.py" build
& $python -B -X utf8 "$dir/preview.py" verify
```

`build` は動画と対応表の不足分を作り、既存分は再エンコードした結果と照合する。保存済みファイルを上書きしない。`verify` は読み取り専用で、配布元の保存済みメタデータ、動画原本、PNG、MP4 を照合し、全コマを再デコードして対応表を再構成する。環境によるエンコーダーや画素変換の差も不一致として検出する。動画は `.local/` にのみ保存し Git に含めない。30本で21,168,928バイト。対応表の SHA-256 は `a0e3225e3a7d83b30232c271b2e3cebc58d71a4d5e2744a65d9209745fa06b48`。
