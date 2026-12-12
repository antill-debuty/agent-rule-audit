# Agent Rule Audit｜日本語

AIエージェントの指示書・状態ファイルの肥大化と、改訂時の重要制約の脱落を確認するローカルCLIです。Python標準ライブラリのみ。外部API・認証情報・ネット通信・自動上書きは不要です。

[English](README.md) · [監査手順](docs/REVIEW.md)

## 使い方

Python 3.9以上（3.11以上推奨）。ZIPを展開して、そのフォルダで実行します。

```sh
python audit.py inspect examples/before.txt --runs-per-day 8
python audit.py compare examples/before.txt examples/after.txt --locks examples/locks.txt
python audit.py budget examples/budget.json
python audit.py state-check examples/seen-before.jsonl examples/seen-after.jsonl
python -m unittest discover -s tests -v
```

| 機能 | 内容 |
| --- | --- |
| inspect | バイト数・文字数・行数・同一行の重複、ハッシュ、1日あたりの仮定読込量 |
| compare | 改訂前後に保護対象の全文行が存在するか検査 |
| budget | タスクごとの週次実行回数とファイル量から優先改善箇所を特定 |
| state-check | 既読状態のID欠損・追加・重複・ステータス変化を検査 |

`budget` は `examples/budget.json` を参考に、実際に読み込むファイルと週あたり実行回数を指定します。結果はタスクの並び順を示す1始まりの番号で出力します。`--max-weekly-bytes` を指定すると予算超過を終了コード1で検出できます。停止中のタスクは回数0です。参照ファイルはマニフェストの所在フォルダ内に限定します。

`compare` では `locks.txt` に絶対に残す制約を1行ずつ記述します。同じ文言が別の長い行に含まれているだけでは合格しません。ただし引用や矛盾まで判断できるわけではないため、実績に基づく意味の監査も必要です。

`state-check` は `{"id":"sample-001","status":"notified"}` のように、1行1JSONオブジェクト、IDと状態の2項目だけを検査します。旧ログを丸ごと退避し、旧ログから正しく取り出した照合表と移行先を比較してください。ID順は不問。重複ID・余分な項目・未指定の空基準を拒否します。通知済み等への状態更新は実際の成功を確認してから行います。

## 大切な注意点

- 削減率はUTF-8バイト数の測定・仮定読込量であり、実際のトークン消費や料金の削減率ではありません。
- 正確な一文が残っていても、後の矛盾する指示や例外で意味が変わる可能性があります。差分確認と回帰試験を省略しません。
- 状態ファイルの検査はIDと状態だけを対象にします。旧ログの抽出漏れや退避の完全性、実行成功そのものは別途確認します。
- 入力は変更しません。通常のJSON結果に本文やパスは出ませんが、ハッシュ・サイズや引数エラーも機密になり得ます。共有前に確認してください。
- UTF-8、通常ファイル、1ファイル10 MiBまで。終了コード0は完了/限定チェック合格、1はチェック不合格、2は入力異常です。
- 公開サンプルは架空データです。実務の機密をIssueに載せないでください。

MITライセンス（LICENSE参照）。
