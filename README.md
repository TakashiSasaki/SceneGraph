# シーングラフ実験

**[実験022　Colab T4とRTX 4070 Laptopの処理速度](experiments/022/RESULTS.md)**　同じ入力144件を比較しました。PCは全景からの生成で1.37倍、物体ペアの関係判定で1.59倍の速度でした。[追試方法](experiments/022/README.md) ｜ [実験021のColab実行記録](experiments/021/README.md)

**[実験019　KaggleでGemma 4の画像推論を試す](experiments/019/README.md)**　TPUの割り当てと実際の計算を区別し、同じ重みを使うCPU対照を記録します。[結果と時間](experiments/019/RESULTS.md) ｜ [画像ごとの出力](experiments/019/predictions.tsv)

**[実験018　PCとKaggleの並列実験と追試](experiments/018/README.md)**　TUMとEgoVizの計14本で、撮影後の物品検索を評価しています。保存したグラフから検索を再現する場合は、動画・モデル・GPUは不要です。[結果の読み方](experiments/018/RESULTS.md) ｜ [検証を終えた工程](experiments/018/completed.tsv) ｜ [GPU稼働記録](experiments/018/pc-clips.tsv) ｜ [所要時間の試算](experiments/018/forecast/)

**[実験017　Kaggleでの追試とTUM検索](experiments/017/README.md)**　実験001〜016の分析基準版を保存し、後続分は別の記録として管理しています。

**[全実験の分析を始める](experiments/analysis/README.md)** ｜ [001〜016の目的と観測](experiments/analysis/EXPERIMENTS.md) ｜ [追試の設定・時間・結果と欠測](experiments/analysis/RECORDS.md) ｜ [分析の分担と仮説](experiments/analysis/PLAN.md)

