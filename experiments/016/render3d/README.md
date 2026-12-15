# 収納履歴の合成データ

棚・多数の物を入れた箱・部屋・机・本棚・倉庫・複数箱・入れ子の順で r01〜r24 を割り当て、場面ごとに3配置を作る。各配置を3回撮った設定で、全景と近景を1枚ずつ描く。配置ごとに独立した相対時計を使い、T0 は0秒と0.7秒、T1 は60秒と60.7秒、T2 は120秒と120.7秒。動作が写っていない空白で正確な移動時刻を断定しない。近景で見えなくなった物を撤去として登録しない。

[配置の生成](layout.py) ｜ [描画](draw.py) ｜ [マスク照合](generate.py) ｜ [質問・照合ページ](../render3d_queries/README.md) ｜ [採点](../render3d_eval/README.md) ｜ [個別の失敗](../measurements/THREE_D.md)

## データと制約

- Blender 5.2のCyclesで作成した960×640の画像。全体は144枚。元画像と別に、物体ID、各コマの配置、座標、PNGマスク、EXRの物体番号、可視画素数、各ファイルのハッシュを保持。矩形は右端・下端を含めない。[正しい矩形と辺を与えた対照](../render3d_eval/reports/reference-144-v1/REPORT.md)で採点器を確認した。
- 画素があることと、特徴や印字を判別できることは別に記録。全144枚で延べ3,924個のうち2,634個に1画素以上あり。0画素の1,290個には、閉じた容器の内側にある372個も含まれる。試作v1は物体と棚の位置ずれのため除外。v2で内壁・底・高さを点検した。配置台本由来の正解と予測を分離し、合成画像での結果は実写での確認に含めない。
- 原本は `experiments/016/.local/render3d-v2`。全件の初期書き出しはレコード間に改行がなかった。原本のバイト列を残し、[正規化](../render_rest.py)で各画像の記録を連結した値との一致を検査し、同じディレクトリの `canonical` に正しいJSON Linesを生成した。[別実装でも照合](../render3d_eval/reports/canonical-144.json)。新規の解析は canonical を使う。推論側に渡すのは画像、時刻、識別子等で、台帳・マスク・設問を渡さない。
- 入れ子の r22 6枚は render-pilot-v1、残り138枚は render-v1。親子関係のある画面をまたいで同じ物を数える際は同一の物理IDを一度だけ数える。これは採点時の対応づけに限る。個体識別の性能は別に測る。
- 追加視点は倉庫6箱×3配置、入れ子3箱×3配置をT0とT2で調べる54枚。カメラ以外の配置・照明・在庫が同じことを照合。時刻は各時点から1.4秒以降。追加撮影後の条件は extra-views-v1 に分け、元の質問時刻以前の証拠に混ぜない。未撮影部分の新たな投影と、モデルが見つけた枠を分けて比較する。

## 再現

C:\SceneGraph で実行。既に書き出した記録は再検証される。描画し直す場合は新しい作業コピーを使う。Blender実行ファイルや環境が異なると、同じバイト列になる保証はない。元の保存物の照合と、新たに描画した結果の比較を分ける。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
uv pip install --python $p --target experiments/016/.local/exr --only-binary :all: --no-deps OpenEXR==3.5.5
& $p -B experiments/016/render3d/generate.py render3d-v2
& $p -B experiments/016/render3d/generate.py render3d-v2 --verify
& $p -B experiments/016/render_rest.py render-v1
& $p -B experiments/016/render3d/overhead.py run
& $p -B experiments/016/render3d/overhead.py measure
& $p -B experiments/016/render3d/second_pass.py run
& $p -B experiments/016/extra_views.py extra-views-v1
& $p -B experiments/016/extra_views_score.py all
& $p -B experiments/016/render_ceiling.py all
~~~

実推論は[共有キュー](../../development-01.txt)で順次処理。独立したGPUジョブを並行して起動しない。検索の再集計は[入れ子の例](../measurements/THREE_D.md)を参照。
