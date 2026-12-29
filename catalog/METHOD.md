# カタログの見方と再生成

[総目次](README.md) ｜ [問いと比較方法](questions.md) ｜ [収納の設問](cases.md) ｜ [収録版と件数](receipt.json)

## 実用の目標から分析先を選ぶ

[10の指標](targets.md)は実験計画と検索仕様、[対応表](src/target_routes.tsv)を照合して生成します。暫定値と実測値は別に扱います。該当する表・抽出コマンド・注釈の不足を1行ごとに確認できます。例として、3候補で正しい経路と時刻まで分かるかを調べるには、まず写真での枠の順位を取り出し、同じ問いの個体・経路・時刻の参照が揃っているかを点検します。

~~~powershell
python -X utf8 catalog/query.py targets --where id=hit3 --columns name,calculation,sample,command,missing
python -X utf8 catalog/query.py --example rank-photo
~~~

## 問いから比較する行と列を取り出す

[問いごとの最初の比較](examples.md)では、各問いに対して原表・絞り込み・単位を指定しています。HTMLでは「問い」から「最初に比べる表」を開いて行を確認し、TSVで保存できます。以下のコマンドはカタログだけで利用できます。出力全体をファイルに保存する場合はPowerShell 7で `| Set-Content -Encoding utf8 結果.tsv` を末尾に加えます。

~~~powershell
python -X utf8 catalog/query.py examples --columns id,unit,n,selection
python -X utf8 catalog/query.py --example qwen --columns method,count,both,hit,reverse_only,failed,empty
python -X utf8 catalog/query.py --example gemma --columns method,count,both,hit,reverse_only,failed,empty
python -X utf8 catalog/query.py --example add --where "labels=primary_add|add_D"
python -X utf8 catalog/query.py --example shelf --where question=p03-where --columns condition,graph,status,found,first,full
python -X utf8 catalog/query.py --example nested --where group=item_inside
python -X utf8 catalog/query.py --example reuse --where left=011
~~~

- 単体比較の `count` は同じ画像群の枚数、`both` は指定した両端が出た画像数、`hit` は指定関係と向きが合った画像数です。`failed` や `empty` を除いて分母を変えると、失敗の多い方式に有利になります。
- 棚・部屋・机は、[重複を除いた回答](unique-answers.tsv)と[設問](cases.tsv)を設問IDで対応付けます。`found` は物品が1位、`found3` は上位3件、`guide` は案内あり、`first` は相手と関係までの最初の1段が一致、`full` は指定した経路が一致です。実写では指定区間以外の正しさは不明です。`needs_review` を誤案内確定にも成功にも含めません。[判定コード](../experiments/016/still_storage/metric.py)
- [例の指定](src/examples.tsv)と[取り出す手順](examples.py)は、引用する報告表のID、必須列、対象とする条件、重複、行数を検査します。[選択結果の索引](examples.tsv)にあるSHA-256は列名の配列と行の配列を順にまとめた配列をUTF-8のJSONにした値です。空白を付けずUnicodeをそのまま使います。`--example` は[表の値](example-rows.tsv.gz)と索引を照合してから絞り込みます。ブラウザーのTSV保存時だけ、数式に解釈されうる先頭記号にアポストロフィを付けます。

## 結果と根拠を照合する

[結果から探す](observations.md) では「検出」「方向」「収納」「時刻」「費用」などを選べます。検索版の「分析資料」では、実験番号・区分・着眼点を組み合わせて絞り、「原文を確認」で報告の該当行をオフラインで読めます。各欄はその資料の一例です。元の報告にある全ての結果は資料名から開けます。

~~~powershell
python -X utf8 catalog/query.py observations --where topic=方向 --columns study,kind,finding,url
python -X utf8 catalog/query.py observations --where series=015 --search DINO --columns study,finding
~~~

[選んだ行の記録](src/observations.tsv) は各分析項目と一対一です。ソースは収録版のGitの文書です。UTF-8で読み、1始まりの両端を含めて選択し、改行をLFで結び、末尾に改行を追加せずにSHA-256を計算します。検査は出典と本文の変更、記載した数字が選択範囲に含まれるかを確認します。数字の意味、分母、因果関係を自動で保証するものではありません。資料の更新で照合できなくなった場合は、元の見出しや表と照らして注記と範囲を再確認してください。

### 報告内の表から値を取り出す

「報告の表」で見出し、列名、セルの値を検索できます。各表の「この表をTSV保存」は表示している表の全行です。上部の「TSV保存」は検索に合った表の索引です。表計算ソフトで数式に変換されうる記号から始まる値には、ブラウザーで保存するときだけ先頭にアポストロフィを付けます。文字列やスコアの再分析には元の値を保つ次のコマンドが使えます。

~~~powershell
python -X utf8 catalog/query.py reports --where study=test --columns id,heading,fields
python -X utf8 catalog/query.py --report test-L13 --where 比較=QにDを追加
python -X utf8 catalog/query.py --report transfer-L9 --limit 2
~~~

[表の一覧](reports.md) は収録版のMarkdown文書内で、パイプ区切りの見出しと罫線があり、本文がパイプで始まる表が対象です。コードブロックは除きます。表の前後の注記は原文で参照してください。表の文字列は両端の空白を除き、記号やリンク、数値の表記を保持します。重複した列名がある場合、コマンドでは出現順に ` [1]`、` [2]` を付けます。ブラウザーで保存するTSVと `fields` は元の列名・列順です。

