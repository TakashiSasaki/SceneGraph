# 親箱を候補に入れてもP7の収納関係は逆になった

2026年12月22日 JST。[赤いボトルが入った箱](README.md)を対象に、[推論前に固定した64要求](PLAN.md)の結果を調べた。正しい辺は **P7 → inside → S2**。正しい親箱を候補に入れた8入力ずつで、GemmaもQwenも成功は0件。物品と箱を両方出力した例でも向きが逆になった。

**[全64件をブラウザーで見比べる](review.html)**　Gitで取得した `reproduce/cases/box/review.html` をそのまま開ける。GitHubでは [HTMLを保存](https://raw.githubusercontent.com/TakashiSasaki/SceneGraph/evidence-p7-20261222/reproduce/cases/box/review.html) してから開く。写真とモデルの応答を埋め込んでいるため、通信や追加ライブラリは不要。表計算には[1要求1行のTSV](trials.tsv)を使える。

## 正しい直接の親を渡した場合

|各モデル8入力|形式検査を通過|P7とS2が残り種類も一致|P7がS2の中|S2がP7の中|S2がP7の上|
|---|---:|---:|---:|---:|---:|
|Gemma 4 E4B|6|3|0|3|0|
|Qwen3-VL 4B|8|5|0|0|4|

最後の列は出力を読んで追加した診断。事前の `reverse` は逆向きの `inside` だけなので、Qwenの `on` は含まない。正答の条件を緩めていない。実写での一般的な性能を示す結果ではなく、同じ合成画像と既知の失敗例に対する反復である。

|比較画面の番号と候補|Gemma 全景|Gemma 局所|Qwen 全景|Qwen 局所|
|---|---|---|---|---|
|11　元の12個とS2|形式不正|形式不正|S2なし|S2なし|
|13　P7とS2のみ|P7なし|S2 inside P7|S2 on P7|S2 on P7|
|15　P7、S2、N2の順|P7なし|S2 inside P7|S2 on P7|S2 on P7|
|16　P7、N2、S2の順|S2 inside P7|両方なし|N2 on P7、S2なし|N2 on P7|

「なし」はモデルが出力しなかったID。入力にはS2がある。11ではGemmaが全景・局所とも元の12個の品名をすべて空欄とし、親箱のIDも出さなかった。13の局所では両モデルが2個とも正しい種類で返したが、P7を相手側にした。物体を絞るだけでは正しい収納先を記録できなかった。15と16は箱の提示順を変えた場合で、Qwenの局所では先に挙げた箱からP7への `on` に変わった。

## その他の入力と検査

- 1〜10の既存の並べ方では、直接の親S2に対応する指定IDはどの入力にもなかった。Gemmaは14/20、Qwenは20/20件が有効。シャッフルで提示できた重複候補を認めても正しい辺は両モデルとも0件だった。
- 12と14の外箱N2だけを加えた対照では、Gemmaは3/4、Qwenは4/4件が有効。P7から外箱への `inside` は両モデルとも0。14のQwenでは全景・局所とも逆向きの `N2 on P7` があった。
- 全体で55/64件が有効。無効9件はすべてGemmaで、品名の空欄があり、1件はID重複もあった。評価に使えた55件でP7を主語とする辺は1本もなかった。
- 元のGPU版Gemmaと同じ2入力では、全景の応答本文は変わらず、局所では `n901 inside n193` が `n5519 inside n193` に変わった。どちらもボトルを親にした誤りである。
- 次に[出力欄の順序だけを変える比較](order/PLAN.md)で、向きがどこまで変わるか調べる。箱の提示順と出力欄の順序を区別する。

## 出力を生応答から組み直す

公開版の [`f5e6651f`](https://github.com/TakashiSasaki/SceneGraph/commit/f5e6651f8e64ebd0901767a1c35eed0a6fd8c98d) でCPU推論を実施。11時08分48秒から12時14分18秒までの約65分30秒。GemmaとQwenを1回ずつ起動し、受付まで5.17秒と6.61秒。GPUで別の実験を同時に実行したため、経過時間は参考値。

[軽量な導入手順](../../MINIMAL.md)の手順1と2を使う。版を固定するには `--branch evidence-p7-20261222`。元のPC、モデル、GPU、PyTorchは不要。

~~~powershell
& $p -B -X utf8 reproduce/restore.py cpu-p7-first
& $p -B -X utf8 reproduce/p7.py first --verify
& $p -B -X utf8 reproduce/p7_review.py first --check
~~~

[配布データ](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-p7-20261222)の241ファイルから入力、HTTP応答、復号結果、選んだ試行と時間を照合する。比較の照合値は `09f55ad466d6f52c2ea8d17b54a746c6c4af4d78b56a6d6c66e18d2e798d5bfd`。最後の行で、再生成したHTMLとTSVがGit保存版とバイト単位で一致するか確認する。モデルから新規推論する場合は[実行手順](PLAN.md#試し方)で別のラベルを使う。
