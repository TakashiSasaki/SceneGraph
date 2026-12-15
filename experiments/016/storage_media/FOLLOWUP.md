# 016　自然文を先に確定する追試

[初回](RESULTS.md)の54応答中36件で、理由欄に分類語が1語だけ入っていた。うち19件ではその語と分類欄が一致しなかった。**回答文を先に生成して保存した場合に、理由を読めるようになるか、場所と判断の根拠が具体的になるか**を調べる。

## 比較する処理

1. [初回の設定](SEQUENCE_QA.md)と質問・時刻・対象画像・モデル・生成パラメーターを合わせる。全60条件の提示画像を再作成し、初回の台帳にあるJPEGのSHA-256、匿名IDと実コマの対応、質問時点に照合する。初回の回答内容、事前の分類や見解は読み込まない。
2. まず各モデルで30件の質問を処理する。時刻順の画像と質問を提示し、場所、目印、映像で分かることや曖昧な点を日本語で答えるよう求める。分類語、JSONスキーマ、根拠IDを列挙する指示は与えない。出力した自然文はそのまま台帳に確定し、後段で書き直せない。
3. 同じモデルの自由回答を全て記録してから、同じ質問、同じ画像、確定した自然文を独立したリクエストに入れる。主な主張の分類 `category`、根拠画像 `evidence_frames`、位置の抜粋 `position` だけを求める。上流の失敗・途中切れがあれば分類に渡さない。上流の応答IDと本文のSHA-256を後段に結び付ける。
4. 各段60件、両段で120件を予定する。手首の画像がない3問は各段でモデルごとに同一要求を再利用できる。全件成功なら各段54回、計108回の実推論となる。初回の出力を再利用する要求はない。
5. [事後の照合](followup_compare.py)では初回と追試の入力、サーバーの元の応答、親となる自然文、分類に渡した文、根拠の実コマIDを確認する。回答のうち分類語1語の件数を集計し、分類・案内した場所・根拠を質問単位で対照する。手首を実際に追加した質問同士も比較する。

追試で分類欄と自然文欄の同時生成をやめたことで、単語が矛盾する件数そのものを直接比較しにくくなる。自然な文章が増えても、その内容が正確とは限らない。事後判定は同じモデルが画像を再び見て答えるため、元の文章にない根拠を足したり、本来の意図を取り違えたりする可能性がある。実際の案内は、位置の抽出欄と自然文の両方で点検する。事前候補との一致は人による独立判定の代わりにならない。

## 再現

リポジトリ直下で実行する。元の `storage-qa-v1` を変更しない。CPUテストは初回の固定した台帳と既存の比較結果を読み、模擬応答を別の一時フォルダに作る。`prepare` は入力照合と最初の60要求の事前登録まで。

```powershell
& .local/sgg-env/Scripts/python.exe -B experiments/016/storage_media/test_sequence_followup.py -v
& .local/sgg-env/Scripts/python.exe -B experiments/016/storage_media/sequence_followup.py storage-qa-v2 prepare
```

GPUで両モデルを順番に実行する。初回と同様に途中で再開できる。

```powershell
& .local/sgg-env/Scripts/python.exe -B experiments/016/storage_media/sequence_followup.py storage-qa-v2 prepare Q G
```

両段の終了後、CPUで照合する。

```powershell
& .local/sgg-env/Scripts/python.exe -B experiments/016/storage_media/followup_compare.py storage-qa-v2
```

実行台帳は `.local/runs/storage-qa-v2/`、時刻と分類、各質問の対照表は `.local/comparisons/storage-qa-v2/<集計ハッシュの先頭16文字>/`。元の `storage-qa-v1` と出力先を分ける。
