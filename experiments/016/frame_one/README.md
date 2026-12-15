# 016　どのコマを残すと、最後に見た時刻が変わるか

[入力の固定](../frame_inputs/)から[推論予定と画像の対応](registration/schedules.tsv.gz)を作り、[開発14本](../MATERIALS.md)でのR1の6抽出×6認識条件を比較する。16,862コマ。K0（毎秒）、K1（変化点）、K1_equal（同数等間隔）、K2（K0とK1の和集合）、K3（全コマ）は同一入力を共有し、K4（K2の順不同）は別に推論する。

**登録したのは149,424行、同じrunと結果の重複を除くと113,772件。** これは最終記録の予定数。段階方式の領域ごとの問い合わせ、再試行、検索回答は別に数える。[36条件別の登録数](registration/summary.json)でK4をK2の複製として扱わない。015の36条件とは別。

## 実写1本の照合

EgoVizの箱の移動 `ego_7115c084e3af` で、[先行実験](../measurements/box-temporal-full-v1.json)のDINOの出力を元の台帳から再採点した。再実行した項目は記録の確認と索引作成・日本語検索。DINOのK4は保存済み予測を個別に読み、追跡を無効にしている。VLMを順不同で改めて呼ぶK4とは区別する。

|抽出方法|コマ数|DINO標準で候補がある質問 / 10|閾値0.20 / 10|標準で引き出しの先頭候補が出た秒|
|---|---:|---:|---:|---:|
|K0|19|6|8|7.000|
|K1|45|7|8|8.467|
|K1_equal|45|7|8|17.667|
|K2|60|7|9|8.467|
|K3|570|8|9|18.867|
|K4|60|7|9|8.467|

[標準の時刻](reports/ego_7115c084e3af/R2-D/all/last_ms.tsv)・[低い閾値の時刻](reports/ego_7115c084e3af/R2-low/all/last_ms.tsv)・[質問の順序](../queries/ego.jsonl)。単位は各動画の先頭からのミリ秒。どの抽出数でも正解率は不明で、質問は同じ10問。標準ではK2からK3でボトルの候補が初めて出て、引き出しの先頭が10.4秒後に変わった。

- [17.767秒](../.local/complement/ego_7115c084e3af_00000533.png)のボトルの枠は右手首と付属品のあたり。ほぼ同じ位置にtoolの候補もあった。
- [18.867秒](../.local/complement/ego_7115c084e3af_00000566.png)の引き出しの枠は床の段ボールと重なる。候補名にはpackageやcontainerもある。これらは原画をAIが確認した例で、独立した人の正解判定には含めない。

## 実行と再検証

リポジトリ直下で実行。GPUの実行例はキューと二重に起動しない。保存済みの台帳に対応しないコマへは新しいrunを使う。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/frame_one'
& $p -B "$d/split.py"
& $p -B -m unittest discover -s $d
& $p -B "$d/assess.py" ego ego_7115c084e3af all R2-D
& $p -B "$d/assess.py" ego ego_7115c084e3af all R2-low
~~~

[対応表](split.py)・[一括生成](run_one.py)・[段階生成](../frame_stage/)・[採点](assess.py)。一括生成のk2は既存のtum-k2-v1、ego-k2-v1、上記の1本はbox-k2-v1とbox-gap-v1を優先して一意に参照。equalはK1_equalのうちK2の外、restは残るコマ、shuffleは別のK4試行。元PNGのないコマは元映像から復元し同一性を照合する。モデルへ送るのは画像、指示と制約のみ。次の例は最初の動画のK4を1モデルで実行し、K2が揃った後に比較する操作。--saveは初回作成時だけ必要。

~~~powershell
& $p -B "$d/run_one.py" run ego ego_7115c084e3af shuffle Q
& $p -B "$d/assess.py" ego ego_7115c084e3af shuffle Q --save
& $p -B "$d/assess.py" ego ego_7115c084e3af shuffle Q
~~~

採点はbaseでK0/K1/K2、equalはさらにK1_equal、shuffleでK2/K4、allで全6抽出。--kind staged-global または staged-local は段階方式。各抽出で、同じ出力に対する追跡ありとなしを比較し、K4は追跡なしのみ。K2とK4の間の再生成による枠・辺・状態の変化をrepeat.tsvに分ける。失敗・打ち切り・正常な空を区別し、未実施の画像や異なる要求を含む場合は集計を拒否する。
