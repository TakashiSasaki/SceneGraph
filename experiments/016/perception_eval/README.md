# 時系列の収納動作と検出を同じ映像で比較する

[実写の取得・検証](../perception_media/README.md) ｜ [検出条件](PLAN.md) ｜ [検出採点](SCORING.md) ｜ [動作と日本語検索の条件](ACTIONS.md) ｜ [実行列](../../development-01.txt)

## 照合範囲を揃える

- DINO単体は対象の物品・容器が映像中で同時に見つかったかを調べる。5種の102個体、標本上の2,246枠、公開注釈のある二者動作70件。2つの群分けで5回ずつ、620枚に6,200要求。スコア閾値を変えて計2,480結果。領域が重なっても収納完了の証拠とはみなさない。
- 動作判定は204区間それぞれにQwen単体、Gemma単体、DINOの補助付きQwenとGemma。単体への408要求を固定済み。DINO側の結果を照合してから同じ408枠の実プロンプトを別途固定する。DINOの答えを補助入力にするのは、5種類の語に対応する位置情報だけ。生の指示と各返答を保存し、箱に入れるふりと実際の投入を区別する。
- 動作の公開正例はペンとかばん8件を含めて78件。物体名と入れ物の種類、向き、時刻の一致を一対一で測る。同数の対応が可能なとき時刻が各区間中央に近い組を優先。混同は主条件の対応済み行を外した残りから求める。動作時刻に容器枠の注釈がないとき位置は未確認。未対応の出力を直ちに誤案内とは数えない。
- 日本語の検索は25本×4品目で100件。質問は固定の種類ごとの最終の出し入れで、検索の対象語を明示している。公開の出し入れ動作がある33件を対象とし、残りの67件に提示した回数を別集計。最後の動作は公開の終端時刻、同じ終端の場合は開始、IDの順。予測は根拠のコマと同時刻のタスク識別子順。記録内の同時刻の数も残す。他の場所を含む自然文検索、完全な収納経路と実物個体の証明はここでは扱わない。

## 再開と再照合

通常は開発実行列から起動。スクリプトはリポジトリ直下の `.local/sgg-env/Scripts/python.exe -B` から使う。生の要求・試行・応答は本フォルダーの `.local/runs/`、検出と動作の出力は predictions、照合表は assessment に入る。研究用のローカル環境ではフレームを最初に照合する。GPU処理の起動中は同じものを並行実行しない。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/perception_eval'
& $p -B -m unittest discover -s $d
& $p -B "$d/detect.py" check
& $p -B "$d/action.py" solo check
~~~

[登録](registration/)を確認した後の検出は `detect.py D`、動作判定は `action.py solo Q` と `action.py solo G`。DINOの検出を再集計後に `action.py augmented freeze` で補助付きのプロンプトを登録し、同様に Q と G を実行する。初回集計では次の照合コマンドに `--save` を追加し、続けて引数なしで同じ生成物になるかを検査する。動作の再集計は答えの根拠と原画のハッシュまでたどる。

~~~powershell
& $p -B "$d/detect.py" derive
& $p -B "$d/location.py"
& $p -B "$d/action.py" solo derive
& $p -B "$d/assess.py" solo
& $p -B "$d/action.py" augmented derive
& $p -B "$d/assess.py" all
~~~
