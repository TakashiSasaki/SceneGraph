# 実写14収録のR2-DとR2-geo

[区分別の実行表](plan/runs.tsv) ／ [選択法と対応条件](plan/methods.tsv) ／ [入力とコードの固定値](plan/lock.json) ／ [既存の箱の収録の照合結果](control.jsonl)

TUM 6本と EgoViz 8本で、[一括認識の選択処理](../frame_one/split.py) と [段階認識の固定表](../frame_stage/plan/runs.tsv) に入力をそろえた。新規のモデル実行は未実施。今回の確認対象は、全収録の計画、既存の箱の収録の保存結果、CPUでの再生・再開テストである。

## コマの重なりと追加処理

|区分|対象|コマ|親の記録を参照|新規コマ|新規照会|
|---|---|---:|---:|---:|---:|
|k2|K2|2,100|2,100|0|0|
|equal|K1_equal のうち K2 外|1,400|37|1,363|6,815|
|rest|K3 のうち K2 と K1_equal の外|13,362|473|12,889|64,445|
|shuffle|K4 の独立実行|2,100|0|2,100|10,500|
|計||18,962|2,610|16,352|81,760|

- 56区分のうち40区分を新規実行する。残る16区分は別の実行台帳から参照する予定。親に未完や欠損があれば検査が停止し、ほかの台帳の結果で埋めない。
- k2 は [recognition.py](../recognition.py) の tum-k2-v1 または ego-k2-v1 を参照する。例外の ego_7115c084e3af は k2 に box-k2-v1、equal と rest に box-gap-v1 を使う。共有の ego-k2-v1 にもある同じ60コマは重ねて数えない。この作業では共有2台帳の実測完了を確認していない。
- K0、K1、K2 は k2 から必要なIDを抽出する。K1_equal は k2 と equal、K3 は k2・equal・rest を時刻順に戻して抽出する。K3 は16,862枚。K4 は元の K2 と同一の画像集合を frame_id のハッシュ順で別途提出する。画像間の回答や特徴を渡さず、新規全区分でキャッシュを無効にする。
- 1コマあたり5照会を共有して2条件を出す。物理的な出力予定は37,924件。K0、K1、K1_equal、K2、K3、K4への再利用を含めた論理的な対応は計49,808件。異なる選択法に重なるコマや、同一画像を扱うK4を独立した撮影例と解釈しない。

## 再利用を照合した収録

[照合記録](control.jsonl) は既存の ego_7115c084e3af に限定。画像の時刻と画素、各要求の入力と出力、保存された生配列、採否の履歴、最終のグラフを照合した。

|区分|コマ|生配列|R2-DとR2-geo合計|R2-Dの延べ枠数|幾何推定の辺数|
|---|---:|---:|---:|---:|---:|
|k2|60|300|120|346|69|
|equal|37|185|74|215|69|
|rest|473|2,365|946|2,653|656|
|計|570|2,850|1,140|3,214|794|

この収録の照会と記録はすべて正常終了だった。枠数は同じ物品の複数時刻での検出を含む。R2-geo の inside は候補の中心点が入る、より大きい容器矩形のうち最小のものを親にする幾何推定。物理的な収納の正解や個体の追跡は評価していない。

## コマンド

リポジトリ直下で実行する。CPUでの照合とテストには元の映像と既存の元台帳が必要。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/frame_dino'
& $p -B "$d/schedule_dino.py"
& $p -B "$d/schedule_dino.py" --box
& $p -B "$d/test_frame_dino.py" -v
& $p -B "$d/run_dino.py" plan tum freiburg1_desk equal
& $p -B "$d/run_dino.py" verify ego ego_7115c084e3af rest
~~~

新規区分には次の手順を使う。**run だけがGPUを使用する。** prepare は任意。run は初回に全コマを登録し、その後は未完のコマから再開する。--next の数はコマ数。verify --partial は終了済みの先頭部分が少なくとも1コマある場合に使う。部分的な結果を全件と扱わない。