表のIDは資料ID、関連文書ならパスの照合値の先頭8桁、見出し行番号で構成します。原文の変更で行番号も変わるため、記録には `url` またはカタログの収録版を含めてください。SHA-256は表の見出しから最後のデータ行までをLFで結び、末尾に改行を加えないUTF-8の値です。

## 同じ画像で成功・失敗を分ける

[画像別比較](images.md) で同じ実験・同じ対象区分の2方式を選びます。画面の左右はいつでも変更できます。比較のURLには選んだ方式・指標・区分・画像IDが残ります。下の例は、004のQwen候補を共用した014のペア選択でGemmaだけが指定の向きと述語を回収した画像を出し、画像ごとの元記録に戻る手順です。

```powershell
python -X utf8 catalog/query.py --compare 014 dev40 choice_gemma choice_qwen --where result=left_only --columns image_id,subject,predicate,object
python -X utf8 catalog/query.py scores --where series=014 --where image_id=1d7929b66a611ea8 --columns method,both,hit,outputs,missing
python -X utf8 catalog/query.py early --where batch_id=014-13 --columns image_id,group,path,parent_record --limit 3
```

「初期の試行」の区分は実験・目的・フォルダー・モデル・方式・前段・生成上限から作ります。010の方向とIDの入替は区分内で比較します。CLIの `early` には保存ファイルの各行に `batch_id` を付けてあります。元データへの上書きは行いません。

- [収録元](src/early_sources.tsv.gz) のGitオブジェクトに [保存記録](src/early_records.tsv.gz) を対応させました。対象は001〜014の保存済みの判定・計測・記述などで、一つのJSONに複数の結果がある場合は分けています。同じ入力、同じ画像、同じ実行を示す複数の記録があります。行数は推論回数でも独立標本数でもありません。集計に使っていない起動ログも [ファイル一覧](files.tsv.gz) で確認できます。
- 014の抽出元はGitに収録したテキストを、記録時の改行も考慮してSHA-256で照合しました。元のハッシュと一致しなければ検査に失敗します。未完の記述と、そこからの抽出を行えなかった [38件](omitted.tsv) を独立した推論失敗として二重に数えないでください。
- 通常の再構築では収録元のGit IDと採点に必要なファイルを照合します。元の個別記録から全行を再作成して照合する場合は、次を使います。部分クローンの場合だけ、必要なGitオブジェクトの追加取得に `--fetch-sources` を付けます。GPUや公開ZIPを必要としません。

```powershell
python -B -S -X utf8 catalog/early_capture.py
```

## 実行時点と別の記録形式を区別する

[実行記録の版](versions.md)に同じ設定の新旧と、共通の集計ファイルがない結果の所在を示します。検索用HTMLの「実行記録」で「最新の記録」に絞ると、**収録した範囲内で**最後の記録が1設定につき1件残ります。最新の記録が手元だけにあるときは、その前の公開ZIPも表示します。

~~~powershell
python -X utf8 catalog/query.py runs --search household-common-v1 --columns source,utc,open,version,versions,latest,newest_archive
python -X utf8 catalog/query.py latest-runs --where record_type=events --columns study,evidence_path,archive
python -X utf8 catalog/query.py auxiliary --where kind=events --columns path,package,tasks,ok,failed,open
~~~

- 実行設定は `manifest.json` のファイル全体のSHA-256で識別し、収納のQA・引用指示などマニフェストを持たない実行は `config.json` を使います。名前が同じでも内容が異なるものは別です。設定が同じで日時の違う集計があれば、UTCの集計日時で順序を決めます。アーカイブが公開された順ではありません。[ZIPに入っている設定](src/archive_registrations.tsv)と[端末で記録した設定](src/workstation_registrations.tsv)を参照できます。
- [時点別](runs.tsv)の `source` と `path` は共通の `summary.json` の参照先です。`no-summary` の `path` は調査した場所を示します。実際の記録は `archive` と `evidence_path`、設定を収録したZIPは `registration_packages` で確認します。`newest_archive` は同じ設定で最後に記録された公開版です。`latest=1` の行が[設定別](latest-runs.tsv)です。共通の集計がないときは元の集計欄を横線として残します。
- [補助資料](src/archive_other.tsv)の `events` は公開されたタスク履歴の最終行をIDごとに取り、試行の終了記録と照合したものです。`finished` は処理が終了した数で、`outcome=failed` で終わったタスクを含む場合があります。`excerpt` は履歴の抜粋で、試行全体の照合はできません。`seal` は独自形式の完了記録が収録されていることを示します。予測の正しさ、全ファイルの内容、各モデルの新規実行までを保証するものではありません。同じ親実行に属する処理や再集計もあるため、実行記録の件数に足さないでください。

## 何を1件と数えるか

