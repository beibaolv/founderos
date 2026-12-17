# V3.0 release readiness — maintained acceptance checklist

Review date: 2026-12-17. Development checkpoint V2.9; this is **not** a V3.0 release claim. All evidence uses public authorized/limited manual sources; separate collection schedules remain unchanged.

| Criterion | Current evidence / status | Reproducible acceptance / next gap |
|---|---|---|
| Existing URLs and Human Decision Map | Prior production V2.6c verified; append-only history | Compare old/new Git tree hashes for legacy.html and every live/history blob; GET production root and legacy. |
| Input & failure isolation | 9 bounded adapters, 49 registered; V2.8 permission/health matrix and tests for partial and total failure | Run Python suite; verify real latest audits, errors and no fabricated zero for failed sources. Verify all 49 rows, null for failed/unconnected, actual historical success/failure dates, and Actions for all-failure runs; no new permission implied. |
| Ten-domain discovery | Keyword aggregate coverage + V2.7 explainable scene routing for all ten domains; actual samples uneven | Confirm 10 domain IDs, unique signal IDs, role and family dedupe, ambiguous/unclassified retained, no-match not demand zero. Language/intent validation and under-sampled domains remain. |
| Cross-source evidence and competition | V2.6c product mapping; V2.7 one reviewed classroom-noise topic | Follow every original URL; distinguish claim, self-report, payment processor, independent buyer and counterevidence. No inference from source count. Extend to more reviewed product/market groups. |
| Comparable 7/30/90 day growth | Exact-date GitHub/rank and non-overlap npm logic, real history still accumulating | Require actual matching endpoints; no estimated days. V2.9 manual commercial citation timeline, exact 7/30/90-day MRR and equal, explicit non-overlapping 30-day revenue windows; tests on synthetic positive and negative cases. Real Stowria two distinct source dates (Dec 15/17), no qualifying horizon. All actual growth/ARR/retention UNKNOWN; time and external authorization still required. |
| Six independent gates and scoring | Existing candidate gate strings/weights, no automatic GO | Ensure no unknown becomes a pass; evidence/contradiction and scope per gate; implement dynamic scoring only when supported, preserve weights. |
| Lifecycle/personalization/action | Local browser watch and stage, prompt and explicit next action | Test saved state/filter/reload; add evidence-backed queue lifecycle and relevance without exposing personal data. |
| UX and regression | V2.6c browser replay passed; V2.9 branch/main CI required | `python -m unittest discover -s scripts -p test_collect.py -v`; `cd web && npm ci && npm run build && node test-product-watch.mjs`; browser fallback/actual replay and mobile/no-console-error; asset hashes. |
| Deployment/operations | Prior V2.6c Pages/collector/web verified | Non-force main update from reviewed base only after branch CI green; then verify actual collector, main CI, Pages, raw/latest equals production JSON and all old immutable snapshots. Record next action in PIPELINE. |
| V3.0 sign-off | **NOT READY** | All core flows demonstrably usable, unknown/lags and permission requirements explicit, no fabricated market fit, meaningful experiments, failure recovery and maintained operational documentation. |

Long-lag and access-limited criteria may remain explicitly UNKNOWN in a usable release if no supported conclusion relies on them. Do not change or duplicate other automations.