~~~powershell
& $p -B "$d/run_dino.py" prepare tum freiburg1_desk equal
& $p -B "$d/run_dino.py" run tum freiburg1_desk equal --next 2
& $p -B "$d/run_dino.py" verify tum freiburg1_desk equal --partial
& $p -B "$d/run_dino.py" run tum freiburg1_desk equal
& $p -B "$d/run_dino.py" verify tum freiburg1_desk equal
~~~

実行表の action が run の行は `run <dataset> <clip> <part>` の完了後に `verify <dataset> <clip> <part>` を行う。verify の行は親の台帳への追記が終わった後に検査だけ行う。実行表の path は experiments/016 からの相対パス。自動投入や他区分の連鎖実行はしない。

## 後段のR4からの参照

~~~python
from pathlib import Path
import sys
sys.path.insert(0, str(Path("experiments/016/frame_dino").resolve()))
import run_dino

key = ("ego", "ego_7115c084e3af", "k2")
folder = run_dino.location(*key)
by_frame = run_dino.verified(*key)
for frame_id, arms in by_frame.items():
    entry = arms["R2-D"]
    if entry["outcome"] == "ok":
        candidates = entry["nodes"]
        evidence = folder / entry["source_ref"]
~~~

verified は `dict[frame_id][condition]` を返す。condition は R2-D と R2-geo。各行は従来の recognition.export と同じ形式で、source_ref は実行フォルダからの相対パス。順序は split.choose による提出順。predictions.jsonl 自体は時刻順。問い合わせに失敗した場合は upstream_failed で、成功した空検出と分けて扱う。正常でない場合は後段でも成否を保持し、候補無しとして成功扱いしない。

通常の verified は要求内容、モデル、履歴、全試行の成果物のSHA-256、選択した応答、Dの後処理と最終記録を検査する。`verified(*key, deep=True)` と CLI の verify はさらに [元画素の復元](../frame_inputs/replay_inputs.py) と [保存配列からの復号](../objects_replica/record/reconstruct.py) を行う。生配列と保存応答が検査できても、検出や位置関係の正しさを保証するものではない。

## 入力・生記録・復旧

- 元映像と選択順をハッシュで照合し、PNGはキャッシュまたは動画から逐次復元してRGBまで検査する。K4で復元順と提出順が異なる場合の一時領域はこのフォルダの .local/ に限定する。
- [既存のDINO要求](../../015/run_detector.py) に [既存の5語群](../recognition.py) をそのまま使う。Grounding DINO Tiny の出力から得点0.20超を保存し、0.25で復号した登録名、得点0.30超の枠を使う。座標を正規化・境界補正し、同名 IoU 0.50 以上を抑制する。件数上限は設けない。R2-D は辺を持たず、R2-geo は同じ候補から辺を作る。
- 新規実行は runs/fd-v1-{dataset}-{clip}-{part}/ に限定する。manifest.json、recipe、sources.jsonl に設定・処理系・入力順、[Journal](../../015/sg_log.py) の tasks.jsonl、attempts.jsonl、artifacts.jsonl に依存元、開始・終了、再試行、採用応答と各ハッシュを残す。各試行の raw 配下に input.json、output.json、検出時に raw.npz を保存する。実行中は既存の共通GPUロックと書き込みロックを用いる。
- verifier は起動中の台帳を修復せず、検査中に状態が変われば停止する。途中終了後に同じ run で再開する。判定・集計の前には全件 verify を行い、失敗数も確認する。
- CPUテスト8件は既存の実応答を一時領域で模擬応答として利用した。新規測定には含めない。K4 の要求順、部分実行からの再開、処理中の割り込み、入力の取り違え、失敗と空検出の区別、原配列の改変、計画の重複、TUM・EgoViz の未保存コマ復元を含む。