**2026-12-30 05:07:07 JST**　[第472工程までの記録](reproduce/inventory/direct-replies/tum/closed/README.md)を確定し、PCの後続の実行を保留しました。[小さな配布ファイルでの追試](experiments/analysis/RECORDS.md#小さいzipで試す)では、1件の設定、時間、入力、応答、処理結果を取り出せます。

写真や動画から物品と収納先を記録し、「いつ、どこに、何があったか」を日本語で探すための実験です。Qwen、Gemma、Grounding DINOを単独または組み合わせて検証しています。

**[知りたいことから探す実験結果カタログ](catalog/README.md)** ｜ [同じ画像で2方式を比較](catalog/images.md) ｜ [原画と関係の向き](catalog/graphs.md) ｜ [推論の共有と追加件数](catalog/inferences.md) ｜ [実験016の出力と未出力](catalog/records.md) ｜ [条件・画像・試行の対応](catalog/conditions.md) ｜ [収納の静止画36問とモデル別の判定](catalog/cases.md) ｜ [検索用HTMLを保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html)

[実験001〜016の結果一覧と、分析に必要な残りの記録](reproduce/inventory/README.md) ｜ [進捗](experiments/PROGRESS.md) ｜ [直近の集計](experiments/RESULTS_IN_PROGRESS.md)

## 公開版で追試する

[開封映像3本から選んだ30コマで、16条件の認識と検索を検算する](reproduce/NESTED.md)

[箱の候補を2方式で重ねて見る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/requery/view.html) ｜ [箱と机の再検索の結果](reproduce/inventory/requery/README.md) ｜ [生成設定を変えた反復試験](reproduce/inventory/repetition/README.md) ｜ [列挙から親の確認までの段階別追試](reproduce/STAGES.md)

**初めての方は[軽量な追試手順](reproduce/MINIMAL.md)から始められます。** GitHubへのログインは不要です。静止画100枚の再採点や、P7ボトルの収納先を記録できなかった例の検算には、モデルもGPUも使いません。

|確かめたいこと|使う記録と手順|
|---|---|
|写真を別の角度から追加すると何が見つかるか|[合成8場面144枚の単体比較と追加54視点](reproduce/inventory/render-v1/README.md)。同じ240問で6方式を比較し、物品と収納経路を別に採点。|
|DINOの候補をQwenやGemmaが確認すると品物を探しやすくなるか|[実写の物体枠と商品検索](reproduce/inventory/household-v1/README.md)、[収納の最終目撃](reproduce/inventory/storage-v1/README.md)、[生の応答と検索順位の検算](reproduce/RECOGNITION.md)|
|録画の候補を絞ると見つかるか|[公開動画11本・3,089枚・36問の結果](reproduce/cases/probes/RESULTS.md)。[動画なし約40.9 MiBで追試する](reproduce/cases/probes/README.md)|
|「箱を最後に見た場所」などを時刻を指定して探せるか|[3,349件をGitから検索する](reproduce/cases/finder/README.md)。根拠画像181枚と、配布元から29映像を復元する手順も用意|
|長い品名で物品を見落とすか|[名前の4通りの扱いと、缶12個が戻った例](reproduce/cases/location/inventory/names/README.md)。反復試験と同じ資料で再計算できる|
|反復を防ぐと収納先も見つかるか|[短い指示とペナルティの4条件](reproduce/cases/location/inventory/penalty/RESULTS.md)。[約15.0 MiBで192件と672行の比較を確認](reproduce/cases/location/inventory/penalty/README.md#保存した結果を再確認する)|
|短い品名を求めると見落としが減るか|[実写と合成の得失](reproduce/cases/location/inventory/brief/RESULTS.md)。[約13.4 MiBで新旧の応答を照合](reproduce/cases/location/inventory/brief/README.md#保存した結果を再確認する)|
|物品を増やすと収納先の判定も改善するか|[検出13条件と選び方3通りの結果](reproduce/cases/location/inventory/links/RESULTS.md)。[追加約13.8 MiBで936件を再集計](reproduce/cases/location/inventory/links/README.md#公開した判定を再現する)|
|両方の物体が見つかっても収納先を検索できないのはなぜか|[P7ボトルと親箱がそろった9件の辺と入力を追う](reproduce/DIRECT_EDGES.md)|
|物品と正しい箱の両方をモデルが選べるか|[候補のまとめ方5,760件を検算](reproduce/PARENT_OPTIONS.md)。同じ品を設定ごとに重複して数えた影響も確認できる|
|検出のしきい値で判定時間や見落としは変わるか|[入れ子収納24実行の関係判定49,354件を集計](reproduce/THRESHOLD.md)。追加のZIPなしで追試可能|
|DINOを加えると箱の中身を見つけやすくなるか|[合成6枚の中身20件を、候補から親箱まで比較する](reproduce/CONTENTS.md)。追加のZIPなしで再集計可能|
|物品と収納先の両方を検出できるか|[DINO・Qwen・Gemmaの全7通り](reproduce/cases/location/inventory/RESULTS.md)。[追加約12.6 MiBで312グラフを再集計](reproduce/cases/location/inventory/README.md#保存した結果を照合する)|
|収納先を選ぶとき、候補を増やすと改善するか|[実写16枚・合成8枚の結果](reproduce/cases/location/RESULTS.md)。[約11.7 MiBで写真と140応答を復元し、600行の判定を比較](reproduce/cases/location/README.md#公開した判定を再現する)|
|8場面の24枚でDINOが何を見つけたか|[GPUとCPUの検出を比較](reproduce/cases/location/detector/RESULTS.md)。[456件の両試行を約54.6 MiBで復元](reproduce/cases/location/detector/README.md)|
|座標を何桁で伝えると、収納先の選択が安定するか|[5・3・2桁で288判定](reproduce/cases/location/linked/rounding/RESULTS.md)。[保存した190応答を確認する](reproduce/cases/location/linked/rounding/README.md#保存した結果を再確認する)|
|画像から検出し直すと、同じ物と収納先を選べるか|[GemmaとQwenの216組を比較](reproduce/cases/location/linked/RESULTS.md)。[元の応答と照合する手順](reproduce/cases/location/linked/README.md)|
|入力が長すぎて回答できないときはどうなるか|[Gemmaの失敗例と、品名の長さだけを変えたCPUの4条件](experiments/016/scope_grid/rejections/README.md)|
|全景と局所で関係判定の応答はどう変わるか|[同じ候補を渡し、形式の通過、空回答、物体や辺を返した組を照合](experiments/016/scope_grid/views/README.md)|
|画像の再分割で箱の中身の見落としは減るか|[分割の深さ3通りで、位置・種類・収納先候補を比較](experiments/016/scope_grid/proposals/README.md)。[照会語と親の提示を変えた420条件](experiments/016/scope_grid/proposals/selection/README.md)もGitだけで再集計できる|
|どの箱に何が入っているかを、なぜ記録できなかったか|[P7ボトルと箱S2の例](reproduce/cases/box/README.md)。合成画像、物体候補、質問文と生応答をGitに収録|
|関係の向きは応答欄の順序で変わるか|[96件の結果](reproduce/cases/box/order/RESULTS.md)と[追試手順](reproduce/cases/box/order/README.md)。同じ1枚の8入力で、主語を先にすると正しい親だけを記録できた回数がGemmaで0件から4件に増加。Qwenは0件のまま|
|正しい箱の候補を渡せば関係を記録できたか|[全64件の結果](reproduce/cases/box/RESULTS.md)。取得した[比較ページ](reproduce/cases/box/review.html)で画像・候補・2モデルの応答をオフライン表示|
|方式名を伏せて人が画像と関係を確認するには|[開発40枚と独立60枚の審査票を復元](reproduce/cases/review/README.md)。独立分は4,638項目。人手の判定は未実施|
|保存済みの予測から同じ得点が出るか|[静止画100枚の36方式と入れ子収納](reproduce/README.md)。CPUで再採点|
|画像と生応答から同じグラフができるか|[1枚・約35 MiBの復元](reproduce/ARCHIVES.md)。1,019件の処理を照合。Gitに収録した[写真2枚の検出配列と応答](reproduce/examples/)も利用可能|
|推論をやり直しても結果が同じか|[写真からの再推論と関係判定だけをやり直した966件](reproduce/results/CPU.md)。全方式の比較値と実験データを公開|
|自分で推論を実行するには|[同じ重みを配布元から取得](reproduce/models.py)し、[短いCPUの例](reproduce/README.md#元の写真からcpuで推論し直す)、[CPUで36方式](reproduce/CPU.md)、[GPUでの試行](reproduce/README.md)を選択|
|複数の写真や動画から物を探せるか|[収納写真24枚から探す画面と54方式の検算](reproduce/MINIMAL.md#7-写真を指定せずに24枚から探す)、[実写の撮影時刻と探索結果の検算](reproduce/ARCHIVES.md#動画の時刻と探索結果を照合)|

追加の大容量データは[リリース別の一覧](reproduce/ARCHIVES.md#後から追加した追試)から選び、[取得前に合計と手元にない分の容量を確認](reproduce/ARCHIVES.md#取得前に容量を調べる)できます。Gitの軽量取得で使ったパック容量は、2026年12月22日公開の [`bcbe8860`](https://github.com/TakashiSasaki/SceneGraph/commit/bcbe886054e938559ea5178d9e7f6116083c8dd7) で約5.18 MiBでした。ライブラリや追加の実験データは別途取得します。

## 経緯と結果の見つけ方

|調べたいこと|記録|
|---|---|
|いつ何を試し、どこで失敗したか|[時系列の進捗と再開手順](experiments/PROGRESS.md)。最新の記録は末尾|
|何が分かり、何が未確認か|[中間報告](experiments/RESULTS_IN_PROGRESS.md)と[8場面別の判断](experiments/CONCLUSIONS.md)|
|静止画での物体と関係の検出|[015の結果](experiments/015/RESULTS.md)、[36方式の条件表](experiments/015/conditions.tsv)、[独立60枚の自動採点](experiments/015/replication/INDEPENDENT.md)|
|収納経路と時刻の検索|[016の結果](experiments/016/RESULTS.md)、[条件表](experiments/016/conditions.tsv)、[素材と出典](experiments/016/MATERIALS.md)|
|多段収納でどこから物品を見失うか|[切り出し方の比較](experiments/016/scope_grid/RESULTS.md)、[物品別の照合](experiments/016/scope_grid/OBJECT_RESULTS.md)、[親箱を選べたか](experiments/016/scope_grid/OPPORTUNITY_RESULTS.md)|
|今後の比較と完了条件|[残りの実験](experiments/REMAINING.md)と[計画の点検](experiments/PLAN_REVIEW.md)|

初期の実験は `experiments/001/` から `experiments/014/` の各フォルダーに保存しています。[014の最終集計](experiments/014/RESULTS_v2.md)も参照できます。

## 連続撮影から過去の所在を探す実験

[統合実験計画](experiments/ROADMAP.md)から、[015のモデル比較](experiments/015/PLAN.md)と[016の収納・検索評価](experiments/016/PLAN.md)を参照できます。実行を引き継ぐときは[ゴール文](experiments/GOAL.md)と[進捗・再開地点](experiments/PROGRESS.md)を確認してください。

## 実行記録とGitの範囲

報告書、実験計画、コード、検算した集計表や判定記録を実験の区切りごとにコミットしています。例えば、入れ子収納は[実行別の採点](experiments/016/scope_grid/reports/)、[検算](experiments/016/scope_grid/checkpoints/)、[しきい値ごとの比較](experiments/016/scope_grid/pairs/)の順に確認できます。

各実行の大容量データは[GitHub Releases](https://github.com/TakashiSasaki/SceneGraph/releases)に分割して保存しています。[復元手順](reproduce/ARCHIVES.md)に従って、まず1枚分を約35 MiBで取得できます。入力画像、検出配列、生応答、実行ログは[配布台帳](reproduce/assets.json)から選べます。モデルは配布元から同じ版を取得し、SHA-256を照合します。

- `experiments/015/runs/<実行ID>/`、`experiments/016/runs/<実行ID>/` に各実行の詳細を保存しています。例は `015/runs/dev40-v1` と `016/runs/scope-grid-G-t1-d0-b20-v1`。各実行の `tasks.jsonl` から `task_id` を選び、`attempts.jsonl` で試行を特定し、`artifacts.jsonl` の `attempt_id` と `path` で入力や生応答をたどれます。パスの基準は実行フォルダーです。
- 実行機では `.local/scenegraph-jobs/development-01/events.jsonl` に工程の開始・終了・エラーとログ名を保存します。公開版では `restore.py logs` で、最初の349工程までと追加リリースの対象工程を `.local/replay-logs/` 配下に区間別に復元します。[実行予定表](experiments/development-01.txt)とも照合できます。入力画像、モデル、試験固有の大きなデータは各実験の手順を参照してください。

以下は実行機で直近のコミット、実行中の工程、保存済みの比較の範囲を確認するコマンドです。クローンした環境での結果確認には[公開版の手順](reproduce/README.md)を使用してください。次のコマンドは実験を起動しません。

~~~powershell
git log -5 --oneline -- experiments
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py
.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/plan_check.py
~~~

工程の総数には推論とCPUでの採点、検算が含まれ、各工程の長さは異なります。`live.py` は入れ子収納の一括採点では照合済みの実行数とグラフ数、確認済みの処理記録の件数を表示します。次の対象には4万件を超える実行もあり、照合を終えるまで表示件数は増えません。処理記録の件数と処理時間は比例しません。[静止画の出力順の比較](reproduce/order/README.md)では、今回起動したサーバーの回数、受付までの合計時間、直近に測定したモデルのGPU使用率を表示します。残り時間はそのモデルの直近の処理から見積もり、次のモデルと採点は除きます。

## 記録方法

実験ごとに `experiments/` の下にディレクトリを作り、[実験記録テンプレート](templates/experiment.md)をコピーしてください。スクリプト、設定、分析、メモは対応する実験ディレクトリに保存します。実行条件や結果を更新する際は、失敗や中断も含めて記録します。

データやモデルの入手元、バージョン、ライセンス、前処理、乱数シード、実行環境、コマンドを記録します。大きな生成物や配布できないデータは Git に入れる前に取り扱いを確認し、保存場所や再取得方法を記録してください。認証情報や個人情報はコミットしません。

実験内容と結果が分かる単位で変更を記録します。公開先は [TakashiSasaki/SceneGraph](https://github.com/TakashiSasaki/SceneGraph) です。公開版に含まれない入力や生応答を参照するリンクは、各実験のローカルデータを用意した環境で開けます。

## 画像の出典と加工

- 001・002のOpen ImagesとLOCOの画像は[001の作者、出典、利用条件](experiments/001/ATTRIBUTION.md)を参照してください。モデル用の大きさの変更、検出枠・ラベルの重ね描き等を行っています。[データの取得と再現](experiments/001/DATA_SOURCES.md)には、同梱していない画像の入手方法もあります。
- 003で選定した40枚の作者と原画像は[003の出典一覧](experiments/003/ATTRIBUTION.md)に記載しています。Open Imagesのメタデータ上の条件は [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) です。003・005・006・013の比較用の画像には枠、ラベル、複数画像の配置等の加工があり、008・011・014の `crops/` には同じ40枚から物体付近を切り出した画像があります。個別のファイルは先頭の画像IDで原画像と対応します。
- 015・016は[独立画像の出典](experiments/015/dataset/ATTRIBUTION.md)と[収納実験の素材一覧](experiments/016/MATERIALS.md)を参照してください。各素材の利用条件は出典ごとに異なります。