- **問い**は知りたい内容です。**分析資料**は一つの比較や診断のまとまりです。実験番号とは異なり、同じ資料が複数の問いに出てきます。たどる順番は編集上の推奨です。
- **文書**には計画、実測、未審査の記録、再集計、配布説明を含みます。主資料に付けた区分は読み始める目安です。「追試」には別の画像での再検証と、同じ保存データでの再現の両方があります。
- **実行記録**の1行は特定時点の集計です。同じ実行の途中版と後続版、親と個別計時、共通の検出を使う複数の判定を重複して足しません。
- **質問への判定**と、正解の物体・関係・時点・経路の数は別の単位です。1枚からいくつもの設問や候補枠が得られます。条件間の比較には同じ画像や収録、質問を対応付けて使います。

### データの重複と限界

1. 003〜014の多くと015の開発40枚は同じ画像を再利用します。開発8枚もその一部です。015の独立60枚と016の収納用品の別60枚は異なる評価です。指定の正例以外の辺を勝手に負例としません。
2. 収納24枚のうち実写16枚の参照は部分的な仮記録です。合成8枚の台帳と分けます。写真内の直接の相手が合ったこと、指定された経路全段が合ったこと、現在の現物を保証できることは異なります。
3. 収納の判定のうち検出専用4条件は、基本14方式の4条件と完全に同じでした。全24枚で元のグラフ96件、全36問で判定144件の一致を検査します。転用12方式を含めた **異なる26条件で936行** の [分析用判定](unique-answers.tsv) を優先してください。ほかの条件でも入力や検出候補を再利用しており、936独立例とはいえません。
4. 複数の視点、同じ動画の隣接コマ、質問の言い換え、再採点や事後修復を独立試行にしません。動画の判定では、質問時刻以後の情報が使えたかを必ず区別します。
5. 未実施、対象外、前段失敗、回答が打ち切られた場合、形式合格だが空の場合、位置や名称がずれた場合を分けます。実物の独立評価や人手審査の空欄はモデルの正誤に変換しません。[進捗](../experiments/PROGRESS.md) と [現物の確認票](../experiments/016/capture_plan/README.md) も参照してください。

## 検索版を使う

[HTMLを保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html) し、最近のChromeまたはEdgeで開きます。サーバーもPythonも不要です。選択中のタブが検索範囲です。複数の語は空白で区切るとすべてを含む項目に絞ります。「/」で検索欄に移動、Enterで先頭を表示。画面上の「TSV保存」は表示を絞った後の全行を書き出します。

- 「問い」でテーマを選び、最初の報告から原表と関連文書に進みます。「原表・データ」ではファイル名や表の列名でも検索できます。「全ファイル」ではGitの完全なパスとblobを検索できます。
- 「収納の設問」で参照と26条件の予測を切り替えます。参照には指定の経路または一覧に関係する枠を表示します。予測にはその条件の全候補を表示し、個々の枠を選べます。表示するのは保存済みの結果です。参照にない予測を自動的に誤り扱いしません。
- 原画像を見たいときは [panel-images.zip](https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-panel-20261222/panel-images.zip) を取得し、展開せずに画面で選択します。ZIPのSHA-256と各画像のSHA-256を確認してから、端末内だけで画像を表示します。ファイルは送信しません。36問で使った画像は24枚で、[出典](../reproduce/releases/evidence-panel-20261222.md) と各画像の表示条件を確認できます。
- 手元のリポジトリで画像を復元済みなら「手元で開く」で相対パスを使えます。単独で保存したHTMLでは「GitHub で開く」で収録時のコミットに移動します。表を開くときは `.gz` を展開する必要がある場合があります。GitHub上のHTMLファイル表示はソース表示です。
- 原画なしでも質問、回答、関係、枠の位置が分かります。画像の追加取得は任意です。静止画の一般評価・動画・収納24枚の外にある個別の確認画面や大きな資料には、[個別の復元手順](../reproduce/ARCHIVES.md) が必要です。

## 最小限の読み込みで分析する

リポジトリ直下でPython 3.11以降を使います。カタログの検索にモデルやGPUは使いません。Gitの原表を読む場合は [収録コミット](src/revision.txt) が手元に必要です。浅い取得で履歴が欠ける場合はリポジトリの履歴も取得してください。

~~~powershell
# 調べたいテーマを検索し、比較順とファイル名を得る
python -X utf8 catalog/query.py questions --search DINO --columns id,question
python -X utf8 catalog/query.py --guide add
python -X utf8 catalog/query.py routes --where question=nested --columns rank,study,primary

# 独立60枚で、DINO候補の置換・追加を同じ判定器で比較
python -X utf8 catalog/query.py --table experiments/015/replication/reports/test/contrasts.tsv --where view=first --where scope=all --where primary=1 --columns base,other,count,before,after,gain,loss,lower,upper

# 両端と有向関係の回収、失敗を条件別に見る
python -X utf8 catalog/query.py --table experiments/015/replication/reports/test/conditions.tsv --where view=first --where scope=all --columns condition,models,count,both,hit,forward_only,bidirectional,empty,failed

# 多段収納の実際の設問から元のグラフ・判定の行へ
python -X utf8 catalog/query.py cases --where scene=nested --columns question,medium,ja
python -X utf8 catalog/query.py answers --where question=p24-where --columns condition,graph_status,answer_status,path,line,graph_line

# 同一質問で条件と候補の出し方を比較する
python -X utf8 catalog/query.py --table experiments/016/still_storage/search/reports/current/cases.tsv.gz --where question=p24-where --where family=all --where policy=top1 --columns family,condition,outcome,target,first,full

