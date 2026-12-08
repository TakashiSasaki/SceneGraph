# 実験010：方向・ID・質問文

009の暫定確認済み20画像（wearing 10、object_on 10）と同じ正例両端BBoxを使用。各画像でID割当2通り（subject=n1/subject=n2）×関係方向2通り×質問文2通り、160問。表現neutralは「関係が画像で見えるか」、contrastは「指定方向・逆方向・なしのどれか」。どちらも同じ物体情報・関係定義・画像を渡す。neutralはyes/no/uncertain、contrastはforward/reverse/neither/uncertain、指定方向の正例はforward、逆方向の正例はreverse。IDではなく実際の物体と質問の向きを採点する。GT正方向は003、逆方向は助手の暫定視認（人間の独立確認未済）。同じ画像の繰返しと異なる選択肢、20画像の種類の偏りに留意し、モデルの一般的なバイアスとは断定しない。推論はQwen3-VL 4B Q4_K_M、b12751、temp0、seed20261208、context4096、cache_prompt false、同一画像、schema制約。質問条件は固定順で順序効果あり。全要求、生応答、時刻、画像hashを保存。モデル重みはGit外。

初期実行中・結果集計前に追加：質問文の効果と回答形式の差を区別するため、同じyes/no/uncertain形式の別表現を80問追加する。固定順・同じ候補・方向・生成設定。runs-altに保存する。
