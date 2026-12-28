# 合成図の連写でDINO・Qwen・Gemmaを比較する

**[12コマずつ比べる画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/diagram-trials/view.html)** ｜ [元の応答からの再計算と再推論](../../DIAGRAM_TRIALS.md) ｜ [DINO単体の対照](../diagram-series/README.md) ｜ [実写38枚の場合](../public-stills/refine/README.md) ｜ [分析カタログ](../../../catalog/README.md) ｜ [候補の再判定が途中で止まった理由](../generation-stops/README.md)

[全14方式を一つの表で比較](verifyG/README.md)し、[同じ候補を送ったときのモデル別の採否](verifyG/same-candidates.tsv)も確認できます。

棚、箱をいっぱいにした場合、部屋、机、本棚、倉庫、複数の箱、多段収納の8場面です。1場面3回、1回12枚の計288枚を使いました。台本で見える物品と撮影回の組は388区間です。隠れた194区間と短く見える札24区間は別扱いです。同じ物品が複数の撮影回に登場するため、独立した388個の品物を撮影したものとしては扱えません。

Qwenは `Qwen3VL-4B-Instruct-Q4_K_M.gguf`、Gemmaは `gemma-4-E4B-it-Q4_K_M.gguf`、検出器はGrounding DINO Tinyです。使用した方式は下の段階別の一覧で確認できます。R0は説明文、R1は直接生成、R2は検出器、R3は検出器の候補を再判定、R4は再判定するモデル自身の候補も追加します。R6は両モデルが直接生成した候補を使い、withDだけ検出器の候補も足します。末尾のQ、GはそれぞれQwen、Gemmaを表します。

## どの表を使うか

|分析したいこと|選ぶ表|条件と読み方|
|---|---|---|
|少なくとも1回発見できるか|[場面別と全体](verifyG/graphs.tsv)|一度でも位置が対応した区間は position。位置と名は named、正しい親と関係が対応したものは edge|
|見落としと未処理はどの程度あるか|[同じ区間の比較](verifyG/pairs.tsv)|scope が all なら見える全区間、joint なら両方で正常に処理できた同じコマだけに絞り、再び区間ごとに採点する|
|親が違うのか、そもそも親の枠がないのか|[物品別](verifyG/windows.tsv.gz) と [元の対応](verifyG/matches.jsonl.gz)|both は同じコマで物品と親の位置がそろうこと、edge は親の相手と関係の種類の両方が正しいこと。回の途中で親と物が別々に見えただけでは不可|
|説明文に物品名が出たか|[説明の成否](verifyG/captions.tsv) と [名称の言及](verifyG/caption-names.tsv)|日本語の名前を正規化した上での部分一致。言い換え、英訳、個数、位置、同じ物かどうかをこの数字では判断できない|
|質問時点に所在や中身が分かるか|[80問](verifyG/search.tsv) と [質問の対ごとの内訳](verifyG/search-pairs.tsv)|全80問で結果を得られた割合を読み、左右とも採点できた共通の質問だけで厳密一致の変化を見る。説明文に位置情報の採点はない|
|DINOを加えて得たものと失ったもの|[追加前後のコマ](verifyG/additional.tsv) と [8場面の差](verifyG/dino-scenes.tsv)|a はR6で両モデルの候補を使用、b はさらにDINOを追加。all は全体、joint は両方式に共通の有効なコマに絞った数。exclusive は相手が失敗したコマでしか発見できなかった区間|
|候補として存在したのに落ちたのか|[物品ごとの経過](verifyG/availability.tsv.gz) と [場面ごとの内訳](verifyG/candidate-losses.tsv)|同じ物品とコマについて、前段失敗、空の候補、重なる枠なし、生成失敗、枠の不採用、割当なし、名前違い、名前一致の順に分類|
|長い返答はどの上限に達したか|各再判定の `limits.tsv` と `budgets.tsv.gz`|出力のみ、入力と出力の合計、両方同時を分ける。候補が空でモデルを呼ばなかった場合は集計しない|
|推論にかかった時間と失敗の理由|各段階の `messages.tsv`、`calls.tsv.gz`、`flags.tsv.gz`|入力、生成、出力上限、無効な形式、未呼び出しを区別する。段階ごとに追加した処理だけを収録|

上の表のうち `additional.tsv`、`dino-scenes.tsv`、`availability.tsv.gz`、`candidate-losses.tsv` はGemmaでの再判定です。Qwenでの比較には[コマ別](verifyQ/additional.tsv)、[場面別](verifyQ/dino-scenes.tsv)、[候補別](verifyQ/availability.tsv.gz)、[段階別](verifyQ/candidate-losses.tsv)を選びます。直接生成も含む全方式を組にした表は [pairs.tsv](verifyG/pairs.tsv) です。

## 撮影回と質問の時刻を合わせる

1. 比較画面は画像も含めて端末内で開けます。左右の方式を選び「差のある例」を押すと、位置・名前・親子関係のどれで違ったかを確認できます。緑の実線が台本、橙の破線が対応する枠です。
2. 「両方が処理できたコマのみ」で、比較できる区間の数を確認します。ある方式だけが処理できる難しい画像を外すため、全区間の成績も併せて見ます。「この場面のTSVを保存」では見えなかった区間も含めて撮影回、コマ、物品、方式を記録できます。
3. 画面下の「質問時刻を表示」で、採点に使える最終コマに戻れます。以降のコマに目当ての物がある場合でも、その証拠を前の時点の回答に使えません。上のコマと下の質問は同じ場面の中で独立に選べます。
4. 合成図には別名や文字が描かれていない質問、箱を完全に調べた証明が必要な質問などがあります。[台本で分かる範囲](../diagram-series/SEARCH.md)も確認してください。

## どの段階から読むか

以下の各段階で、その時点までの方式を比べられます。累積の比較表を合算しないでください。各段階の `frames.tsv.gz`、`windows.tsv.gz`、`questions.tsv`、`tasks.tsv` と `responses.jsonl.gz` はその段階で追加した方式の記録です。

- [Qwenの説明と直接生成](Q/README.md) ／ [元の応答](Q/responses.jsonl.gz) ／ [物品別の採点](Q/windows.tsv.gz) ／ [質問別](Q/questions.tsv)
- [Gemmaの説明と直接生成](G/README.md) ／ [元の応答](G/responses.jsonl.gz) ／ [物品別の採点](G/windows.tsv.gz) ／ [質問別](G/questions.tsv)
- [Qwenで4種類の候補を選び直した結果](verifyQ/README.md) ／ [元の応答](verifyQ/responses.jsonl.gz) ／ [物品別の採点](verifyQ/windows.tsv.gz) ／ [質問別](verifyQ/questions.tsv)
- [Gemmaで4種類の候補を選び直した結果](verifyG/README.md) ／ [元の応答](verifyG/responses.jsonl.gz) ／ [物品別の採点](verifyG/windows.tsv.gz) ／ [質問別](verifyG/questions.tsv)