# 合成3Dの倉庫で質問別の結果を見る
python -X utf8 catalog/query.py --table reproduce/inventory/render-v1/questions.tsv.gz --where scene=warehouse --where form=queries --limit 5
python -X utf8 catalog/query.py runs --search box-requery --columns source,path,utc,finished,tasks,open,ok
~~~

`--where` は列の完全一致、`--search` は部分一致で、複数指定時はANDです。該当行のない場合は見出しだけになります。原表の絞り込みは [登録された資料](tables.tsv) のうちTSV・CSV・JSONLとそのgzip形式に対応します。複雑なJSONは対応する報告内の定義を確認してください。

## 機械可読の索引

|ファイル|キーと用途|
|---|---|
|[問い](src/questions.tsv)・[資料](src/studies.tsv)・[対応](routes.tsv)|`question → rank → study`。最初に読む資料と実験番号を引く。文書とデータのリストは空白区切り|
|[文書](docs.tsv)・[主要な原表と資料](tables.tsv)|報告・関連文書の正確なパス。CSV/TSVは見出しを除く行数と列、JSONLは行数と先頭のキー。Git上の3 MB未満の表が対象。空欄相当の `-` は未計測|
|[全ファイル](files.tsv.gz)|収録時のパス、Git blob、サイズ、対応資料。`document` と `direct` は明示した対応。`pattern` は[実験名や保存場所の規則](src/file_routes.tsv)による分類。`directory` と `series` は近くの資料や実験全体を案内するだけで、個々のファイルがその分析で使われた保証はない|
|[代表結果・前提](observations.tsv)|`study` は資料ID、`topic` は着眼点。`finding` は要約、`path`、`first`、`last`、`url` が根拠、`questions` は関連する問い|
|[報告本文の表](reports.tsv)・[本文行](report-rows.tsv.gz)|`id` と `report` で対応。`fields` と `cells` は順序を持つJSON配列。`line` は元のMarkdownの1始まり行番号|
|[抽出方法の重複](sampling.tsv)|TUM・EgoViz全14本の各コマを6選択法で照合。`clip=all` は小計または全体。対応する[元のコマ](members.tsv.gz)は `cohort=tum-all` または `cohort=ego-all` で選択|
|[画像群](cohorts.tsv)・[重複](overlap.tsv)・[入力明細](members.tsv.gz)|[画像の再利用](cohorts.md)を調べる。`cohort` と `source` と `row` が出典の行。`sha256` は元の画像ファイル、`crop_sha256` は切り出しファイル、`rgb_sha256` は復号した画素の照合値。未取得を `-` で示す。公開ZIPからは[追加視点54枚](src/extra_views.tsv)、[再訪160枚](src/retakes.tsv)、[動画検索3,089枚](src/video_frames.tsv)を抽出。元の配布名は順に `016-render-views`、`016-inventory`、`016-retrieval`。取得していない種類の照合値は群別の種類数を0とし、交差表では `-` とする|
|[収納の設問](cases.tsv)・[重複除外](unique-answers.tsv)・[全掲載行](answers.tsv)|`question` と `condition` で対応付ける。後者は `family` も必要。`duplicate_of=all` は再掲。`line` と `graph_line` はそれぞれの圧縮JSONLを展開したときの1始まりの行番号。`answer` は保存時の判定オブジェクト|
|[実行一覧](runs.tsv)・[公開分](src/archive_runs.tsv)・[手元の固定記録](src/workstation_runs.tsv)|実行別の `summary.json` を時点とハッシュで区別。公開ZIPの行は `source` から [配布一覧](packages.tsv) の `package` に結合|
|[ZIPの検査記録](src/archive_indices.tsv)・[配布一覧](packages.tsv)|公開ファイルと展開時の大きさ、リリース、グループ、SHA-256。グループ間で同じZIPを参照するため重複に注意。関連ZIPは手順全体の依存一覧とは異なる|
|[条件・対照](conditions.tsv)・[画像別の行](condition-images.tsv.gz)・[検証目的](goals.tsv)|当時の状態、実際の対象、比較可能な組、元の出力へのリンク。[分母の説明](conditions.md)を参照|
|[過去の条件台帳](../reproduce/inventory/evidence-field-order-20261226/conditions.tsv)|015の717行・016の501行。当時の計画と状態を参照するための固定版。後続の進捗を遡及して書き換えない|

### 条件と試行の照合

[条件から探す](conditions.md)では、015の画像別の行、対象の選定、元の試行、当時の判定を分離します。016は判定06の状態を保存し、後続の小規模試験の対象と照合できた範囲を別に示します。検証目的への案内は[手動で対応付けた表](src/goal_routes.tsv)を元にしています。

- **通常の閲覧と再集計**　小さな[選択出力の索引](src/selected_outputs.tsv.gz)と当時のGitの表を照合します。`catalog/build.py --check` で画像の重複、対照との共通部分、前段失敗を含む件数、元台帳との対応、生成物を確認できます。質問や同じ条件に参照された回数を推論回数に加えません。
- **配布物からの再確認**　[照合コード](condition_proof.py)は下記13 ZIPを展開せずに読みます。各ZIPと使用箇所のSHA-256を確認し、登録ハッシュと入力からリクエストのハッシュを再計算します。対応したイベント、選択された試行・出力、直接のサービス応答があればそのハッシュも照合します。別処理の親や全中間生成物の意味的な正しさは個別の追試で確認します。
- **追加・更新**　新しい台帳を採用したときだけ検証対象と件数・文書・テストを見直し、保守者が `condition_proof.py` に `--write` を加えて索引を更新します。進行中の実験を理由に過去の台帳を変更する必要はありません。

