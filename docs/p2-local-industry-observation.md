# One-shot local industry observation (research only)

Use the existing draft branch audit/p2-sector-provenance-20261127 in a separate checkout with Python 3.10+ and the trusted frozen sector-input.json from the existing P2 sector contract artifact (run 47043729051, artifact 15688743696, ZIP SHA256 028bd7568beb77145390e21b32fc244b006c12edd5435840ac54ecffc8c7e46d). Verify the ZIP SHA256 before extracting the input; do not replace the historical universe.

From the repository root, choose a fresh directory:

```sh
mkdir industry-local-run
python -m collector.p2_eastmoney_industry_observation --input sector-input.json --root industry-local-run/originals --out industry-local-run/report.json
python -m collector.p2_local_industry_replay --input sector-input.json --report industry-local-run/report.json --root industry-local-run/originals --out industry-local-run/replayed.json
```

The second command uses saved bytes only. If the first command records failures, incomplete boards or no observations, the replay must fail rather than certify a partial observation. Keep original JSON, report, and replay output together. Do not upload or overwrite any private archive without separate authorization.

Observation time is local collection time, not historical publication time. Current observations are potentially delayed and must never backfill 2026-11-25 membership. SHA256 and deterministic replay establish internal consistency, not independently authenticated publication dates. All outputs remain research-only, trade_gate=BLOCKED, orders=[], executable_candidates=[], rankings=[].

No scheduler, no credentials, no automatic uploads, no deployment is performed by this procedure.
