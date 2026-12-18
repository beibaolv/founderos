# FounderOS operations and release audit

This is a read-only public research product, not a financial or payment verification service. Keep the existing collector schedule, independent reports and Human Decision Map URL. Do not use the audit to collect commercial data or grant permissions.

## Pin and verify

1. Check main head and open/in-progress Actions before editing. Use a clean checkout of that SHA, not an old version label. If another run is writing, wait; never force-push.
2. Run `python -m unittest discover -s scripts -p test_collect.py -v` and `python -m unittest discover -s scripts -p test_verify_release.py -v`.
3. In `web`, run `npm ci && npm run build && node test-product-watch.mjs`. From root compare `dist/index.html` to `index.html`, and each `dist/assets/*` to the matching root asset. Existing historic assets stay in Git.
4. Run `python -m pip install playwright && python -m playwright install chromium`; run `python scripts/test_web.py` (historical fallback), `FOUNDEROS_TEST_LATEST=1 python scripts/test_web.py` (offline replay of actual observations plus new reviewed evidence), and `python scripts/test_actual_web.py` (unaltered latest; complete outage, retry, actual data, and cached in-memory snapshot). No synthetic fixture is published. CI is required if local Chromium is unavailable.
5. Validate release branch CI before a non-force update of main. Re-read main; if it advances, inspect the new changes and rebase/retest or stop. Wait for actual main CI, collector (when source/research changes require it) and Pages Actions.
6. Fetch a fresh clean checkout of deployed main. Run `python scripts/verify_release.py --production --baseline <previous-reviewed-main-sha>`. Exact replay must match all four embedded sections from previous immutable snapshots and checked-in manual research; this is deliberately expected to fail on branches where manual research has changed but latest hasn't been collected. The audit does not collect or regenerate JSON. It checks adapter identities/counts, current immutable latest, full replay, Pages HTML/referenced JS/CSS/legacy/latest bytes and raw main latest, plus old history blob identity against the previous commit. A time-of-check race is a failure to reconcile: re-pin and retry after Actions settle. Do not lower a check to get green.
7. Record actual SHA, CI links, counts, unknowns and test output in PIPELINE. A replay isn't a new observation. A green technical audit doesn't mean market fit or business validity.

## Incident response

| Symptom | Safe recovery |
|---|---|
| Partial source outage | Use latest's per-source failed status and null current health, retain previous history; inspect Actions for status/error. Retry existing permitted adapter only after transient error clears. Never treat missing as zero, never scrape blocked sites. |
| Total collection failure | Existing collector preserves previous latest, Actions is red; UI may show older batch. Investigate the actual failed run and source rules, then manually dispatch the existing collector once only after root cause resolves. No new task or expanded permission. |
| Pages/asset mismatch | Check deployment job and main head, confirm a clean rebuild, verify expected index/asset hashes. Do not overwrite old assets/history; if required, revert the offending **code** by an ordinary reviewed commit, not reset/force-push or reverting collected snapshots. |
| Invalid/stale/latest unavailable | Raw → Pages latest → historical fallback; if all unavailable UI exposes history link and retry. Existing loaded snapshot remains visible on refresh failure. Treat displayed batch date as observation age; check Actions for failed attempts. |
| Replay differs | Compare actual latest commit and source research SHA. A reviewed change awaiting successful collector is not a new snapshot; do not manually rewrite history or latest. If output is wrong, fix code/tests, then rerun normal collector. |
| New commercial source requests payment or authorization | Keep UNKNOWN, do not sign terms, create account, obtain secrets or pay without Founder approval. |
| Browser local preference loss | Watch/stage/focus are browser-local only; no server upload/sync/restore. Research history stays public and intact. |

Current source families are bounded, not comprehensive; real history grows naturally. Until independently validated typed buyer/payment/performance evidence and equivalent time windows exist, no positive gate, combined opportunity score, commercial growth, ARR, retention, or GO can be inferred.

## V3.0 independent acceptance and ongoing monitoring

Run the full Python suites (including `test_positive_evidence.py`, `test_opportunity_score.py`, `test_verify_readiness.py`) and existing web CI. `python scripts/verify_readiness.py --snapshot-only` verifies immutable protected release manifest and published decision/output invariants, including exact-date adoption endpoints, even when newer research awaits the next collector. `python scripts/verify_readiness.py --production` additionally requires exact replay of checked-in research and actual Pages/raw main bytes. Always pin main before and after the audit; if it changes, re-pin after reviewing concurrent changes. The protected manifest is append-only across release checkpoints: never rewrite a protected blob or remove a manifest entry to obtain a pass. Normal collector remains unmodified. As documented, the source-health snapshot reports successful published batches, so inspect actual Actions for delayed/failed scheduled attempts. Technical sign-off does not mean positive market evidence.