~~~powershell
$packages = @("015-diagnostics","budget-dev8-v1","budget-test-v1","smoke-v1-records","smoke-v1-raw","dev8-v1-records","dev8-v1-raw","dev40-v1-records","dev40-v1-raw","test-v1-records","test-v1-raw","test-extra-v1-records","test-extra-v1-raw")
python -S reproduce/estimate.py @packages
python -S reproduce/restore.py --download-only @packages
python -S -X utf8 catalog/condition_proof.py --archives .local/downloads
~~~

### 前段の入力・応答から画像別の処理を検算する

[実験015の推論の比較](inferences.md)は [trace_capture.py](trace_capture.py) を使って、上記の13個と切り出し5個の計18個の公開ZIPから構築します。追加のZIPは次の手順で取得できます。表を閲覧するだけの場合は不要です。

~~~powershell
$crops = @("smoke-v1-crops","dev8-v1-crops","dev40-v1-crops","test-v1-crops","test-extra-v1-crops")
python -S reproduce/estimate.py @crops
python -S reproduce/restore.py --download-only @crops
python -S -X utf8 catalog/trace_capture.py --archives .local/downloads
~~~

- ZIP全体の照合値、登録設定、履歴の順番、依頼と処理結果、応答と切り出しの参照先を確認します。組み立て前の履歴だけでは省かれる入力もあるため、依頼の `dependencies`、前段失敗理由の参照、集計時の親、実行をまたぐ応答の参照も調べます。別実行から再利用した応答は親実行の照合値を検証し、親子の依頼と結果を照合します。
- `trace_capture.py --write` は元の実験台帳か配布物が変わった場合だけ使います。通常の再構築は [依存関係の表](src/dependencies.tsv.gz) の照合値と構造を確認し、各画像から依存する処理を一度ずつたどります。未選択画像では推論を数えません。失敗した参照元も使用記録として数えます。
- `call_steps` は保存されたモデル処理の集合です。モデルや要求内容が一致する別の試行は別件です。異なる条件同士を比べるときは対象を共通画像にそろえ、集合の共通部分を取ります。同じIDを使う別処理、1つのグラフを複数の観点で集計した場合を区別できます。
- 履歴に記録されたつながりから分かるのは入力と結果の対応です。記録されなかった参照や未採用の全試行は自動補完しません。各入力が最終回答を変えたかは、該当する比較実験の採点から判断します。

### 実行の所在と件数を解釈する

- Gitの収録対象は指定コミットの `experiments/` と `reproduce/` 配下全体です。空の記録用テンプレートと索引自身は対象から外しています。001〜014は各実験の保存ファイル、015・016はこれに加えて実行台帳や公開ZIPをたどれます。全ファイルのうち分析の入口として選んだものが原表・資料の一覧です。
- 配布ZIPの全 `index.json` の件数と展開サイズを確認し、共通スキーマの `summary.json` を内容の照合値から読みました。同名でも内容の違う記録は残します。計時の `conditions/` は親集計に含まれる個別実行です。ZIPにこの形式の集計がなくても、画像や別形式の結果が入ることがあります。
- 作業端末の015・016の標準実行先と各補助試験の `runs/` を調査しました。実行設定と共通集計のSHA-256が両方とも同じ場合、[実行一覧](runs.tsv) では公開側を優先して1件にまとめます。`summary_packages` は同一の集計を含むZIPをバイト数の小さい順に示し、先頭を `source` と `archive` に採用します。`linked_studies` は複数の保存場所から得た関連項目を重複なく残します。全収録先は [ZIP別の一覧](src/archive_runs.tsv) にあります。設定または集計が違えば別の記録で、設定と日時が同じなのに集計が異なる場合は検算を止めます。`local` は同じ集計の公開を確認できなかった時点の記録です。`no-summary` は実行設定があり共通集計がない記録です。これだけで失敗、停止、未公開のいずれも断定できません。ローカルの重み、画像キャッシュ、全ログや任意の一時ファイルを網羅したものではありません。
- `tasks` は論理要求数、`attempts` は実試行数です。`finished`、`reused`、`upstream_failed`、その他の状態 `open` の和が論理要求数です。別の軸で `ok`、`invalid`、`truncated`、保留を含む `other` の和も同じです。二つの軸を合算しません。公開集計が一致しても、外部モデルやライセンス付き元動画が同梱されている意味ではありません。

### 軽量に取得して検査する場合

公開版には写真や推論の生データもあります。文書・索引と検算に使う原表だけなら、次のように取得できます。初回の検査で `--fetch-sources` を指定すると、不足する原表をまとめて取得します。リポジトリ全体のダウンロードは不要です。

