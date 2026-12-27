# 保存した推論を生の応答から追試する

[初版のリリース](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)と[照合値・ファイル数](assets.json)を組にして配布しています。推論を実行せずに[集計を再現する方法](README.md)と、モデルをダウンロードして[新しく推論する方法](infer.py)もあります。

公開後に、認証情報・モデル重みのない新しいクローンで[取得と検算を確認](../experiments/PROGRESS.md)しました。公開版のタグとコードを固定すれば、以後の実験が追加されてもこの版の結果を追試できます。

軽量クローンで入れ子収納の生応答を検算する場合は、[コードと照合記録を追加する手順](MINIMAL.md#5-入れ子収納の応答と失敗も検算する)を先に実行してください。全体をクローンした場合は追加のGit操作は必要ありません。

2026年12月23日、[反復ペナルティまでの公開版](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-penalty-20261223)では、17リリースの81 ZIP、計13,711,922,104バイトを匿名取得時の記録と照合しました。全索引に1,110,385件あり、2,905件は同じ展開先で同じ内容でした。重複を除くと1,107,480ファイル、35,714,939,790バイトです。ファイルシステムの追加領域とZIPの保存領域は別に必要です。下表から目的に合う分だけ取得できます。

2026年12月24日、[Gemmaの再分割2段・0.20](releases/evidence-g12-20-20261224.md)までの配布台帳は18リリース、84 ZIPで計15,002,156,291バイトです。全てのZIPで[匿名取得時のハッシュと配布原本を照合](../experiments/PROGRESS.md)しました。全索引1,276,456件のうち、同じパス・同じ内容の重複2,905件を除くと1,273,551ファイル、38,026,316,799バイトです。

2026年12月25日、[Gemmaの再分割2段・0.30](releases/evidence-g12-30-20261225.md)までで入れ子収納の全72条件がそろいました。台帳は19リリース、87 ZIP、計15,100,714,923バイト。全索引1,300,458件のうち同内容で重複する2,905件を除くと1,297,553ファイル、38,307,271,299バイトです。

2026年12月26日、[静止画の出力順と品名の反復試験](releases/evidence-field-order-20261226.md)を追加。20リリース、94 ZIPで15,219,199,523バイトです。索引1,401,321件のうち同内容で重複する2,906件を除いて1,398,415ファイル、38,651,366,621バイトです。

2026年12月26日、[動画50本と静止画38枚](releases/evidence-perception-20261226.md)を追加。[元動画やモデルがなくても再採点できます](PERCEPTION.md)。21リリース、102 ZIPで16,823,924,013バイト。索引1,433,551件から同内容で重複する2,906件を除くと1,430,645ファイル、40,314,912,028バイトです。

2026年12月26日、[実写と合成120枚の認識と検索](releases/evidence-recognition-20261226.md)を追加。[検出・グラフ・順位の検算](RECOGNITION.md)には `016-snapshots` を使います。全22リリース、112 ZIPで16,913,724,932バイト。索引1,439,900件から同内容で重複する2,930件を除くと1,436,970ファイル、40,464,769,811バイトです。

2026年12月26日、[合成8場面の基本144枚と追加54視点](releases/evidence-render-direct-20261226.md)を追加。[再計算](inventory/render-v1/README.md)に使う7 ZIPは220,613,647バイト。全23リリースの117 ZIPは17,043,542,932バイトです。索引1,446,959件の重複2,930件を除くと1,444,029ファイル、40,619,540,602バイトになります。

2026年12月26日、[開封の30コマと認識記録](releases/evidence-nested-20261226.md)を追加。全24リリースの120 ZIPは17,062,200,656バイトです。索引1,448,566件の重複2,930件を除くと1,445,636ファイル、40,643,142,504バイトになります。

2026年12月26日、[質問後の再検索と反復試験](releases/evidence-requery-20261226.md)を追加。全25リリースの131 ZIPは17,169,931,792バイトです。索引1,459,631件の重複2,936件を除くと1,456,695ファイル、40,774,925,471バイトになります。

2026年12月26日、[実験015・016の診断10実行](releases/evidence-diagnostics-20261226.md)を追加。全26リリースの137 ZIPは17,380,133,055バイトです。索引1,465,552件の重複2,936件を除くと1,462,616ファイル、41,078,975,421バイトになります。

2026年12月27日、[実験016の途中の記録8実行](releases/evidence-checkpoints-20261227.md)を追加。全27リリースの144 ZIPは17,535,358,032バイトです。索引1,473,460件の重複2,936件を除くと1,470,524ファイル、41,273,315,175バイトになります。

2026年12月27日、[実験016の室内6枚と日本語検索](releases/evidence-tum-stages-20261227.md)を追加。全28リリースの149 ZIPは17,588,351,369バイトです。索引1,481,269件の重複2,936件を除くと1,478,333ファイル、41,360,027,898バイトになります。

2026年12月27日、[実験016の静止画38枚と15方式](releases/evidence-stills-20261227.md)を追加。全29リリースの153 ZIPは17,722,859,846バイトです。索引1,486,606件の重複2,936件を除くと1,483,670ファイル、41,611,866,017バイトになります。

2026年12月27日、[実験016の3試行、各8枚](releases/evidence-pilots-20261227.md)を追加。全30リリースの161 ZIPは17,736,633,081バイトです。索引1,488,029件の重複2,936件を除くと1,485,093ファイル、41,631,221,161バイトになります。

2026年12月27日、[実験016の動画14本で検出と検索](releases/evidence-k2-detection-20261227.md)を追加。全31リリースの168 ZIPは19,501,228,502バイトです。索引1,539,759件の重複2,936件を除くと1,536,823ファイル、43,540,522,421バイトになります。

2026年12月27日、[質問時刻までの検索とCPUの独立再計算](releases/evidence-deadline-first-20261227.md)を追加。全32リリースの170 ZIPは19,524,019,296バイトです。索引1,541,932件の重複2,936件を除くと1,538,996ファイル、43,571,131,408バイトになります。

2026年12月27日、[質問時刻を変えた14収録すべての検索](releases/evidence-deadlines-20261227.md)を追加。全33リリースの173 ZIPは19,676,669,000バイトです。索引1,555,951件の重複2,936件を除くと1,553,015ファイル、43,771,652,837バイトになります。

2026年12月27日、[箱を撮影した60枚の16方式と検索順位](releases/evidence-box-history-20261227.md)を追加。全34リリースの177 ZIPは19,709,682,990バイトです。索引1,558,904件の重複2,936件を除くと1,555,968ファイル、43,814,899,427バイトになります。

2026年12月27日、[静止画38枚の再判定と23方式の検索](releases/evidence-refined-stills-20261227.md)を追加。全35リリースの180 ZIPは19,729,717,884バイトです。索引1,560,810件の重複2,936件を除くと1,557,874ファイル、43,843,565,569バイトになります。

2026年12月28日、[連写した合成図288枚の全16方式](releases/evidence-diagram-trials-20261228.md)を追加。全36リリースの183 ZIPは19,881,853,662バイトです。索引1,576,431件の重複2,936件を除くと1,573,495ファイル、44,064,069,571バイトになります。

2026年12月28日、[3Dの14方式による検索と追撮](releases/evidence-render-rechecks-20261228.md)を追加。全37リリースの188 ZIPは19,981,446,546バイトです。索引1,585,074件の重複2,936件を除くと1,582,138ファイル、44,199,739,070バイトになります。

## 取得前に容量を調べる

[estimate.py](estimate.py) はPythonの標準ライブラリだけで動きます。下の例は、写真だけを指定する `panel-images` と検出も含んだ `panel-source` を一緒に指定しても、画像のZIPを一度だけ数えます。合計は2個、34,139,412バイトです。問い合わせもダウンロードも行いません。

~~~powershell
& $p -B -X utf8 reproduce/estimate.py panel-images panel-source
& $p -B -X utf8 reproduce/estimate.py smoke cpu-first36 cpu-fixed36 --json
~~~

`restore.py --list` の取得名を組み合わせて使えます。保存先を変えている場合は復元時と同じ `--cache` を指定します。`--json` でタグ、名前、バイト数、各ZIPのSHA-256を取得できます。

- `verified` は手元に同じSHA-256のZIPがあります。`missing` は未取得、`partial` は取得途中です。`conflict` は不一致などで復元が止まる状態で、終了コードは1です。別のキャッシュ先を選んで手元のファイルを保持できます。
- `Not verified in cache` は確認できたZIPを除いた残りの合計で、途中のものは全量を数えます。ダウンロード済みでも展開したファイルの検査には `restore.py --offline --verify` が必要です。
- 展開量は各ファイルの論理サイズの合計です。別のZIPに同じパスを収録した場合は両方に数えます。ファイル管理領域、Git、重み、ライブラリは含みません。`all` はその時点の台帳全体です。

## 後から追加した追試

下表の追加分は、対応するタグか、その追加以降の `master` の[配布台帳](assets.json)を使います。最初のタグ `evidence-20261221` には追加分がありません。このページの「最初に1枚を試す」以降の容量と件数は最初のタグの数値です。現在の取得量は `restore.py --list` で確認してください。

|追加した記録|リリース|復元する名前|手順|
|---|---|---|---|
|静止画1枚、36方式のCPU再推論|[evidence-cpu-20261221](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-cpu-20261221)|`smoke cpu-first36`|[GPU試行との差を確認](results/CPU.md)|
|物体候補と質問を固定した関係判定966件|[evidence-fixed-20261221](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-fixed-20261221)|`smoke cpu-fixed36`|[固定候補のグラフを組み直す](results/CPU.md#物体候補画像と質問文を固定した追試)|
|入れ子収納、Gemmaの初期分割あり・再分割1段・0.20|[evidence-g11-20-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-g11-20-20261222)|`scope-grid-G-t1-d1-b20-v1`|[設定と画像を含むコマンド](releases/evidence-g11-20-20261222.md)|
|P7ボトルに対する候補の組み方16通りと2モデルの64応答|[evidence-p7-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-p7-20261222)|`cpu-p7-first`|[応答、結果と比較画面](cases/box/RESULTS.md)|
|入れ子収納、Gemmaの初期分割あり・再分割1段・0.30|[evidence-g11-30-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-g11-30-20261222)|`scope-grid-G-t1-d1-b30-v1`|[設定と画像を含むコマンド](releases/evidence-g11-30-20261222.md)|
|収納の24枚とDINOの検出456件の抜粋|[evidence-panel-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-panel-20261222)|`panel-source`（写真だけは `panel-images`）|[32.6 MiBで復元](cases/location/detector/README.md)|
|収納24枚の所在・隣接を選ぶGemmaとQwenの140応答|[evidence-location-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-location-20261222)|`panel-images cpu-locate-first`|[判定表の再集計、写真上の比較と応答の検算](cases/location/README.md#公開した判定を再現する)|
|時刻と収納先を検索する3,349行、根拠画像181枚|[evidence-finder-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-finder-20261222)|`finder`|[検索だけならGitで復元、画像と元映像を別々に追加](cases/finder/README.md)|
|同じボトルと親箱で出力順を4通りに変えた96応答|[evidence-order-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-order-20261222)|`cpu-p7-first cpu-order-first`|[前の試行との照合と項目順の比較](cases/box/order/README.md#公開結果を検算する)|
|24枚をCPUで再検出した456件|[evidence-detector-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-detector-20261222)|`panel-source cpu-detector-first`|[GPUとの対応、回答と入力の差](cases/location/detector/RESULTS.md)|
|DINOを再実行した後のGemma・Qwenの選択140件|[evidence-linked-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-linked-20261222)|`panel-images cpu-locate-first cpu-detector-first cpu-linked-first`|[216組の得失と選択先の変化](cases/location/linked/RESULTS.md)|
|写真からの物品列挙96応答、312グラフ|[evidence-inventory-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-inventory-20261222)|`panel-images cpu-inventory-first`|[一対一の物体割当と回答の直接照合](cases/location/inventory/RESULTS.md)|
|13通りの候補から選ぶ関係判定、追加146応答|[evidence-pool-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-pool-20261222)|`panel-images cpu-locate-first cpu-inventory-first cpu-pool-first`|[936件、位置規則とGemma・Qwenの得失](cases/location/inventory/links/RESULTS.md)|
|座標の5・3・2桁を比べる190要求|[evidence-round-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-round-20261222)|`panel-images cpu-locate-first cpu-detector-first cpu-linked-first cpu-round-first`|[全288判定と回答を共有しない場合の一致](cases/location/linked/rounding/RESULTS.md)|
|短い品名の指示を加えた48要求|[evidence-brief-20261222](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-brief-20261222)|`panel-images cpu-inventory-first cpu-brief-first`|[上限24件の前後比較と7方式の168行](cases/location/inventory/brief/RESULTS.md)|
|品名の指示と反復ペナルティを分けた96要求|[evidence-penalty-20261223](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-penalty-20261223)|`panel-images cpu-inventory-first cpu-brief-first cpu-penalty-first`|[4条件192要求と672行の比較](cases/location/inventory/penalty/RESULTS.md)|
|入れ子収納、Gemmaの初期分割あり・再分割2段・0.20|[evidence-g12-20-20261224](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-g12-20-20261224)|`scope-grid-G-t1-d2-b20-v1`|[合成6枚の物体、関係、打ち切りと空欄を検算](releases/evidence-g12-20-20261224.md)|
|入れ子収納、Gemmaの初期分割あり・再分割2段・0.30|[evidence-g12-30-20261225](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-g12-30-20261225)|`scope-grid-G-t1-d2-b30-v1`|[全景・局所の2条件を検算](releases/evidence-g12-30-20261225.md)|
|出力順44通りとGemmaの品名の反復|[evidence-field-order-20261226](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-field-order-20261226)|`dev40 field-order`、`first-retry`|[生応答からの検算](releases/evidence-field-order-20261226.md)|
|開封画像30枚と16条件の認識記録|[evidence-nested-20261226](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-nested-20261226)|`016-nested 016-nested-logs`|[検出・グラフ・検索と同点の扱いを検算](NESTED.md)|
|箱と机の再検索・生成設定の反復|[evidence-requery-20261226](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-requery-20261226)|`016-requery 016-repeat 016-requery-media`|[入力・生応答・候補・失敗](inventory/requery/README.md) ／ [室内の6枚で対照を追試](STAGES.md)|
|正解枠・回答上限・候補列挙・出力順・引用指示|[evidence-diagnostics-20261226](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-diagnostics-20261226)|`diagnostics` ／ ログは `diagnostics-logs`|[1,538試行を個別に追う](EXTRA_RUNS.md)|
|台本、合成DINO、実写初回、先頭コマ、旧登録|[evidence-checkpoints-20261227](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-checkpoints-20261227)|`checkpoints` ／ ログは `016-checkpoint-logs`|[出力済みと未出力を分ける](inventory/checkpoints/README.md)|
|机・戸棚・オフィスの段階処理と順位|[evidence-tum-stages-20261227](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-tum-stages-20261227)|`tum-stages` ／ 画像・対照は `016-observations 016-requery-media`|[実写6枚と60問を比較](inventory/tum-stages/README.md)|
|静止画38枚の記述・直接生成・DINO検索|[evidence-stills-20261227](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-stills-20261227)|`still-photos` ／ 画像と既存の試行は `016-images 016-observations public-single-v1`|[正例枠と順位、同点の影響](inventory/public-stills/README.md)|
|合成図と実写の検索・箱の時系列|[evidence-pilots-20261227](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-pilots-20261227)|`pilots-8` ／ 原画は `016-demo-inputs finder-evidence`|[3試行の追試と別名での再推論](PILOTS.md)|
|動画14本の検出・検索と実行時間|[evidence-k2-detection-20261227](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-k2-detection-20261227)|`k2-detection` ／ 動画は `k2-video` と `016-requery-media`|[検出・検索を追試](K2.md)|
|撮影途中のコマ選びとCPUでの再計算|[evidence-deadline-first-20261227](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadline-first-20261227)|`deadline-cpu-first` と `deadline-recheck`|[全順位、原画、生配列を照合](DEADLINES.md)|
|動画14本で各時点に撮影済みの画像を選び直す|[evidence-deadlines-20261227](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|`deadline-cpu-tum` と `deadline-cpu-ego`、`dispatch-458-461`|[全98試行を復元し、ベクトルの再利用も検算](DEADLINE_ALL.md)|
|同じ箱の60枚に対する単体と併用の認識・検索|[evidence-box-history-20261227](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-box-history-20261227)|`016-snapshot-box-k2-v1` とログ、`016-box-search`、`dispatch-462-466`|[原画・推論の復元と別試行](BOX_HISTORY.md)|
|静止画38枚での単体と併用の認識・検索|[evidence-refined-stills-20261227](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-refined-stills-20261227)|`016-final-public-v1` とログ、`dispatch-467-467`|[原画・推論の復元と別試行](REFINED_STILLS.md)|
|連写した合成図の単体生成と候補の再判定|[evidence-diagram-trials-20261228](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-diagram-trials-20261228)|`016-snapshot-synthetic-all-v1` とログ、`dispatch-468-468`|[288枚と記録の照合・別試行](DIAGRAM_TRIALS.md)|
|3Dの基本144枚と追撮54枚|[evidence-render-rechecks-20261228](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-render-rechecks-20261228)|`016-final-render-v1`、`016-final-extra-views-v1` とログ、`dispatch-469-471`|[原画と推論記録の照合・別試行](RENDER_REFINEMENT.md)|

## 最初に1枚を試す

Windows x64、Python 3.12、Gitを使用します。実験を実行したPCのデータやGitHubへのログインは不要です。GitHubのソースコードZIPには配布用の大容量ファイルが入らないため、必要な組を指定します。後の追加実験と区別するには次のようにタグを指定します。

~~~powershell
git clone --depth 1 --branch evidence-20261221 https://github.com/TakashiSasaki/SceneGraph.git SceneGraph-replay
cd SceneGraph-replay
py -3.12 -m venv .venv
$p = ".\.venv\Scripts\python.exe"
& $p -m pip install -r reproduce/replay.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -B -X utf8 reproduce/restore.py smoke
& $p -B -X utf8 reproduce/audit_replay.py 015-raw smoke-v1
~~~

`py` が見つからない場合は、インストール済みのPython 3.12の実行ファイルで `-m venv .venv` を実行できます。

初回は別途Pythonライブラリを取得します。CPU版のPyTorchとtorchvisionはDINOの重複検出枠を除く処理に使います。モデルの重みやGPUは不要です。1枚分の実験データは約34.6 MiBです。画像、問い合わせ、選択した応答と検出配列から36グラフを組み直し、**1,019件の処理記録**を検算します。末尾の `evidence` は `2a917877383339895df15182ec8aaf1e3c35a508b87f9502f2340688b67789c5` です。過去のコマンドに出てくる実行機の絶対パスは照合用の文字列です。検算でその場所のサーバーや重みを開く処理はありません。

## 必要な分だけ選ぶ

`restore.py --list` で全てのグループと個々のZIPについて、取得量と展開サイズを確認できます。以下は上の環境を用意してから、目的ごとに独立して実行できます。複数のグループが同じZIPを使用しても、検査済みのキャッシュを再利用します。

|目的|取得名|ダウンロード概算|
|---|---|---:|
|015の採点結果全体を再集計。実行ログと採用した物体・辺を含む| `015-scores` |199 MiB|
|015の生応答と切り出し。1枚、開発8枚、開発40枚、独立60枚| `smoke`、`dev8`、`dev40`、`test` |35、208、1,906、1,384 MiB|
|015の上記4試行と追加・対照・処理時間の測定| `015-all` |4,655 MiB|
|016の実写静止画238枚と公開合成32枚| `photos` |115 MiB|
|収納の実写16枚・自作合成8枚に使う画像、参照情報、検出等の元データ| `storage-base` |3,480 MiB|
|上記に別の関係判定と出力順の比較を加える| `storage` |4,354 MiB|
|入れ子収納のしきい値2通りを1組だけ検算| `grid-sample` |192 MiB|
|入れ子収納の検算済み20実行。モデル別は `grid-Q`、`grid-G` | `grid-all` |2,272 MiB|
|収納の実写5本に使ったコマ、時刻と応答の再構築| `history` |1,259 MiB|
|Perception Testの選定した25本、別途抽出した1,204枚| `016-perception-video`、`016-perception-frames` |278、398 MiB|
|完了したサーバーのログと実行順、014のログ| `logs` |22 MiB|
|このリリースの60ファイル全て| `all` |12,049 MiB|

### 015の4試行で算出した報告を照合

~~~powershell
& $p -B -X utf8 reproduce/restore.py 015-scores
& $p -B -X utf8 reproduce/audit_replay.py 015 smoke-v1 dev8-v1 dev40-v1 test-v1
~~~

[元の集計コード](../experiments/015/evaluate_core.py)で[保存済みの報告](../experiments/015/measurements/)の項目全体を照合します。これで開発用と独立用の物体・関係・未完了数・方向・コストなどを確認できます。HTTPの応答からの検査は次の手順です。

~~~powershell
& $p -B -X utf8 reproduce/restore.py dev8
& $p -B -X utf8 reproduce/audit_replay.py 015-raw dev8-v1
~~~

8枚では288グラフ、5,292件の処理記録が対象です。40枚と60枚では、上の2行を組にしたまま `dev8` を `dev40` または `test` に置き換えます。大きな試行は展開ファイルが多く、時間とメモリを使います。追加試験 `test-extra` や別の順序での出力は36方式の採点に含めません。

### 016の静止画で物品と収納先を照合

~~~powershell
& $p -B -X utf8 reproduce/restore.py storage-base
& $p -B -X utf8 experiments/016/still_storage/panel.py
& $p -B -X utf8 experiments/016/still_storage/targets.py
& $p -B -X utf8 reproduce/audit_replay.py storage-base
& $p -B -X utf8 experiments/016/still_storage/labels/replay.py
& $p -B -X utf8 reproduce/storage.py
~~~

[8場面、各3枚](../experiments/016/still_storage/README.md)で元の画像、物体枠、参照した場所と問いを照合します。基本14方式は336グラフです。[候補名の診断](../experiments/016/still_storage/labels/README.md)は保存した120件のDINO照会を使います。検索は追加方式を含めて54方式です。次の手順で、残りの40方式についても元データとの一致を確認できます。

~~~powershell
& $p -B -X utf8 reproduce/restore.py storage
& $p -B -X utf8 reproduce/audit_replay.py storage-transfer
& $p -B -X utf8 experiments/016/still_storage/vocabulary/score.py
& $p -B -X utf8 reproduce/audit_replay.py storage-subject
~~~

- [開発40枚から転用した12方式](../experiments/016/still_storage/TRANSFER_RESULTS.md)は5,265件の処理記録と288グラフを照合します。前段で失敗した100グラフも含みます。
- [DINOの語彙と関係を変えた16方式](../experiments/016/still_storage/vocabulary/README.md)は検出記録から384グラフを再構築します。
- [主語を先に生成した12方式](../experiments/016/still_storage/subject_order/RESULTS.md)は4,829件の応答を照合します。元の予測とその向きを反転した対照も含めて864グラフを比較し、主語を先にした288グラフを検索の比較に加えます。

### 016の入れ子収納でしきい値を比較

~~~powershell
& $p -B -X utf8 reproduce/restore.py grid-sample
& $p -B -X utf8 reproduce/audit_replay.py 016 grid-sample
~~~

Qwen・初期分割なし・再分割なし。0.20の24件と0.30の12件について、元の応答、検出候補の選択、関係と採点を[実験時の照合記録](../experiments/016/scope_grid/reports/)に結び付けます。0.30では0.20で実測した候補のうち対象になるものを再利用します。`grid-sample` を両方の行で `grid-Q`、`grid-G`、`grid-all` に変更できます。登録は24実行・72条件・432グラフで、初版では20実行・60条件・360グラフを配布しました。追加分を含めると24実行・72条件・432グラフです。実験時の未完了も保持します。

### 動画の時刻と探索結果を照合

~~~powershell
& $p -B -X utf8 reproduce/restore.py history
& $p -B -X utf8 experiments/016/storage_history/run.py --verify
& $p -B -X utf8 reproduce/restore.py 016-perception-video
& $p -B -X utf8 reproduce/video.py
~~~

前半は[収納の履歴](../experiments/016/storage_history/README.md)で5本から選んだ59コマを使い、指定した時刻より後の情報が入らないように再構築します。DINOの216件とモデルに渡した画像パネル180件を照合します。後半は[Perception Testの比較](../experiments/016/perception_eval/five_score/RESULTS.md)です。Gitに入れた[時刻と注釈](video-inputs.json.gz)を各原本の照合値で確認し、25本のMP4、17,540フレーム、保存した予測から検索の順位と評価を復元します。注釈側の1フレームのずれは[既知の例外](../experiments/016/perception_media/frame_exceptions.json)に限定します。推論への入力画像も調べる場合は `016-perception-frames` を追加取得してください。

## 保存形式と復旧

- 初期設定は `.local/downloads/` にZIPを保存し、台帳通りに実験ごとのフォルダーへ復元します。ZIPの `index.json` には各ファイルの相対パス、SHA-256、サイズを保存し、同じ内容は `sha256/` 配下に一度だけ格納します。通常のZIP解凍だけでは元の構成になりません。
- 全取得時のサイズはタグごとに異なります。`reproduce/estimate.py all` で選んだ版を確認し、ファイルの管理領域、Git、Python環境、重みの領域も別に確保してください。読み取り専用の検算では `--link` で同一ZIP内の重複をハードリンクにできます。同じ内容へのリンク先も変わるため、編集する用途には通常の展開を使ってください。
- `--download-only` は取得のみ、`--cache D:\SG-cache` は保存先変更です。再実行で既存ファイルを照合し、ハッシュが異なる場合は停止します。`--offline --verify` はZIPと展開先の両方をローカルで検査します。既存の実験と衝突したら、別のクローンを使うと両者を保てます。
- 生データの読み方は[記録仕様](../experiments/015/RECORDS.md)を参照してください。試行IDから `tasks.jsonl`、`attempts.jsonl`、`artifacts.jsonl` の順にたどると、要求、切り出し、検出配列、生応答を特定できます。中断・失敗した試行で全てのファイルがそろうとは限りません。
- `logs` では実験時のサーバーが終了したことを記録している185本のログと、349工程までの実行台帳・ログを復元します。後者は実行中の制御ファイルと分けて `.local/replay-logs/development-01-through-349/` に置きます。014の実行ログも同じ場所です。起動制御用のPIDファイル、認証情報、モデル本体、原本の全動画や全ての作業用キャッシュは含みません。
- ZIPの生成処理は[build_evidence.py](build_evidence.py)、台帳の生成処理は[make_catalog.py](make_catalog.py)です。追加の試行は[extend_evidence.py](extend_evidence.py)で過去のURLとSHA-256を保持して別のリリースに分けます。これらは配布側のためのコードです。追試では `restore.py` を使います。

素材の作者・出典・利用条件と加工内容は[配布内容](RELEASE.md)を確認してください。
