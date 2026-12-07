# 失敗例の原因調査

[FAILURE_ANALYSIS.md](FAILURE_ANALYSIS.md) が結論と制約。`../001` の実験記録と入力を変更せずに調査し、もとのスコアと新しい事後分析を区別する。調査開始時の基準コミットは `8b0d520d714299ab79638d4d21c70ff74a094b06`。

## 再解析・再実行

作業ディレクトリをリポジトリルートにし、`experiments/001/REPRODUCE.md` に従ってモデル・画像・環境を準備する。元画像と重みは同じhashを使用する。初回と異なるモデル・driver・runtimeは別条件で記録する。既存のresultを保持するため、再実行はコピー先で行う。

- `python experiments/002/audit_saved_outputs.py`：旧Qwenログの出力形状と条件付き関係を再解析。
- `python experiments/002/audit_reltr_queries.py`：旧RelTRの生テンソルから全queryを再解析。旧RelTR sourceを `../001/REPRODUCE.md` 記載の場所に配置する。
- `python experiments/002/qwen_cap_probe.py --separate`：同一画像、2B/4B、上限768/2048。標準出力と標準エラーを分離。未指定時は最初の混在ログ条件を再現する。
- `python experiments/002/qwen_constrained_prompt_probe.py`：具体例と件数制限を同時変更した探索条件。`--neutral-example` は例だけを整合したプレースホルダーに変更した追試。先の例はノード参照が不整合なのでそのまま利用しない。
- `python experiments/002/analyze_separated_probes.py`：両種の分離ログを再解析。3条件すべてのrunが必要。
- `python experiments/002/dino_phrase_probe.py`、`python experiments/002/dino_blank_probe.py`：同一モデルで語彙と閾値を変更した診断。`python experiments/002/analyze_dino_probes.py` は前者のIoUを再計算する。
- `python experiments/002/make_failure_overlays.py`：注釈とRelTR queryのBBoxを重ね合わせる。画像の出典と利用条件は `../001/ATTRIBUTION.md`。

追加のQwen試験はb12751-532d67426、seed 20261208、temperature 0、context 4096、GPU layers 99。各runは異なるプロセスで実行し、時刻・コマンド・画像hash・stdout・stderr・終了理由を保持した。DINOは保存されたmodelのrevisionを使用し、前処理・閾値・出力を保存した。いずれも各条件1画像であり、性能を一般化しない。