~~~powershell
git clone --no-checkout --depth 1 --filter=blob:none https://github.com/TakashiSasaki/SceneGraph.git SceneGraph-catalog
Set-Location SceneGraph-catalog
git sparse-checkout set --no-cone '/catalog/' '/README.md' '/reproduce/inventory/evidence-field-order-20261226/conditions.tsv'
git checkout --detach HEAD
$rev = (Get-Content -Raw catalog/src/revision.txt).Trim()
git fetch --depth 1 --filter=blob:none --no-tags origin $rev
python -B -X utf8 catalog/build.py --check --fetch-sources
python -B -X utf8 catalog/test_catalog.py -q
~~~

Gitの部分取得では全パスとGit blob IDを収録時のツリーに照合します。原表と文書の読込時には内容とサイズも照合し、それ以外のサイズは公開した集計値を用います。`--fetch-sources` を省略すると入力が欠けている場合は停止します。大きな画像を含む全ファイルのサイズをGitから改めて算出する場合や、新しい収録版を作る場合は完全なリポジトリを使用します。

## 実験015のグラフを枠と矢印から照合する

[画像別の表示と分析例](graphs.md)で、元と同じ判定、正しい向きのみ、両方向、逆向きのみを切り替えます。[画像別の採点](scores.tsv.gz)と[方式別の採点](score-methods.tsv)の `forward_only`、`both_directions`、`reverse_only` は015だけが対象です。基本36方式のグラフを配布データから再抽出するには4個のZIPを使います。

~~~powershell
$graphs = @("smoke-v1-records","dev8-v1-records","dev40-v1-records","test-v1-records")
python -S reproduce/restore.py --download-only @graphs
python -B -S -X utf8 catalog/graph_capture.py --archives .local/downloads
~~~

- [抽出処理](graph_capture.py) は4つのZIPをSHA-256で確認し、処理済み応答の照合値、試行ID、物体数、関係数を確認します。[中間データ](src/graph_selected.jsonl.gz)は必要なラベル・枠・関係・参照元を抽出したものです。全文や判定の根拠は元の応答から取得します。
- [再集計](graph_index.py) は枠の重なりと[同義語](../experiments/003/config.json)から両端を照合し、参照元の処理がグラフの入力だったことを確認します。同じ対象を指す候補が複数ある場合も別々のIDで残します。最良の候補、重なり、全一致候補、正解の辺と方向は元の採点結果と一致する必要があります。
- 3,913グラフの延べ35,249物体は候補集合ごとにまとめました。11件の前段失敗のうち5件では別の方式の同一候補集合から枠を表示できます。このときもグラフの未生成を明示します。根拠のない辺は補いません。
- [持ち出し用のHTML](local_photos.py) では、開発40枚と独立60枚についてJPEGのハッシュを照合し、写真のタイトル、提供者、出典、利用条件を表示します。画像を外部へ送る処理はありません。元画像に枠を焼き付けず、表示時に重ねます。作成後に `--check` で再検査できます。

## 実験016の出力を画像ごとに照合する

[記録と未出力の一覧](records.md)では、1行を「同じ登録内容・方式・入力」の組として扱います。公開した時点が複数ある場合は、登録のSHA-256でまとめ、最も新しい公開版を選びます。手元で続けている作業にはその後の記録がある場合があります。最新の登録状況は[実行記録](versions.md)も確認してください。

- [画像別の記録](record-images.tsv.gz)の `method` は方式、`status` は最終記録の状態、`form` は内容です。入力名や時刻が違う同一ファイルを調べるには `image_sha256` を使います。元画像と切り出し、再エンコード後の画像は別の値になり得ます。
- `package` と `file` で最終記録のZIPとファイルを選び、`line` は1始まりの行番号です。`output_package` と `output_path` は個別の処理結果です。`output_sha256` は保存したファイルのバイト列、`record_sha256` はJSONをキー順・余分な空白なしのUTF-8で表現した値です。前段の失敗により実行されなかった場合、個別の処理結果はありません。
- 1件の確認は[取り出し例](records.md)を使います。ZIP全体を照合する場合は `reproduce/restore.py` の `--verify --offline` を使います。1件の読み出しでは、そのZIPの索引と該当するファイルの照合値を検査します。
- 画像別一覧に採点結果は入れません。ノードや辺があること、物品を正しく同定できたこと、所在を探し出せたことは、それぞれ別の指標です。実行別のリンクから、元の設問や評価に移ります。

全ZIPを手元にそろえて実行する場合は下のコマンドで、保存した照合結果を再検証できます。通常のカタログ表示・再構築にはこのダウンロードは不要です。

~~~powershell
python -B -S -X utf8 catalog/record_proof.py --archives .local/downloads --hash-zips
~~~

[検証プログラム](record_proof.py)は公開ZIPの索引から、画像別予測・出力状態・再検索の状態のある実行を選択します。登録、計画、タスク履歴、選択された処理の要求ハッシュと応答ファイル、書き出された行を照合します。前段失敗で応答がない場合も記録し、出力枠の重複や集計値の不一致では停止します。集計後の履歴が出力枠に及ぶ場合も停止します。公開版を追加したときは、`capture.py --archives` でZIP索引を更新した後に `record_proof.py` に `--write` を付け、[照合結果](src/record_proof.json.gz)を更新してから再構築します。

## 再構築と更新

