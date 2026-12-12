# A small maintenance review / 定期メンテナンス

Use this checklist when the operator requests a review (weekly if useful, or after a failure). Do not schedule automatic self-rewrites.

1. **Freeze the baseline.** Keep the original prompt and state files in a private archive. Verify the raw archive hash. List actual runtime, tools, frequency, access boundaries, recent failures, and the current authoritative rules. Redact identifiers, secret values and customer data before any external review.
2. **Find the costly or fragile part.** Measure recurring reads with `budget`. Lock exact lines with `compare`. Prefer a different reviewer for semantic contradictions, missing fallback paths and obsolete rules; compare with 2–3 real run summaries. Keep healthy files unchanged. A byte count does not measure the provider's real context.
3. **Make a small proposal.** Change at most three things per review. For each added rule, consolidate or retire a redundant rule where safe. Never remove a necessary safety rule just to meet a size target. Separate archive logs from the active index; do not append a diary for empty checks.
4. **Test before adoption.** Verify baseline and candidate against locked rules, review the actual diff, test representative success/no-change/authorization/error paths, and check state projections if migrating. Preserve actual permission controls. Explicit operator authorization still governs state changes.
5. **Verify and roll back if needed.** Read back the applied version, compare it to the candidate, check the next real run and record a short result. If behavior regresses, restore the prior version and investigate. Keep implementation evidence separate from claims about expected savings.

## 監査時の確認項目

| 対象 | 確認すること |
| --- | --- |
| 固定制約 | 投稿・削除・公開・費用・権限の境界が失われていないか |
| 根拠 | 実績と指示に矛盾がないか。未検証と成功を混同していないか |
| 例外 | 404、認証切れ、利用枠、タイムアウトを区別し再試行に上限があるか |
| 状態 | 実際の送信・処理成功前に既出や成功として保存していないか |
| 負担 | 頻度×読込量の大きいものを優先。健康なファイルは無理に削らない |
| 反映 | 原本退避・差分・回帰試験・読戻し・次回の動作確認があるか |

The CLI checks are only mechanical evidence. They cannot authorize actions, detect every conflict, or make a workflow secure.
