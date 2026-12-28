# 結果から探す

[問いから選ぶ](questions.md) ｜ [画像の重複](cohorts.md) ｜ [全項目の表](observations.tsv) ｜ [収録した版 1263e61e](https://github.com/TakashiSasaki/SceneGraph/tree/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90)

各項目から、分析の手掛かりになる一つの結果や前提を選びました。元の表を開くには資料名を、根拠の行を読むには右端を選びます。

数字の単位は写真、画像中の物体、質問、応答など、資料によって異なります。1枚に正例を1件だけ指定した実験では、ほかに返した辺の正しさは未確定です。未審査、撮影計画、配布範囲の説明も区別して載せています。

[検出 12](#metric-1) ｜ [候補 11](#metric-2) ｜ [品名 5](#metric-3) ｜ [関係 18](#metric-4) ｜ [方向 10](#metric-5) ｜ [収納 12](#metric-6) ｜ [個数 7](#metric-7) ｜ [時刻 10](#metric-8) ｜ [順位 9](#metric-9) ｜ [動作 2](#metric-10) ｜ [追跡 6](#metric-11) ｜ [不在 3](#metric-12) ｜ [文字 5](#metric-13) ｜ [視点 1](#metric-14) ｜ [可視性 2](#metric-15) ｜ [合意 3](#metric-16) ｜ [形式 14](#metric-17) ｜ [費用 9](#metric-18) ｜ [重複 2](#metric-19) ｜ [対照 2](#metric-20) ｜ [追試 11](#metric-21) ｜ [利用法 5](#metric-22) ｜ [設計 4](#metric-23) ｜ [記録 4](#metric-24) ｜ [未審査 3](#metric-25) ｜ [保留 2](#metric-26) ｜ [配布 1](#metric-27) ｜ [段階別 1](#metric-28) ｜ [候補の重なり 1](#metric-29) ｜ [同点と順位 1](#metric-30) ｜ [語彙の範囲 1](#metric-31) ｜ [出力の中身 1](#metric-32) ｜ [物品と収納先 1](#metric-33) ｜ [候補と規則上の判定 1](#metric-34) ｜ [過去の観測 1](#metric-35) ｜ [再確認の内訳 1](#metric-36) ｜ [親の推定 1](#metric-37) ｜ [同一の質問と履歴 1](#metric-38) ｜ [再構成の範囲 1](#metric-39) ｜ [質問時刻の影響 2](#metric-40) ｜ [再計算 2](#metric-41) ｜ [撮影枚数 1](#metric-42) ｜ [立ち上げの影響 1](#metric-43) ｜ [物品の検出 1](#metric-44) ｜ [収納先 1](#metric-45) ｜ [所在と中身 1](#metric-46) ｜ [処理時間 1](#metric-47) ｜ [反復の検知 1](#metric-48) ｜ [関係を生成できた画像 1](#metric-49) ｜ [物品名と時刻 1](#metric-50) ｜ [親を選べない出力 1](#metric-51) ｜ [箱の60枚での関係生成 1](#metric-52) ｜ [再判定と検索の1位 1](#metric-53) ｜ [写真を1枚ずつ外す 1](#metric-54) ｜ [再利用と新規要求 1](#metric-55) ｜ [Qwenの直接生成とDINO単体 1](#metric-56) ｜ [Gemmaの直接生成と親の誤り 1](#metric-57) ｜ [候補をQwenで選び直した場合 1](#metric-58) ｜ [合成図での発見と収納先検索 1](#metric-59) ｜ [3Dの物品と収納先を14方式で比較 1](#metric-60) ｜ [別方向から追加撮影したときの検出 1](#metric-61) ｜ [755枚の画像で異なる応答と一致を照合 1](#metric-62) ｜ [TUMの先頭329枚でQwenが生成を終えられなかった理由 1](#metric-63) ｜ [TUMの追加コマでの直接生成 1](#metric-64) ｜ [日用品の再判定の出力上限 1](#metric-65) ｜ [TUMの同じ写真で物体や関係が残るか 1](#metric-66)

<a id="metric-1"></a>

## 検出

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験013　[Gemma 4 E4B・Qwen・DINO の枠を比較](series/013.md#three)|開発|選定した2物体がそろったのは40枚中Gemmaで20枚、Qwenで34枚、DINOで28枚。|[原文 3〜11行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/013/RESULTS.md?plain=1#L3-L11)|
|実験015　[Grounding DINO 単独の検出とグラフ化](series/015.md#dino)|開発|開発40枚で標準の両端検出は28枚。検出閾値0.20で29枚に増え、不在注釈に反した組も3/7から6/7に増加。|[原文 9〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/DEV40_DETECTOR.md?plain=1#L9-L18)|
|実験015　[タイル追加で正しい両端を失う原因](series/015.md#tile)|診断|独立60枚のDINOで全景57枚、タイル併用52枚で両端が一致。除外と補正を加えた事後診断では57枚。|[原文 1〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/replication/TILE_REPLAY.md?plain=1#L1-L14)|
|実験016　[棚・箱・本の実写56枚で DINO の検出を比較](series/016.md#photos)|開発|56枚でQwenの形式等は全件正常だが対象種は0枚。従来DINOは52/127枠に一致し、明示不在の38/42組にも出力。|[原文 7〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/objects_transfer/RESULTS.md?plain=1#L7-L17)|
|実験016　[別の実写60枚でも検出方法の順位が保たれるか](series/016.md#replica)|追試|新60枚でSからS+Tに替えると個別枠一致は101→103/180件。明示不在への出力は両方とも35/40組。|[原文 11〜20行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/objects_replica/comparison/reports/REPORT.md?plain=1#L11-L20)|
|実験016　[候補を絞ると何を失うか、名称欠落を救えるか](series/016.md#inventory)|診断|収納用品56枚でQwenに10語を添えると種類と位置の一致が0→29/127件、明示不在に出したのは2/42組。|[原文 9〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/objects_transfer/inventory/README.md?plain=1#L9-L18)|
|実験016　[Qwen・Gemma の列挙で DINO の物品候補を絞る](series/016.md#fusion)|再集計|DINOの単語別候補とGemmaの和集合では種類と位置の一致が68→84/127件。明示不在への出力は37/42組のまま。|[原文 9〜20行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/objects_transfer/inventory/fusion/README.md?plain=1#L9-L20)|
|実験016　[実写の倉庫ラックでコンテナ・パレットの位置と個数](series/016.md#rack)|開発|倉庫の6枚で標準条件を比較。位置だけなら共通語彙で5件、物流語彙で11件、単語別で30件が一致。|[原文 1〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/rack_eval/reports/gpu/REPORT.md?plain=1#L1-L15)|
|実験016　[合成3Dの8場面24配置で物品・収納履歴を評価](series/016.md#synthetic)|合成|合成144枚で可視物品1,906件。閾値0.30→0.20で位置一致は761→1,193件、種類込みの再対応は224→240件。|[原文 7〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/measurements/ALL_3D.md?plain=1#L7-L14)|
|実験016　[Gemma 座標との融合、再実行、壊れた応答の救済](series/016.md#render-plus)|診断|入れ子6枚で不正終了したGemmaの生の枠を使う診断。DINO単体とGemma優先の和集合で位置一致は47→50/72件。|[原文 1〜19行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/render3d_eval/reports/fusion-r22-v1/REPORT.md?plain=1#L1-L19)|
|実験016　[撮り直しで変わったのは視点か物の配置か](series/016.md#revisit)|合成|合成160枚のうち初めの48枚は元の試験と共通。閾値を下げると物品の位置一致は517件増え、種類込みでは23件増加。|[原文 1〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/revisit/RESULTS.md?plain=1#L1-L17)|
|実験016　[物品列挙・局所検出・関係確認を分けた段階方式](series/016.md#stage)|合成|6枚でDINOの単語別・低閾値は位置69/72件、名称11/72件。Qwenの物品列挙は位置66件、名称15件。|[原文 7〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/stage_audit/RENDER_RESULTS.md?plain=1#L7-L18)|

<a id="metric-2"></a>

## 候補

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験015　[関係を含む句を DINO に与える効果](series/015.md#phrase)|開発|DINOで両端がそろった28枚のうち、6組の候補内に対象がある写真はV02の関係候補を優先すると3→22枚。|[原文 7〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/phrase_diagnosis/SPATIAL_RESULTS.md?plain=1#L7-L16)|
|実験016　[実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames)|進行中|箱を運ぶ動画でDINOの候補が出たのは10問中、毎秒19枚で6問、和集合60枚で7問、全570枚で8問。|[原文 5〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/frame_mix/README.md?plain=1#L5-L17)|
|実験016　[段階認識で再分割の深さを変える](series/016.md#depth)|診断|実写1枚でGemmaの再分割上限を0→2にすると候補は6→45個、打ち切りは1→3件、上限で未解決の領域は両方2件。|[原文 1〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/frame_stage/depth/RESULTS.md?plain=1#L1-L12)|
|実験016　[日本語の質問から I5 再確認用のコマへ](series/016.md#bridge)|設計|I5再確認の範囲を決める720通り。DINO候補をQwenで確認した起点では10件、Gemmaで確認した起点では12件で範囲確定。|[原文 1〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/i5_bridge/README.md?plain=1#L1-L15)|
|実験016　[同じ映像で名称・属性・親・時刻の索引を比較](series/016.md#indexes)|再集計|TUMの各1コマを使った60問で、DINO確認後に候補があるのはQwenで10問、Gemmaで12問。親付きは各0問、1問。|[原文 12〜23行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/index_compare/README.md?plain=1#L12-L23)|
|実験016　[連続撮影の予備試験と隣接・支持・項目順](series/016.md#baselines)|開発|TUMの60問でDINOと幾何規則の候補提示は15問、先頭に親ありは1問。在否や経路の正否は別途確認。|[原文 5〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/measurements/PILOT.md?plain=1#L5-L15)|
|実験016　[判定回数を揃えて物品と親を同時提示](series/016.md#grouping)|再集計|DINO併用で正しい親箱を選択肢に戻せた追加5件は、同じ写真の同じボトル。関係の正答は別の確認が必要。|[原文 5〜11行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/grouping/RESULTS.md?plain=1#L5-L11)|
|実験016　[R5 の語彙・再分割・閾値が中身に与える影響](series/016.md#proposals)|診断|Gemma R5で再分割を0→2段にすると候補は12,196→67,285件。中身の位置は両方20件一致、種類込みは1→5件。|[原文 11〜20行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/proposals/README.md?plain=1#L11-L20)|
|実験016　[親候補の並べ方と抑制で判定の機会が変わるか](series/016.md#layout)|診断|GemmaとDINOのR5で関係66本のうち両端の位置一致は62本。登録方式で同時に判定に提示されたのは4本。|[原文 15〜22行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/stage_audit/PARENT_CONTEXT.md?plain=1#L15-L22)|
|追試・追加分析　[Qwen・Gemma・DINO の単独と全7組で検出](series/reproduce.md#seven)|追試|実写16問でDINOとQwenを組み合わせると両端を検出できたのは7→9枚、両方が選択肢に入ったのは6→7枚。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/location/inventory/RESULTS.md?plain=1#L1-L5)|
|追試・追加分析　[動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery)|開発|同じ570枚で直接質問からDINOの検証付きに替えると、候補があるコマはQwen 222→9枚、Gemma 28→3枚。独立した所在の正解はない。|[原文 42〜51行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/requery/README.md?plain=1#L42-L51)|

<a id="metric-3"></a>

## 品名

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[DINO 候補を再確認するモデル、回答上限、欠落名の救済](series/016.md#home-recheck)|診断|位置が合った107件で品名一致は元のDINO代表枠32件、全景での再判定はQwenで94件、Gemmaで62件。|[原文 14〜26行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/measurements/HOUSEHOLD_RECHECK.md?plain=1#L14-L26)|
|実験016　[箱・中身を見つけ、同じ判定に入れられたか](series/016.md#grid-items)|診断|初期タイルなしの2段でQwen単体とDINO併用は種類一致が各41/72件。中身の位置と種類の一致は単体4/20件、併用1/20件。|[原文 11〜13行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/OBJECT_RESULTS.md?plain=1#L11-L13)|
|実験016　[小物・隠れた物と位置の許容範囲](series/016.md#small)|診断|同じ6枚の27候補集合でIoU基準を0.50から0.30にしても、中身の種類まで合う件数は全て変わらず。|[原文 5〜11行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/visibility/RESULTS.md?plain=1#L5-L11)|
|追試・追加分析　[位置の説明を含む品名と枠の失敗を分離](series/reproduce.md#name-check)|再集計|Gemmaの反復ペナルティ変更で位置と種類の一致は21→5件。品名から位置説明を分ける照合に替えると29→26件。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/location/inventory/names/README.md?plain=1#L1-L5)|
|追試・追加分析　[家庭用品の枠・名称・検索を通した再集計](series/reproduce.md#house)|再集計|一般名を使ったDINOで家庭用品の位置は90/120件が一致。位置に加えて種類まで合ったのは2件。|[原文 5〜13行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/household-v1/README.md?plain=1#L5-L13)|

<a id="metric-4"></a>

## 関係

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験003　[実写40枚で物体と有向関係を照合する基準](series/003.md#base)|開発|選定した有向関係の回収は40枚中、Qwen単体19枚、DINOからQwenに渡すと8枚、RelTR単体15枚。|[原文 5〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/003/RESULTS.md?plain=1#L5-L15)|
|実験004　[候補の取りこぼしと関係の失敗を切り分ける](series/004.md#follow)|開発|同じ40枚でQwenの上限を768から1536にすると、形式正常は27→40枚、関係回収は19→21枚。|[原文 3〜11行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/004/RESULTS.md?plain=1#L3-L11)|
|実験005　[枠・ラベル・数値座標の渡し方](series/005.md#bbox)|開発|同じDINO候補から関係を回収したのは座標を数値で渡すと10/40枚、枠とIDを描画すると4/40枚。|[原文 5〜13行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/005/RESULTS.md?plain=1#L5-L13)|
|実験006　[候補を2件に揃えた枠の表示と重なり](series/006.md#overlap)|開発|候補を2件に限定。正解枠では数値20/40枚、描画21/40枚。DINO上位2件では両方式が同じ9枚で回収。|[原文 3〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/006/RESULTS.md?plain=1#L3-L12)|
|実験007　[Qwen4 35B Q2_K と Qwen3-VL 4B Q4_K_M](series/007.md#qsize)|開発|Qwen4-35B-A3B Q2_Kで16/40枚、Qwen3-VL 4B Q4_K_Mで21/40枚。世代と量子化も異なる。|[原文 5〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/007/RESULTS.md?plain=1#L5-L12)|
|実験008　[全景と2〜4物体の切り出し](series/008.md#crop)|開発|DINO候補を2〜4個ずつ組み合わせると、374要求ずつで原画17/40枚、切り出し18/40枚の関係を回収。|[原文 9〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/008/RESULTS.md?plain=1#L9-L17)|
|実験009　[関係列挙と述語・方向別の質問](series/009.md#yesno)|開発|Qwen自身の候補では関係列挙で15/40枚、個別質問で21/40枚。逆方向への肯定も別途調べる。|[原文 3〜10行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/009/RESULTS.md?plain=1#L3-L10)|
|実験014　[Qwen と Gemma で記述・抽出・直接判定を分担](series/014.md#pipelines)|開発|両端がそろうのは34/40枚。Gemmaの直接判定は9枚、ペア選択は23枚で正しく回収。各画像1正例を採点。|[原文 1〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/014/RESULTS_v2.md?plain=1#L1-L14)|
|実験015　[静止画36条件と追加試験の読み方](series/015.md#overview)|総括|独立60枚のQwen列挙にDINOを足すと、両物体がそろう写真は52→57枚。指定関係の一致は14枚のまま。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/RESULTS.md?plain=1#L7-L15)|
|実験015　[固定36条件の動作確認、開発8枚・40枚と分離監査](series/015.md#batches)|開発|開発40枚のQwenにDINOを足すと指定関係の回収は6→9枚、全予測辺は203→273本。|[原文 1〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/measurements/dev40-v1-tables.md?plain=1#L1-L18)|
|実験015　[どの画像で検出・関係が改善または悪化したか](series/015.md#dev)|開発|開発40枚のうち、いずれかの方式で回収したのは23枚。全方式で両端が不足したのは5枚。|[原文 5〜13行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/replication/DEVELOPMENT.md?plain=1#L5-L13)|
|実験015　[独立60枚で DINO の候補置換と追加を検証](series/015.md#test)|独立|独立60枚でDINO追加時の回収はQwenで14→14枚、Gemmaで6→7枚。Gemmaの予測辺は169→656本。|[原文 11〜22行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/replication/INDEPENDENT.md?plain=1#L11-L22)|
|実験015　[独立画像の追加正例・不在と誤りの再点検](series/015.md#public-audit)|再集計|近接注釈をまとめた98正例でQwenペア判定の一致は20件。DINO追加で22件、逆向き併記を除くと21件。|[原文 9〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/replication/public_audit/README.md?plain=1#L9-L18)|
|実験015　[開発画像で複数の公開正例を評価](series/015.md#known)|再集計|開発写真の既知72正例ではQwenが8件、DINOを最大4個追加すると12件で関係が一致。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/known_relations/README.md?plain=1#L7-L15)|
|実験015　[検出と関係判定を入れ替えた二要因の効果](series/015.md#factor)|再集計|Qwenのペア判定で物体の生成方法を替えると回収は6→7枚。内訳は獲得4枚、喪失3枚。|[原文 5〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/factorial/pilot/DEV40.md?plain=1#L5-L15)|
|実験016　[入れ子収納・本棚・倉庫・日用品で出力順を変える](series/016.md#schema)|開発|6枚でQwenのfields条件は位置一致8/72件、種類も一致2/72件、正しい辺2/66本。途中終了や空も含む。|[原文 20〜30行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/order_eval/RESULTS.md?plain=1#L20-L30)|
|実験016　[ID重複や空の名前を含む回答を救済したらどうなるか](series/016.md#partial)|再集計|Qwen単体で再確認前後の完成はともに30/72件。正しい直接関係6→0件は、同じ写真の同じ関係を6条件で失ったもの。|[原文 5〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/response_check/RESULTS.md?plain=1#L5-L18)|
|追試・追加分析　[静止画40枚で項目順と関係判定器の効果を照合](series/reproduce.md#paired)|再集計|開発40枚でDINOを足した8組すべてに1〜9枚の回収増があった。重複を除くと増加があったのは11枚。|[原文 5〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/order/PAIRED.md?plain=1#L5-L9)|

<a id="metric-5"></a>

## 方向

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験010　[ID順、正逆方向、質問表現による偏り](series/010.md#wording)|開発|20枚でIDを入れ替えて確認。質問文Aでは正方向と逆方向の両方で40回答中38件が肯定。|[原文 3〜13行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/010/RESULTS.md?plain=1#L3-L13)|
|実験015　[Qwen 単体・Gemma 単体の質問形式と方向](series/015.md#solo)|開発|両方向を別々に聞くとQwenで正解を含む16枚すべて、Gemmaで18枚中17枚に逆向きも出力。|[原文 7〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/solo_tables/README.md?plain=1#L7-L16)|
|実験015　[主語・述語・目的語の出力順を変えた比較](series/015.md#field)|開発|開発40枚で主語から辺を書くと、自身の候補を全ペア判定したときの回収はQwenで6→16枚、Gemmaで1→11枚。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/field_order/OBSERVATIONS.md?plain=1#L7-L15)|
|実験015　[正解枠で候補順と JSON キー順を交差](series/015.md#gold)|診断|正解2物体を与え通常の順で提示。目的語先から主語先に替えたときの一致は40枚中Qwenで6→16枚、Gemmaで3→20枚。|[原文 54〜63行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/gold_cross/README.md?plain=1#L54-L63)|
|実験015　[予測枠での役割指定と辺の形式](series/015.md#pair)|診断|同じ切り出しと指示文で主語先に替えると、選定した正例の回収はQwenで0→4件、Gemmaで0→8件。|[原文 46〜55行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/pair_schema/README.md?plain=1#L46-L55)|
|実験015　[追加正例と切り出しで項目順・候補順を再点検](series/015.md#order)|再集計|開発40枚でGemma列挙にDINOを足し、出力を主語先に替えると関係回収は2→19枚。新規18枚、喪失1枚。|[原文 5〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/order_check/DINO.md?plain=1#L5-L16)|
|実験016　[一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer)|開発|Qwen列挙とDINOからQwenがペア判定。実写47本のうち両端のそろった19本は正方向0本、逆方向19本。|[原文 7〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/still_storage/TRANSFER_RESULTS.md?plain=1#L7-L16)|
|実験016　[物品と親の逆転を主語先行の出力で減らせるか](series/016.md#subject)|開発|Qwen列挙にDINOを加えQwenがペア判定。実写の直接関係は元の生成0/47本、全反転19本、主語先18本。主語先で指定区間は2/16問。|[原文 7〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/still_storage/subject_order/RESULTS.md?plain=1#L7-L18)|
|追試・追加分析　[P7 ボトルと親箱を同時に見せたらどうなるか](series/reproduce.md#p7)|追試|赤いボトルP7と正しい直接の親S2を候補に含む各8入力で、両モデルとも正しい収納関係の回収は0件。|[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/box/RESULTS.md?plain=1#L1-L7)|
|追試・追加分析　[P7 の入れ物を主語・目的語の順で取り違えるか](series/reproduce.md#p7-order)|追試|同じ画像と候補で主語を先に書かせると、親S2を含む8入力でGemmaは0→4件、Qwenは0件のまま。|[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/box/order/RESULTS.md?plain=1#L1-L7)|

<a id="metric-6"></a>

## 収納

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[連続撮影から物品・時刻・収納先を探す](series/016.md#search)|総括|基本14方式は336件中191件が正常。指定経路と一覧の完全一致は各方式で0件。|[原文 7〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/RESULTS.md?plain=1#L7-L14)|
|実験016　[開封・包み・下段を日本語で探す](series/016.md#nested)|開発|開封30枚でQwenの一括生成は正常30枚のうち1枚だけに物体あり。Gemmaは正常15枚すべてに物体あり。|[原文 9〜20行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/nested_lookup/ALL.md?plain=1#L9-L20)|
|実験016　[最後に見た写真から収納先までたどる](series/016.md#continuity)|合成|移動した100件の最後の写真で、対象と親まで位置と種類が合ったのは1件。時刻、個体、直親の関係まで合ったものは0件。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/revisit/labels/continuity/RESULTS.md?plain=1#L7-L15)|
|実験016　[箱と中身で語彙を使い分ける](series/016.md#expanded)|再集計|実写16枚で閾値0.20・追加規則を固定。14語を1語ずつ足すと中身と親がそろう数は0→5/20件、収納関係は両方0件。|[原文 7〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/revisit/labels/photos/expanded/RESULTS.md?plain=1#L7-L17)|
|実験016　[重なる候補をまとめる利点と消える物品](series/016.md#dedup)|再集計|実写p19の赤い菓子は全候補だと引き出しを経由。種類ごとに候補を整理すると手前中央の木箱への直接関係が合う。|[原文 7〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/dedup/photos/RESULTS.md?plain=1#L7-L14)|
|実験016　[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel)|開発|収納の実写で種類と位置が一致したのは121枠中Qwen一括0件、Gemma一括3件、DINOと包含規則18件。関係は各0/47本。|[原文 7〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/still_storage/BASE_RESULTS.md?plain=1#L7-L16)|
|実験016　[複数の親候補と重複した机に対する案内を一つにする](series/016.md#resolve)|再集計|QwenとDINOの候補を固定し主語先で生成。実写で直接関係は18/47本が一致、一意の一致は11本、指定区間の一致は2/16問。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/still_storage/resolve/RESULTS.md?plain=1#L7-L15)|
|実験016　[DINO の照会語と規則で収納関係を増やす](series/016.md#vocab)|再集計|実写で追加規則を固定し14語を1語ずつ加えると、指定区間の一致は2→3/16問、要確認は1→12問。|[原文 7〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/still_storage/vocabulary/README.md?plain=1#L7-L16)|
|追試・追加分析　[入れ子収納で中身から直接の親箱まで残ったか](series/reproduce.md#direct)|再集計|入れ子432グラフのうち正式な採点に使えたのは44件。中身と箱がそろった延べ9件は全て同じP7で、これを主語にした辺はなかった。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/DIRECT_EDGES.md?plain=1#L1-L5)|
|追試・追加分析　[物品の候補を1件から3件に増やす](series/reproduce.md#location)|追試|物品候補を最大3件とし、実写16問の直接の相手等を照合。品名先行と関係のみでQwenは各5問、Gemmaは2問と3問。|[原文 7〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/location/RESULTS.md?plain=1#L7-L16)|
|追試・追加分析　[物品を列挙した候補が正しい所在案内につながるか](series/reproduce.md#links)|追試|実写16問でDINOだけの候補から3モデルの統合候補に替えると、所在一致はQwen判定で5→4問、Gemma判定で3→2問。|[原文 5〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/location/inventory/links/RESULTS.md?plain=1#L5-L7)|
|追試・追加分析　[座標の小数点以下5・3・2桁で選択が変わるか](series/reproduce.md#round)|追試|DINOのCPU検出を使い座標を小数点以下3桁で渡すと、実写16問でQwenは3→5問、Gemmaは3→4問一致。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/location/linked/rounding/RESULTS.md?plain=1#L1-L5)|

<a id="metric-7"></a>

## 個数

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[実写の箱で同型品と重なった日用品の位置・数を数える](series/016.md#bin)|開発|同型品6枚では通常のDINOが46個体すべての位置に一致。予測109枠をそのまま数えて個数が合った写真は0枚。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/bin_media/RESULTS.md?plain=1#L1-L5)|
|実験016　[DINO の既存候補から重複を抑えて数え直す](series/016.md#count)|再集計|同型品の通常候補では位置も個数も合うのは0/6枚。fullで整理すると6/6枚、estimated_binでは5/6枚。|[原文 11〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/bin_counts/RESULTS.md?plain=1#L11-L18)|
|実験016　[WISDOM の別20配置で直接個数と検出を照合](series/016.md#count-repeat)|追試|追加40枚の個数一致はQwenで19枚、Gemmaで21枚。両視点で一致したのは20配置中それぞれ7配置と4配置。|[原文 9〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/bin_counts/holdout/direct/RESULTS.md?plain=1#L9-L18)|
|実験016　[直接回答、位置検出、グラフからの個数](series/016.md#count-graph)|開発|30枚でDINO標準の個数一致は3枚。QwenとGemmaのどちらで再判定しても4枚、全位置までの一致は各0枚。|[原文 11〜19行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/bin_media/graph_compare/RESULTS.md?plain=1#L11-L19)|
|実験016　[個数を候補上限に使う効果と親箱の辺での脱落](series/016.md#count-cap)|診断|元の候補数にQwenによる上限を付けると30枚中16枚で絶対誤差が改善、19枚で位置の対応数が減少。|[原文 22〜31行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/bin_media/graph_compare/limits/README.md?plain=1#L22-L31)|
|実験016　[20点以上が重なる箱で個数・位置を比較](series/016.md#dense)|合成|密集した合成箱等32枚の総数を直接聞くと両モデルとも一致2枚。少なく答えたのはQwenで29枚、Gemmaで28枚。|[原文 9〜19行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/dense_eval/RESULTS.md?plain=1#L9-L19)|
|実験016　[倉庫写真の分割と小さい荷物の検出](series/016.md#rack-tile)|診断|全景から全景と4・16分割の併用に替えると位置と種類の一致は42→72/299件。個数の平均絶対誤差は9.50→65.33。|[原文 9〜19行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/measurements/RACK_WINDOWS.md?plain=1#L9-L19)|

<a id="metric-8"></a>

## 時刻

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[コマの残し方で最後に見た時刻が変わるか](series/016.md#last-frame)|開発|同じ45コマでも抽出方法を変えると、引き出しの先頭候補が8.467秒から17.667秒に変化。正解時刻との一致は別の確認。|[原文 7〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/frame_one/README.md?plain=1#L7-L18)|
|実験016　[後から増えた映像が過去の検索に及ぼす影響](series/016.md#history)|再集計|位置と時刻の一致はprefix-frameで79/120件、review-frameで94/120件。後者では504件中17件が期限後の名前を参照。|[原文 55〜66行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/history_extension/README.md?plain=1#L55-L66)|
|実験016　[別の開封映像も含めて包装や前後の場面を探す](series/016.md#unbox)|開発|3収録横断の9問で原文の先頭は4問で収録が一致。参考時刻±1秒での上位3件一致は原文0問、英訳1問。|[原文 7〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/nested_video/RESULTS.md?plain=1#L7-L18)|
|実験016　[最後の目撃を裏付ける候補とペンの見落とし](series/016.md#last)|診断|65問で時刻順の先頭一致は29問。別の指定や直前のコマで裏付けると28問。未注釈60問への提示は58→52問。|[原文 1〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/perception_eval/credible/RESULTS.md?plain=1#L1-L14)|
|実験016　[別の公開動画25本で最終目撃と所在案内を検証](series/016.md#action-valid)|追試|別の25本で最後の注釈から1秒以内かつ位置も合う先頭は、68問中5語一括18問、単語別14問、裏付けあり19問。|[原文 31〜40行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/perception_valid/RESULTS.md?plain=1#L31-L40)|
|実験016　[物品を最後に見た時とその後の移動を両方引用できるか](series/016.md#timeline)|再集計|物品を最後に直接見たコマを引用できたのは初回27/60件、事後分類24/57件。経過を追う10問の全指定コマ引用は各0/40件。|[原文 28〜38行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/storage_replay/README.md?plain=1#L28-L38)|
|実験016　[1秒ごとの実写動画検索に OCR を加える](series/016.md#video-ocr)|再集計|36問の日本語原文で、仮参照時刻の前後1秒に上位3枚で到達したのは画像単独3問、OCR字面との併用2問。|[原文 9〜22行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/video_ocr_rank/RESULTS.md?plain=1#L9-L22)|
|追試・追加分析　[最後に見た原画を公開データで照合する](series/reproduce.md#lookup)|追試|同じ箱の検索で時刻上限なしの先頭候補は18.967秒、13秒までなら12.267秒。根拠枠と原画を開いて確かめられる。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/finder/README.md?plain=1#L1-L5)|
|追試・追加分析　[11動画を横断した時刻検索と収録内検索](series/reproduce.md#probes)|追試|日本語を短い英語の特徴記述に変換。上位3枚が指定時刻の前後1秒に届いたのは36問中6問、正しい録画を指定すると9問。|[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/probes/RESULTS.md?plain=1#L1-L7)|
|追試・追加分析　[5収録で直接目撃と後続の根拠を同時検索](series/reproduce.md#storage)|再集計|頭部と手首を合わせた15問で、最後の直接観測が上位3枚に入ったのはDINO履歴9問、新しい順8問、ハッシュ順10問。|[原文 21〜31行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/storage-v1/README.md?plain=1#L21-L31)|

<a id="metric-9"></a>

## 順位

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[映像内で商品が最後に見えたコマを探す](series/016.md#home-rank)|再集計|3収録横断のI2で選別なし、順位統合時の先頭位置一致はQwenで5/10品、Gemmaで7/10品。未注釈11品にも両方が候補を提示。|[原文 68〜78行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/measurements/HOUSEHOLD_RANK.md?plain=1#L68-L78)|
|実験016　[実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank)|再集計|TUMのDINOと幾何規則で60問中15問に文字一致候補。文ベクトルの先頭がこの集合に入ったのは9問。所在の正解率は未評価。|[原文 21〜31行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/k2_rank/RESULTS.md?plain=1#L21-L31)|
|実験016　[日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval)|開発|閾値0.30で3方式を統合すると位置が1位で一致したのは22/42問。明示不在の12問すべてにも候補を提示。|[原文 7〜20行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/measurements/RETRIEVAL.md?plain=1#L7-L20)|
|実験016　[同じ名称で同点の候補を並べ替える](series/016.md#ties)|再集計|開封9問のDINO候補で同点をID順にすると先頭1問、英語名で並べると3問が参考コマに一致。|[原文 7〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/nested_lookup/shared_ties/README.md?plain=1#L7-L17)|
|実験016　[登録語の選び方と日本語検索への影響](series/016.md#lexical)|合成|合成120問で閾値0.30の通常復号は対象1位11問。登録語ごとの得点で選ぶと15問、文字閾値変更では17問。|[原文 7〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/render_phrase/RESULTS.md?plain=1#L7-L17)|
|実験016　[写真を指定して探すとき候補を何件出すか](series/016.md#where)|再集計|追加語付きDINOの0.30で先頭から上位3件に広げると対象を含むのは7→9/16問。指定区間一致は3問、要確認経路は12→29件。|[原文 7〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/still_storage/search/README.md?plain=1#L7-L17)|
|実験016　[写真を指定せず全24枚から所在を探す](series/016.md#across)|再集計|実写16枚と合成8枚を横断し、QwenとDINOを使って主語先で生成。実写16問の上位3件で対象が合ったのは6問、経路まで合ったのは1問。|[原文 7〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/still_storage/search/across/README.md?plain=1#L7-L17)|
|追試・追加分析　[3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render)|再集計|合成144枚でDINOの閾値を0.30→0.20にすると物品の位置一致は432件増加。I4で対象が1位の質問は11→7/120問。|[原文 54〜66行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/render-v1/README.md?plain=1#L54-L66)|
|追試・追加分析　[実写36枚で質問の対象を写真と枠まで照合](series/reproduce.md#scene)|再集計|36枚の日本語原文でDINO 0.30とDINOをGemmaで確認した場合を比較。コマ上位3枚の一致は5→12問、枠も要求すると2→3問。|[原文 9〜23行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/scene-v1/README.md?plain=1#L9-L23)|

<a id="metric-10"></a>

## 動作

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[実物の出し入れと、入れたふりを見分ける](series/016.md#action)|開発|開発動画の620枚で閾値0.30。50語を10語ずつから対象5語を1語ずつに替えると動作中の同時一致が2→51/70件。|[原文 7〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/perception_eval/RESULTS.md?plain=1#L7-L16)|
|実験016　[出し入れの判定に DINO 候補を添える](series/016.md#action-d)|開発|開発25本のGemma単体で78動作中36件一致。取り出しは2/15件、入れるふりは0/9件。提案は865件。|[原文 5〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/perception_eval/individual/RESULTS.md?plain=1#L5-L16)|

<a id="metric-11"></a>

## 追跡

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[カメラ移動と時間間隔をまたぐ追跡に印字を使う](series/016.md#home-track)|開発|3場面の15個体について、8コマすべてで追跡が継続したのは90条件中85条件で0個体、5条件で1個体。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/household_tracks/RESULTS.md?plain=1#L1-L5)|
|実験016　[箱の見落としと名称の読み替え、前後の映像](series/016.md#box)|診断|全570コマで通常閾値の仮の軌跡は352本、単発は182本。候補ありは10問中8問、2コマ以上なら7問。|[原文 103〜114行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/measurements/BOX.md?plain=1#L103-L114)|
|実験016　[同一個体を追うときの DINO 閾値の影響](series/016.md#tracking)|合成|物品が連続して見える1,450組で両端の対応があるのは326組。正しい物理IDを与えた上限で、追跡成功数とは異なる。|[原文 5〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/render_tracks/reports/all-d-v1/REPORT.md?plain=1#L5-L14)|
|実験016　[移動後に同じ物を探し直す](series/016.md#reappear)|合成|合成24配置の移動119組で移動先が先頭の数は、同名で位置とRGBを使うと1組、名前を問わず色分布で選ぶと18組。|[原文 1〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/render_tracks/context/reappear/RESULTS.md?plain=1#L1-L9)|
|実験016　[質問時刻までの記録で閉じた容器の移動を追う](series/016.md#cutoff)|再集計|54枚のDINO標準で検出382枠のうち前の検出とつながったのは13枠。幾何規則を加えると包含候補が50件。|[原文 7〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/storage_history/RESULTS.md?plain=1#L7-L17)|
|実験016　[同じフレーム列を順方向・逆方向にたどる](series/016.md#direction)|再集計|箱の同じ60コマで、位置による直接リンク190本、文字と外観を使った206本が順逆で一致。個体IDの正解は未使用。|[原文 1〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/track_compare/reports/box-k2-a09-v1/REPORT.md?plain=1#L1-L14)|

<a id="metric-12"></a>

## 不在

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験015　[無情報画像や正解枠で何が残るか](series/015.md#controls)|診断|単色画像でDINOに1語ずつ問うと閾値0.30で30要求中29件に枠。QwenとGemmaの列挙・同時生成は物体0件。|[原文 5〜13行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/DEVELOPMENT.md?plain=1#L5-L13)|
|実験015　[人が不在を確認したラベルに反する予測](series/015.md#neg)|診断|旧40枚と10種類の400組で、人手による不在の確認があったのは6枚の7組だけ。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/negative_audit/RESULTS.md?plain=1#L7-L15)|
|実験016　[DINO への単語のまとめ方と名称の扱い](series/016.md#batches-d)|開発|冠詞なしで1語ずつから10語一括にすると種類と位置の一致は68→38/127件、不在への出力は37→13/42組。|[原文 5〜18行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/objects_transfer/batches/RESULTS.md?plain=1#L5-L18)|

<a id="metric-13"></a>

## 文字

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[本棚の書名、巻号、ケースの印字で検索](series/016.md#book)|開発|英語3倍OCRで24問の先頭写真が合うのは6問、指定語の位置まで合うのは4問。巻号の位置は1/5問。|[原文 9〜22行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/measurements/BOOKS.md?plain=1#L9-L22)|
|実験016　[DINO の切り出しと正解位置で文字の読み取りを比較](series/016.md#book-read)|診断|英語3倍OCRとDINO共通語彙の標準枠を使用。先頭の位置一致は全画面4/24問、全枠で再読すると7/24問。|[原文 5〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/book_dino_read/REPORT.md?plain=1#L5-L12)|
|実験016　[巻号の位置はグラフに残るか、周囲の語で絞れるか](series/016.md#book-graph)|開発|本とケース24問で位置が1位の数は、単体からDINOの枠を確認する方式に替えるとQwenは0→4問、Gemmaは11→0問。|[原文 71〜84行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/book_graphs/README.md?plain=1#L71-L84)|
|実験016　[外見・印字・親容器を使う追跡と検索](series/016.md#context)|合成|閾値0.30でコード付き物品に対応する650件の正読は全景28件、枠内14件、併用34件。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/render_tracks/context/RESULTS.md?plain=1#L7-L15)|
|実験016　[同種の本から指定の巻を選べるか](series/016.md#labels)|診断|合成本棚p15で上位2語を許すと本の候補が0→40冊。指定した「海の図鑑 III」に当たる枠は11番目。|[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/still_storage/labels/README.md?plain=1#L1-L7)|

<a id="metric-14"></a>

## 視点

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[頭部に手首の映像を足す効果と自然文の先行生成](series/016.md#wrist)|開発|手首画像を加えた12問でAI仮分類との一致はQwenで5→5問、Gemmaで8→7問。撮影時刻と枚数も変わる。|[原文 3〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/storage_media/RESULTS.md?plain=1#L3-L14)|

<a id="metric-15"></a>

## 可視性

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[3Dの可視領域で各検出器の候補消失を追う](series/016.md#render-d)|合成|家具を含む延べ3,924件で可視は2,634件。画素がない1,290件のうち372件に閉じた上位容器があった。|[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/render3d_eval/reports/detectors-144-v1/REPORT.md?plain=1#L1-L7)|
|実験016　[収納写真で位置・名前・読める印字のどこが欠けたか](series/016.md#visible)|診断|合成で投影面積1%未満の119件はDINOの閾値0.30→0.20で位置一致17→54件。種類まで合うのは2件のまま。|[原文 5〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/still_storage/visibility/DETECTOR.md?plain=1#L5-L14)|

<a id="metric-16"></a>

## 合意

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[全景と切り出しで同じ対象の判定を比較](series/016.md#local)|開発|6画面中、比較できた2画面で両モデルが出した有向辺はDINOなしで14本、ありで19本。正解注釈は使っていない。|[原文 1〜19行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/local_compare/reports/tum-r6-v1/REPORT.md?plain=1#L1-L19)|
|実験016　[両モデルの合意と物品・収納先の候補被覆](series/016.md#agree)|再集計|共通のDINO枠で、どちらかが支持した辺は303本、両方が支持した辺は23本。循環した写真は10→0枚だが正方向一致は両方0本。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/still_storage/agreement/RESULTS.md?plain=1#L7-L15)|
|追試・追加分析　[同じ机で最後の候補時刻が合うと、物品の枠も合うか](series/reproduce.md#desk-i5)|予備|両モデルの候補が残った19枚のうち対象枠のIoUが0.50以上は4枚、親枠と関係も揃ったのは3枚。最後の候補はともに13秒で、そこでは枠が重ならない。|[原文 5〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/requery/desk/RESULTS.md?plain=1#L5-L15)|

<a id="metric-17"></a>

## 形式

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験002　[有効な出力を形式判定で落としていないか](series/002.md#failure)|診断|Qwen 2Bの36件中21件はJSON配列。4Bでは23件がJSONとして読めた。指定の構造に合うかは別の判定。|[原文 5〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/002/FAILURE_ANALYSIS.md?plain=1#L5-L9)|
|実験011　[個数だけ指定して切り出し画像を自由記述](series/011.md#with-count)|未審査|物体数を指定した自由記述では、Qwenの4物体候補25組中24組が完了。残る1組は反復し上限に到達。|[原文 7〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/011/RESULTS.md?plain=1#L7-L14)|
|実験012　[同じ切り出しを物体数の指定なしで記述](series/012.md#no-count)|未審査|同じ342組の自由記述で物体数ありの途中終了は1件、なしは14件。記述内容の人手評価とは別。|[原文 9〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/012/RESULTS.md?plain=1#L9-L17)|
|実験014　[生成が打ち切られた記述の追跡](series/014.md#truncation)|診断|Qwenの全景記述2件は上限を1536から4096トークンに増やしても反復。途中の記述は後段で使っていない。|[原文 1〜10行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/014/TRUNCATION_INVESTIGATION.md?plain=1#L1-L10)|
|実験015　[自由な JSON の表現ゆれと本当の欠落](series/015.md#plain)|再集計|開発40枚でQwenの項目名を読み替えると、物体を読めた写真は0→29枚。指定関係の回収は0枚のまま。|[原文 5〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/plain_replay/README.md?plain=1#L5-L15)|
|実験016　[Gemma の物品名の反復を抑える](series/016.md#retry)|診断|反復ペナルティ1.10で元の失敗3要求がすべて完了。ただし5品名のうち2件が64文字を超えた。|[原文 1〜11行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/frame_stage/first_retry/RESULTS.md?plain=1#L1-L11)|
|実験016　[反復を早く検知して短縮できるか](series/016.md#prefix)|診断|Qwenで本文3,072文字以上と反復を組み合わせると保存応答の打ち切り503件を全件検知し、正常19,694件への反応は0件。|[原文 5〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/prefix/RESULTS.md?plain=1#L5-L15)|
|実験016　[生成を開始できなかった入力と再確認の上限](series/016.md#reject)|診断|Gemma単体の再確認514要求中、形式通過474件、形式不正28件、打ち切り11件、入力拒否1件。|[原文 5〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/rejections/REVIEWS.md?plain=1#L5-L12)|
|実験016　[全景と局所で同じ候補の判定が変わるか](series/016.md#grid-views)|診断|Qwenの全景と局所の2,753組で、局所の形式通過は98組多い一方、物体が出たのは451組少なかった。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/views/README.md?plain=1#L7-L15)|
|実験016　[再分割費用と途中まで生成された辺](series/016.md#splits)|診断|Gemmaの6枚で関係216要求と再確認72要求に打ち切りや二分なし。関係の形式不正93件も分割されていない。|[原文 10〜19行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/stage_audit/RELATION_SPLITS.md?plain=1#L10-L19)|
|追試・追加分析　[品名を短く指定すると見落としは減るか](series/reproduce.md#brief)|追試|品名を1〜3語にする指示を足すとGemmaの打ち切りは24枚中4→8枚。Qwenの生成量は22,926→15,452トークン。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/location/inventory/brief/RESULTS.md?plain=1#L1-L5)|
|追試・追加分析　[反復ペナルティで収納先の検出は良くなるか](series/reproduce.md#penalty-panel)|追試|Gemmaの反復ペナルティを1.0から1.1にすると生成完了は20→24/24枚。実写で物品と相手を両方提示した写真は2→0枚。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/location/inventory/penalty/RESULTS.md?plain=1#L1-L5)|
|追試・追加分析　[形式は正しいのに空のグラフが返る頻度](series/reproduce.md#health)|監査|公開動画11本から36枚を直接グラフ化。有効で物体を含むのはQwenで4枚、Gemmaで16枚。有効で空は各32枚と1枚。|[原文 7〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/recognition/README.md?plain=1#L7-L14)|
|追試・追加分析　[家庭用品・机・合成収納で生成設定を変える](series/reproduce.md#repetition)|開発|TUMの6枚でQwenに反復ペナルティを加えるとグラフ正常は3→6枚、処理時間は364.6→34.0秒。採用された関係は0本のまま。|[原文 33〜44行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/repetition/README.md?plain=1#L33-L44)|

<a id="metric-18"></a>

## 費用

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験015　[DINO の閾値、候補上限、局所再検出の効果](series/015.md#detector)|開発|Gemmaの物体列挙にDINOを加えると両端がそろうのは22→32枚。全ペアの数は515→3,333組。|[原文 28〜38行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/detector_transfer/README.md?plain=1#L28-L38)|
|実験015　[追加した単体・併用方式の比較と費用](series/015.md#extra)|開発|開発40枚のQwenにDINOを4個まで足しても上限を外しても回収は9枚。判定対象は2,599組と3,969組。|[原文 1〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/extra_tables/README.md?plain=1#L1-L15)|
|実験015　[方式ごとに個別起動した時間と再現性](series/015.md#time)|計時|独立60枚で5方式を個別に起動。有効計時は4方式。通常実行と全項目が一致したグラフは299/300件。|[原文 1〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/timing/test.md?plain=1#L1-L12)|
|実験016　[日用品24枚で時間と保存量を監査](series/016.md#cost)|計時|この計測でQwenの最終試行終了からGemmaの初回開始まで6.393秒。モデルの準備時間を含むため重ねて加算しない。|[原文 30〜35行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/cost_audit/README.md?plain=1#L30-L35)|
|実験016　[同じ5語を一括または単語別に与える](series/016.md#five)|開発|5語一括は620照会・208.20秒で先頭27/65問。単語別は3,100照会・999.44秒で29/65問。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/perception_eval/five_score/RESULTS.md?plain=1#L7-L15)|
|実験016　[親・左右・近傍だけに関係判定を絞れるか](series/016.md#prune)|再集計|収納24枚に対する8方式の記録で、全組4,778要求に対し近傍3組では1,055要求、親候補3組では808要求。|[原文 7〜19行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/pruning/storage/RESULTS.md?plain=1#L7-L19)|
|実験016　[実行枠と再利用する切り出しの容量](series/016.md#capacity)|計時|登録16,862コマ中、点検時点で2,610コマを保存。残りを元画質ですべて保存すれば48.70 GiB。逐次復号ならこの追加分は不要。|[原文 47〜54行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/resources_check/README.md?plain=1#L47-L54)|
|実験016　[入れ子収納の全72条件をどう比較するか](series/016.md#grid)|合成|初期タイルも再分割もないQwen条件でDINOの閾値を0.20から0.30にすると位置一致を保って関係判定が164→100件。|[原文 5〜13行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/RESULTS.md?plain=1#L5-L13)|
|実験016　[重複した要求の再計算時間と回答の違い](series/016.md#repeat-cost)|計時|既出の同じ入力を再計算した時間の割合はQwen側12実行で7.0%、Gemma側の先頭3実行で29.8%。モデルの起動とは区別。|[原文 3〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/scope_grid/repeated_inputs/RESULTS.md?plain=1#L3-L12)|

<a id="metric-19"></a>

## 重複

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験015　[評価画像の出典と既存画像の類似](series/015.md#overlap-source)|監査|独立60枚と開発40枚の2,400組で同じRGBは0組。収納用品の第2群との間に作者プロフィールの一致が2組ある。|[原文 3〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/source_overlap/reports/REPORT.md?plain=1#L3-L14)|
|実験016　[収納写真の重複と同じ作者を除いた感度分析](series/016.md#duplicate)|監査|旧56枚と新60枚、計6,670組の照合でJPEG一致、RGB完全一致、設定した近似候補はいずれも0組。|[原文 1〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/objects_replica/media/duplicates/reports/REPORT.md?plain=1#L1-L15)|

<a id="metric-20"></a>

## 対照

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[日用品の可視領域、検出、商品名による動画検索](series/016.md#home)|開発|可視枠と商品句を与えた採点処理の対照で、位置・種類・カタログが各120/120件一致。モデルの実測は別に確認。|[原文 48〜61行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/household_eval/README.md?plain=1#L48-L61)|
|実験016　[外箱だけ見えるときに根拠が残る収納経路](series/016.md#oracle)|合成|合成の品名・別名等48問すべてで、候補と経路上の全IDに画素がある例を確認。うち39問に台本上複数の正解。|[原文 21〜29行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/render3d_queries/RESULTS.md?plain=1#L21-L29)|

<a id="metric-21"></a>

## 追試

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[取得する ZIP と最小構成を選ぶ](series/reproduce.md#archive)|追試|認証情報とモデル重みのないクローンで保存記録を取得し検算。再現したい時点のタグと対応コードをそろえる。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/ARCHIVES.md?plain=1#L1-L5)|
|追試・追加分析　[CPU 1枚で固定36方式を動かす](series/reproduce.md#cpu)|追試|開発写真1枚の36方式中、GPUとCPUの両方で辺がないのは21方式。片方以上に辺のある15方式で対応する辺の全一致は1方式。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/results/CPU.md?plain=1#L1-L5)|
|追試・追加分析　[Gemma の反復抑制を同じ入力で再検証](series/reproduce.md#penalty)|追試|1枚の打ち切り3領域と正常3領域に対し18要求を追加。正解台帳がないため生成の完了と検出の正否を分ける。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/FIRST_RETRY.md?plain=1#L1-L5)|
|追試・追加分析　[公開動画50本の検出・収納動作・所在を検算](series/reproduce.md#perception)|追試|収納動作の開発25本と検証25本は別の動画。検証側で評価したのは検出と検索で、出し入れ6条件の反復は含まない。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/PERCEPTION.md?plain=1#L1-L5)|
|追試・追加分析　[保存した認識要求から検索まで復元する](series/reproduce.md#recognition)|追試|4実行の120枚についてDINOの検出配列600件と条件別記録1,920件を照合。前段の失敗を含む。|[原文 1〜10行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/RECOGNITION.md?plain=1#L1-L10)|
|追試・追加分析　[24枚の DINO 検出を CPU と GPU で照合](series/reproduce.md#cpu-dino)|追試|DINOのCPU再検出後も位置規則の正誤は24枚で同じ。判定モデルに渡す140要求のうち、入力が同一だった例はない。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/location/detector/RESULTS.md?plain=1#L1-L5)|
|追試・追加分析　[検出をやり直したときの収納先の再現性](series/reproduce.md#linked)|追試|検出をやり直すと実写16問の一致はQwenで5→3問、Gemmaで3→3問。Gemmaは一致した写真が入れ替わった。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/location/linked/RESULTS.md?plain=1#L1-L5)|
|追試・追加分析　[開封の30コマと保存した16条件で検索を検算](series/reproduce.md#unbox-archive)|追試|開封画像の16条件、480件のうち正常373件、不正15件、打ち切り17件、上流失敗75件。原資料から全件を検算できる。|[原文 9〜11行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/NESTED.md?plain=1#L9-L11)|
|追試・追加分析　[入れ子と室内で列挙・確認・関係の処理を再現する](series/reproduce.md#stage-check)|追試|合成6枚の150行・内部4,791タスクと、室内6枚の対照24行の追試が可能。保存された応答と再計算した結果を照合する。|[原文 3〜10行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/STAGES.md?plain=1#L3-L10)|
|追試・追加分析　[正解枠・候補順・回答上限・時刻引用の原記録](series/reproduce.md#aux-raw)|追試|診断10実行の1,538試行は正常終了1,496件、打ち切り27件、形式不正15件。同じ入力をまとめると337種類。|[原文 5〜6行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/EXTRA_RUNS.md?plain=1#L5-L6)|
|追試・追加分析　[終了した処理と画像ごとの未出力を分ける](series/reproduce.md#checkpoints)|追試|8実行の出力予定5,176件のうち書き出しは1,284件、未出力は3,892件。正常1,257件には記述だけの出力も含む。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/checkpoints/README.md?plain=1#L5-L5)|

<a id="metric-22"></a>

## 利用法

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|全体　[完了した範囲と速報](series/experiments.md#status)|進行中|観測時点は各追記の日付で確認。実行番号と最新の保存ファイルで進行中の範囲を照合する。|[原文 5〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/PROGRESS.md?plain=1#L5-L7)|
|実験015　[独立側の追加方式と親・子実行の照合](series/015.md#extend)|独立|追加52条件のうちグラフは60枚、関係句は20枚で比較。候補検出と関係一致で得点の意味が異なる。|[原文 13〜23行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/replication/EXTENSIONS.md?plain=1#L13-L23)|
|実験016　[公開実写11動画・固定36コマと補助質問](series/016.md#media)|素材|h01は電子機器倉庫の引き出しや棚、h02は洋書の背表紙と左右の並びを調べるための時刻を収録。|[原文 7〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/independent_media/README.md?plain=1#L7-L15)|
|実験016　[検索結果から根拠の原画と動画時刻へ戻る](series/016.md#finder)|追試|検索例には3,349行、画像161枚、リンク先の動画21ファイルを収録。同じ物品の複数時点が含まれる。|[原文 18〜23行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/finder/README.md?plain=1#L18-L23)|
|実験016　[収納・所在確認の公開写真と収録元](series/016.md#public)|素材|部品箱、仕切り、本の背表紙、倉庫、閉じた収納をそれぞれ確認できる写真IDの例がある。|[原文 11〜19行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/public_media/README.md?plain=1#L11-L19)|

<a id="metric-23"></a>

## 設計

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|全体　[調べ終えた問いと残る検証](series/experiments.md#roadmap)|計画|開発40枚の36条件を同一画像で対応付け、検出と関係を分けてから収納8場面に移す計画。|[原文 9〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/REMAINING.md?plain=1#L9-L15)|
|実験015　[画像群と独立試験の事前登録](series/015.md#dataset)|設計|独立比較は60枚。開発40枚は003から再利用し、そのうち8枚を先行確認用に抽出。|[原文 5〜13行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/dataset/README.md?plain=1#L5-L13)|
|実験016　[実際の収納場所と現物を照合する記録票](series/016.md#capture)|計画|独立検証の予定は24配置、3時点で72回の撮影、240問。撮影や審査が済んだ件数ではない。|[原文 1〜8行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/capture_plan/README.md?plain=1#L1-L8)|
|実験016　[実写の段階認識を日本語で検索する条件](series/016.md#stage-lookup)|設計|TUMとEgoVizのK2計2,100コマに各収録10問を用意。R1段階別とR5は各8,400レコードを予定。|[原文 5〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/stage_lookup/README.md?plain=1#L5-L12)|

<a id="metric-24"></a>

## 記録

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験001　[Qwen 2B・4B、RelTR、PGSG、DINO の出発点](series/001.md#pilot)|予備|36件で異なる原画は34種類。DINO・Qwen・RelTRなどの単独出力を保存。PGSGのトークン対応は未検証。|[原文 5〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/001/RESULTS.md?plain=1#L5-L17)|
|実験015　[要求ごとの対象画像と実測状況](series/015.md#registry)|監査|初回監査時にsmoke-v1の固定36グラフ中12件に辺があり、24件は正常な空出力。後続試験の結果は別途確認。|[原文 27〜35行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/coverage_plan/README.md?plain=1#L27-L35)|
|追試・追加分析　[最初のファイル・条件・配布一覧の固定版](series/reproduce.md#snapshot)|監査|実験001から016までの報告がそろった時点の索引。後続の実写、家庭用品、時刻指定の記録は追加資料を参照。|[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/README.md?plain=1#L1-L7)|
|追試・追加分析　[グリッドサーチの組み合わせ数と実処理数](series/reproduce.md#workload)|計時|入れ子の比較は単体24条件とDINO併用48条件。計72条件の432件で完成44件、未完成388件。|[原文 7〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/WORKLOAD.md?plain=1#L7-L17)|

<a id="metric-25"></a>

## 未審査

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験015　[014・015の人手審査の方法と負担](series/015.md#review)|未審査|322件の出所をまとめると審査対象は231項目。GemmaへのDINO追加で増えた90項目の正しさは未審査。|[原文 9〜19行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/015/review_timing/README.md?plain=1#L9-L19)|
|実験016　[ボトルの候補枠を再確認する手順](series/016.md#bottle)|未審査|枠内の対象を全景と拡大画像で判別する手順。判断できない場合と、後で審査する空欄とを分ける。|[原文 17〜23行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/bottle_review/README.md?plain=1#L17-L23)|
|追試・追加分析　[方式名を隠して候補と辺を目視する](series/reproduce.md#blind)|未審査|方式名を伏せた独立60枚の確認対象は4,638項目。審査票の復元は可能で、人手による適合率は未確定。|[原文 1〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/cases/review/README.md?plain=1#L1-L9)|

<a id="metric-26"></a>

## 保留

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[016の要求、場面、条件と未完の対応](series/016.md#coverage)|監査|この監査時点では独立231条件を保留。別の現物と場所での3時点の記録、未使用240問と独立審査が必要。|[原文 3〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/coverage_plan/reports/progress-06/12/REPORT.md?plain=1#L3-L12)|
|実験016　[台本画像の不足時刻と情報を補う対照](series/016.md#script)|採点不能|台本の試行版は900ミリ秒の画像だけで、80問すべてに必要な時刻が欠けていた。所在の正答数は算出できない。|[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/synthetic_eval/PILOT.md?plain=1#L1-L5)|

<a id="metric-27"></a>

## 配布

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[公開時点ごとの収録内容・出典・制約](series/reproduce.md#releases)|配布|合成3Dの配布版では基本144枚の検索と、倉庫・多段収納に加えた54視点での見え方を別々に検算できる。|[原文 1〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/releases/evidence-render-direct-20261226.md?plain=1#L1-L9)|

<a id="metric-28"></a>

## 段階別

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|実験016　[机・戸棚・部屋で段階ごとの候補と親を調べる](series/016.md#tum-compare)|実写|Qwen単体の全景では関係を調べた後の34枠・32辺が再確認後に0枠・0辺。Gemma＋DINO全景では採用1,092枠で文字検索の先頭に親の経路があるのは60問中1問。|[原文 16〜39行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/experiments/016/stage_audit/reports/tum/REPORT.md?plain=1#L16-L39)|

<a id="metric-29"></a>

## 候補の重なり

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search)|再集計|「机3」で採用した539枠中491枠は異なる名前の枠と IoU 0.85 以上で重なった。ほぼ同じ位置の monitor と notebook の例を原画で確認できる。|[原文 25〜32行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/tum-stages/README.md?plain=1#L25-L32)|

<a id="metric-30"></a>

## 同点と順位

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search)|再集計|全景に分割を加えると位置と名前の一致は66枠から79枠、1位一致は42問中21問から16問。外れた6問でも元の枠は先頭と同点で残った。|[原文 30〜40行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/public-stills/README.md?plain=1#L30-L40)|

<a id="metric-31"></a>

## 語彙の範囲

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words)|再集計|50語で名前が合うのは626枠のうち12分類268枠。語彙内で画面の1%未満の114枠では、分割の追加で位置と名前が一致した数は19から28になった。|[原文 7〜25行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/public-stills/DETECTION.md?plain=1#L7-L25)|

<a id="metric-32"></a>

## 出力の中身

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct)|監査|Qwen の直接生成は38枚で正常終了し、物体が入ったグラフは0枚。説明文では13枚で完了し、25枚は出力上限に達した。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/public-stills/direct/README.md?plain=1#L5-L5)|

<a id="metric-33"></a>

## 物品と収納先

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links)|再集計|延べ2716件で位置228件、名前88件。両枠候補63件のうち物品から親への関係は0件、逆向き35件。|[原文 11〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/diagrams/README.md?plain=1#L11-L12)|

<a id="metric-34"></a>

## 候補と規則上の判定

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search)|再集計|12方式の延べ960問で候補を返したのは93問、規則上の confirmed は14問。48問は候補があっても unknown。|[原文 9〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/ego-search/README.md?plain=1#L9-L9)|

<a id="metric-35"></a>

## 過去の観測

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time)|再集計|DINOの候補返却は10問中、末尾1枚で1問、8枚で6問。5問が過去の画像。箱の所在は16方式で confirmed が0件。|[原文 7〜8行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/box-anchors/README.md?plain=1#L7-L8)|

<a id="metric-36"></a>

## 再確認の内訳

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay)|監査|合計24枚、16方式の3試行で384件。再確認192件のうちモデルの応答107件、候補なし2件、上流の失敗83件。|[原文 9〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/PILOTS.md?plain=1#L9-L9)|

<a id="metric-37"></a>

## 親の推定

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)|再集計|TUMの標準条件で得た14,156枠に幾何規則を適用すると、1,185枚のうち520枚に1,221件の親関係が付いた。終端での60問のうち検索先頭に親が付くのは4問だった。検出枠の親と、探したい物品の親を区別する。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/k2-detection/README.md?plain=1#L5-L5)|

<a id="metric-38"></a>

## 同一の質問と履歴

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history)|再集計|中央の1枚から履歴に広げると、TUMでは60問のうち候補がある問いが15問から43問になった。毎秒の記録から同じ履歴に広げる場合は42問から43問で、両側に候補のある42問中36問で観測時刻が新しくなった。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/k2-detection/SEARCH.md?plain=1#L5-L5)|

<a id="metric-39"></a>

## 再構成の範囲

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay)|監査|対象はTUM RGB-Dの6本とEgoViz-120の8本です。終端で質問する検索は計2,100枚。途中時点でコマを選び直すための追加177枚は別に集計します。検出は計2,277枚 × 5組の語彙で11,385回、条件別の記録は8,754件です。Qwen・Gemmaの出力はこの版の対象外です。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/K2.md?plain=1#L5-L5)|

<a id="metric-40"></a>

## 質問時刻の影響

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first)|再集計|机と箱で順位統合の先頭が延べ90問中35問で変わった。30問ではより新しく、5問ではより古い観測が先頭になった。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/deadlines/first/README.md?plain=1#L5-L5)|
|追試・追加分析　[動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all)|再集計|順位を統合したとき、延べ420問中112問で先頭が交代。新しい観測になったのは83問、古くなったのは29問。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/deadlines/README.md?plain=1#L5-L5)|

<a id="metric-41"></a>

## 再計算

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify)|監査|箱の質問で132ベクトルと計320列の全順序が一致した。|[原文 57〜57行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/DEADLINES.md?plain=1#L57-L57)|
|追試・追加分析　[98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit)|監査|初出のベクトルを使うと、延べ15,680列中26列で順序が変わった。先頭はすべて一致した。|[原文 47〜47行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/DEADLINE_ALL.md?plain=1#L47-L47)|

<a id="metric-42"></a>

## 撮影枚数

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control)|再集計|末尾1枚、8枚、60枚の順で10問中1問、6問、7問に候補。キーボードの候補は規則上も不明だった。|[原文 5〜21行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/box-history/control/README.md?plain=1#L5-L21)|

<a id="metric-43"></a>

## 立ち上げの影響

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost)|計時|GPU設定の268起動で起動待ちは稼働時間の0.1552%。1分未満の53起動では13.0862%。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/server-times/README.md?plain=1#L5-L5)|

<a id="metric-44"></a>

## 物品の検出

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series)|再集計|しきい値0.30で29/388区間、0.20で113/388区間の物品の位置が合った。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/diagram-series/README.md?plain=1#L5-L5)|

<a id="metric-45"></a>

## 収納先

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent)|再集計|しきい値0.20で物品と親の位置が合ったのは3区間8コマ。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/diagram-series/LINKS.md?plain=1#L5-L5)|

<a id="metric-46"></a>

## 所在と中身

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search)|再集計|検出4条件とも80問すべて不明。根拠まで合うのは0/80問。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/diagram-series/SEARCH.md?plain=1#L5-L5)|

<a id="metric-47"></a>

## 処理時間

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost)|再集計|2,705応答のうち上限に達した323件に19,559.90秒。全応答の51.4%。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/response-time/README.md?plain=1#L5-L5)|

<a id="metric-48"></a>

## 反復の検知

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix)|再集計|打ち切りの検知はQwenで121件中103件、Gemmaで49件中10件。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/response-time/PREFIX.md?plain=1#L5-L5)|

<a id="metric-49"></a>

## 関係を生成できた画像

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs)|再集計|211枚中Qwen単体で7枚、DINOの枠を渡して171枚。Gemmaでは75枚と176枚。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/response-time/GRAPHS.md?plain=1#L5-L5)|

<a id="metric-50"></a>

## 物品名と時刻

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history)|再集計|10問中7問で候補が出た。DINOと同じ枠・時刻はQwenで3問、Gemmaで7問。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/box-history/README.md?plain=1#L5-L5)|

<a id="metric-51"></a>

## 親を選べない出力

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders)|再集計|136件の競合のうち同じ関係で相手が違うものが121件。|[原文 31〜31行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/box-history/SEARCH.md?plain=1#L31-L31)|

<a id="metric-52"></a>

## 箱の60枚での関係生成

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses)|再集計|Qwen単体で0枚、DINOの枠を渡すと40枚で関係が残った。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/box-history/service/README.md?plain=1#L5-L5)|

<a id="metric-53"></a>

## 再判定と検索の1位

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine)|再集計|DINO単体で42問中21問、Qwenで再判定すると17問、Gemmaで17問。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/public-stills/refine/README.md?plain=1#L5-L5)|

<a id="metric-54"></a>

## 写真を1枚ずつ外す

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs)|再集計|27枚から1枚を除いた差の範囲は−10.3〜−7.5ポイント。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/public-stills/refine/PAIRS.md?plain=1#L5-L5)|

<a id="metric-55"></a>

## 再利用と新規要求

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[静止画38枚で再利用した判定と追加で実行した要求の区別](series/reproduce.md#still-cost)|再集計|以前の232件を引き継ぎ、追加の224件中139件が応答、85件は前段失敗。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/public-stills/refine/service/README.md?plain=1#L5-L5)|

<a id="metric-56"></a>

## Qwenの直接生成とDINO単体

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials)|再集計|388区間中140区間で位置、116区間で名前も一致。DINOの0.20のみで位置を拾えたのは57区間。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/diagram-trials/Q/README.md?plain=1#L5-L5)|

<a id="metric-57"></a>

## Gemmaの直接生成と親の誤り

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)|再集計|388区間中246区間で位置、174区間で名前も一致。3,308本の関係を出したが、正しい物品と親の関係は0件。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/diagram-trials/G/README.md?plain=1#L5-L5)|

<a id="metric-58"></a>

## 候補をQwenで選び直した場合

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q)|再集計|388区間のうち、DINOの追加で位置一致は244から245、名前まで一致は178から147へ。共通コマに限ると名前一致は149と147。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/diagram-trials/verifyQ/README.md?plain=1#L5-L5)|

<a id="metric-59"></a>

## 合成図での発見と収納先検索

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)|再集計|388区間で位置一致は最大250区間、名前も一致したものは最大178区間。グラフ14方式で80問のうち厳密一致は0問。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/diagram-trials/verifyG/README.md?plain=1#L5-L5)|

<a id="metric-60"></a>

## 3Dの物品と収納先を14方式で比較

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)|再集計|120問で1位の物品一致は最大14問。DINOのしきい値を下げると位置一致は761から1,193、1位の物品一致は11から7へ変化。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/render-v1/refine/README.md?plain=1#L5-L5)|

<a id="metric-61"></a>

## 別方向から追加撮影したときの検出

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views)|再集計|元の視点と追撮込みで、物品と時点252件のうち画素が見えたのは122件から252件、DINO標準の位置一致は85件から236件に増加。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/render-v1/refine/views/README.md?plain=1#L5-L5)|

<a id="metric-62"></a>

## 755枚の画像で異なる応答と一致を照合

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)|再集計|同じ755枚で両モデルのグラフに物体が残ったのは173枚。Qwenだけが55枚、Gemmaだけが193枚、両方で物体を得られなかったのが334枚。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/direct-replies/README.md?plain=1#L5-L5)|

<a id="metric-63"></a>

## TUMの先頭329枚でQwenが生成を終えられなかった理由

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits)|再集計|Qwenの直接生成で途中停止した318件のすべてで、出力は4,096トークン、文脈枠の残りは3,658トークン。最後の同じ関係が37件続いた。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/generation-stops/README.md?plain=1#L5-L5)|

<a id="metric-64"></a>

## TUMの追加コマでの直接生成

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q)|再集計|Qwenのグラフに物体が残ったのは1185枚中207枚。予備実験の画像を除いた1179枚では204枚。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/direct-replies/tum/Q/README.md?plain=1#L5-L5)|

<a id="metric-65"></a>

## 日用品の再判定の出力上限

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[生成上限を延ばした実験014と016の同一入力を照合する](series/reproduce.md#cap-extension)|再集計|512トークンで止まった47件は上限1,536で全件完了。消費した出力は513〜1,355トークン、中央値666。正解位置に対応した10件のうち正解は3件。|[原文 10〜10行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/generation-stops/extensions/README.md?plain=1#L10-L10)|

<a id="metric-66"></a>

## TUMの同じ写真で物体や関係が残るか

|資料|区分|観測内容または前提|該当箇所|
|---|---|---|---|
|追試・追加分析　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)|再集計|同じ89枚で物体を残したのはQwenが1枚、Gemmaが64枚でした。関係まで残ったのはQwenが0枚、Gemmaが63枚でした。|[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/1263e61e96aa2e1c5b1b7b30eb9c125072a44a90/reproduce/inventory/direct-replies/tum/RESULTS.md?plain=1#L5-L5)|