~~~powershell
# 保存した時点を検査。元の実験ファイルを書き換えない
python -B -X utf8 catalog/build.py --check
python -B -X utf8 -m unittest discover -s catalog -p "test_*.py"
# HEADに新しい実験ファイルが入ったかも確認
python -B -X utf8 catalog/build.py --check --current
~~~

標準ライブラリとGitだけを使います。検査はGit上の固定版と収録済みの小さな台帳から再現できます。公開画像やZIPをすべて取得する必要はありません。`receipt.json` のgzip出力のハッシュは展開した内容を対象にします。HTMLは埋め込んだ圧縮部分を展開してからそれ以外の部分とともに照合します。

新しい実験を取り込むときは、結果を先にコミットし、追加された報告・原表を `src/studies.tsv` と `src/questions.tsv` に関連付けます。各文書の登録先は一つにして、必要なだけ複数の問いから参照します。実行名と配布ファイルの分類は [実行の対応](src/run_routes.tsv) と [ZIPの対応](src/zip_routes.tsv) を確認します。

~~~powershell
# 新しい公開データを含むZIP一式がある場合。--write を外すと照合だけ
python -B -X utf8 catalog/capture.py --archives .local/evidence --hash-zips --write
python -B -X utf8 catalog/journal_check.py --archives .local/evidence --write
python -B -X utf8 catalog/server_capture.py --archives .local/evidence --write
python -B -X utf8 catalog/record_proof.py --archives .local/evidence --write
# 元の実行端末で、手元の実行状態も更新したい場合だけ
python -B -X utf8 catalog/capture.py --local --write
python -B -X utf8 catalog/build.py --refresh HEAD
python -B -X utf8 catalog/build.py --check --current
~~~

実行中の台帳は記録時刻が揃わないことがあります。新しい集計は公開用の固定版と比較し、差がある場合にどちらを分析するか決めます。過去のカタログの版はGitのコミットでたどれます。

## 処理時間と集計後の変化を調べる

[試行時間と履歴末尾](journals.md)は公開ZIPに共通形式の集計がある実行を対象にしています。通常の閲覧にはダウンロードや再推論は必要ありません。[収録された各集計](src/archive_runs.tsv)を対応するZIPと突き合わせるには、次を実行します。

~~~powershell
python -B -S -X utf8 catalog/journal_check.py --archives .local/downloads --hash-zips
python -B -S -X utf8 catalog/server_capture.py --archives .local/downloads --hash-zips
~~~

[検算コード](journal_check.py)が索引のハッシュ、参照したタスク・試行ファイルの長さとハッシュ、イベントの連番を照合します。集計ファイルが指すイベント数までのタスク状態と出力内訳を再構成し、その後も最後のイベントまで読みます。完了と再利用の記録は、選択した試行の開始・終了、元タスク、結果を確認します。途中で終わった試行には時間を補いません。[終端の記録](src/journal_ends.tsv)と[工程ごとの原表](src/journal_stages.tsv)に、配布ファイルや実行の設定を[対応付け](journal_index.py)ています。

過去の `summary.json` を修正せず、`runs.tsv` は集計時点を保持しています。計時の比較は `timings.tsv` の `selected=1` から始めてください。`duration_s` を記録していない終了試行は `ends` に含み、`measured` からは除いています。別の設定で過去の処理を取り込んだ場合など、実行間の試行の独立性は保証されません。装置の稼働率・待ち時間やモデルの起動回数は、この表だけでは推定できません。

## 共通の実行リストとログを照合する

[実行予定](queue.md)では、[実験015・016の登録コマンド](../experiments/development-01.txt)を1始まりで数えます。単独で起動した実験、過去の実験、追試は別に[実験番号](README.md#series)や[実行記録の版](versions.md)から引けます。各行の `question` と `study` は[対応規則](src/queue_routes.tsv)で選んだ分析の入口です。実行予定から精度や実行時間を補完しません。

- [工程](queue.tsv)は実行器が読む引数、Gitに記録した実行スクリプトのバイト列、[実行器](../experiments/dispatch.py)の別名表から実行キーを再計算します。別名表は構文木から読み、実験を起動しません。`errors_same_key` は同じキーで記録された非ゼロ終了だけを数えます。
- [開始と終了](queue-attempts.tsv)は公開した `dispatch-*` のイベント（工程1〜471）と、[工程472から次の工程の直前の停止まで](../reproduce/inventory/direct-replies/tum/closed/dispatch.json.gz)を時系列に並べます。行番号は各ZIP内の `events.jsonl` または `git-tum-472` の `events` で1始まりです。後者の圧縮JSONには同一ログに追記された2回分の標準出力・エラーと、履歴とログのSHA-256も含みます。開始と終了の時刻・キー・コマンド・PID・ログ名・終了値を検査します。`match` は現行予定と同じキーの `exact`、同じ引数でキーが異なる `other_key`、コマンドが異なる `other_command` に分けます。キーには実行スクリプト以外の全依存先の版は含みません。
- [停止や待機の記録](queue-events.tsv)は処理回数に加えません。[分類別の経過秒](queue-groups.tsv)は成功した処理の経過秒を合計したものです。別の機会に行われた再推論の時間や、共有した入力ごとの計算時間は[試行の記録](journals.md)で確認します。

`runs.tsv` の `source=local` は集計の取得元、`archive` と `newest_archive` はZIP内の収録状況を表します。`tum-k2-v1` の最終集計はGitに収録し、展開後のSHA-256で `evidence_sha256` と照合します。

工程472は[記録の照合手順](../reproduce/inventory/direct-replies/tum/closed/README.md)で点検します。工程1〜471を配布ZIPから点検する場合は、[全ZIPの一覧](packages.tsv)のうち `dispatch-` で始まるファイルを同じフォルダーにそろえます。次のコマンドは圧縮ファイルのSHA-256と全ログ内容を照合し、配布した[履歴と索引](src/queue-proof.json.gz)を再構築して比較します。通常の検索・カタログ検査にはZIPは不要です。

~~~powershell
python -B -X utf8 catalog/queue_capture.py --archives .local/evidence
~~~

公開ログを追加したときは、保守者が `capture.py --archives` で索引を更新した後に上のコマンドに `--write` を付けます。新しいプログラムがどの問いにも該当しない場合や、複数の分類に当てはまる場合は、対応規則を直してからカタログを更新します。

## サーバーの起動待ち、応答中のGPU使用率、交代の間隔を調べる

[起動記録の比較](servers.md)は実験015と016で公開されたQwen・Gemmaの起動単位の集計です。起動時刻をそろえて選ぶには [servers.tsv](servers.tsv) の `start` と `stop` を使います。時刻は UTC、`ready_us` と `service_us` はマイクロ秒です。実行の長さ別の集計は、[箱の8枚までの固定範囲](../reproduce/inventory/server-times/README.md)と[公開済みの範囲全体](server-bands.tsv)を区別してください。

~~~powershell
python -B -X utf8 catalog/query.py --example server-load
python -B -X utf8 catalog/query.py --example gpu-use
python -B -X utf8 catalog/query.py --example handover
python -B -X utf8 catalog/query.py servers --where name=box-anchor-v1 --columns family,stage,server_s,ready_s,startup_pct,samples,mean_gpu
python -B -X utf8 catalog/query.py server-gaps --where group=same_run_switch --limit 5
python -B -X utf8 catalog/query.py gpu-readings --where part=between --where stage=D --limit 5
~~~

- `server_capture.py` は許可したアーカイブの索引と、起動時刻、受付開始、停止時刻、GPU観測ログのハッシュを検査します。`--hash-zips` を使うと各ZIPを丸ごと照合します。
- 同じ設定の古い公開版に含まれる起動は、IDと開始・受付・停止の各内容を照合して最新の登録と1回だけ対応付けます。GPU観測は同じ登録で同じ時刻の重複を除きます。全体の分類は [server-parts.tsv](server-parts.tsv)、対応するログは [GPU記録別](src/server_monitors.tsv)と[行番号別](src/server_segments.tsv)です。異なる登録で同時に採取した標本は別の観測として残します。
- `serving` は同じ登録の受付から停止まで、`startup` は同じ登録のプロセス開始記録から受付前まで、末尾の `-other` は同時期に別の登録が採取した標本です。`between` はGPU設定の停止後から次の起動前、`outside` は最初の起動前か最後の停止後です。全体の使用率は観測の頻度に影響されます。観測がない欄の `-` を数値の0で補完しないでください。

## 直下の物品一覧と、閉じた箱への主張を調べる

[収納先の判定を分解した表](inventory.md)は、[元の採点規則](../experiments/016/still_storage/metric.py)で保存した `objects.matched` の対応と生成した辺を使います。照合は画像、方式、設問、物品の組です。直下の物品に対する判定は枠の位置を基準とします。品名も一致したかを調べるには各原表の `typed` が別途必要です。

~~~powershell
python -B -X utf8 catalog/query.py --example contents
python -B -X utf8 catalog/query.py --example inventory-edge
python -B -X utf8 catalog/query.py --example opaque
python -B -X utf8 catalog/query.py inventory-items --where question=p05-list --where condition=R3-Q --columns member,pred_member,pred_anchor,reason,reverse,other
python -B -X utf8 catalog/query.py inventory-answers --where question=p18-list --where condition=R2-geo
python -B -X utf8 catalog/query.py opaque --where question=p16-opaque --where reason=no_claim
~~~

[一覧明細](inventory-answers.tsv)の `path` と `line` が採点記録、`graph_path` と `graph_line` が元グラフのファイルと1始まりの行番号です。どちらも展開後の JSONL を指します。[1品ごとの接続](inventory-items.tsv.gz)は次の順に分類し、一つの品を1回だけ数えます。

1. `no_graph` は打ち切りや前段失敗などでグラフを使えなかった対象です。
2. `both_missing` は両方の枠がなく、`anchor_missing` は収納先、`member_missing` は物品の枠がありません。
3. 両方があれば物品から指定収納先に辺があるものを `linked`、その向きの辺がなく逆向きにだけあるものを `reverse_only`、それもなく別の相手に向かうものを `other_parent`、残りを `unlinked` にします。複数あるときは `forward`、`reverse`、`other` の列に残します。

集合F1は一覧を返した範囲での集計です。正しい接続が0件の場合と、回答が得られないため計算できない場合の `-` を区別します。実写の範囲外の物品や、内箱の中身はこの一覧の分母に含めません。
