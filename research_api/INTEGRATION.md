# Private Quant Research API v1

The service is a separate Python process, not a trading service or a public
multi-tenant endpoint. The Fin Lab backend is the intended client. Agents call
Fin Lab's authenticated MCP methods; only the backend holds the research token.
The existing Fin Lab repository and MCP server have not been modified here.

## Deploy locally

Install requirements-data.txt in a virtual environment. Register only datasets
for which internal processing and sharing of derived results are authorized.
Copy research_api/registry.example.json to data/api/registry.json, replace
placeholder hashes with actual SHA-256 values, and set authorized_internal_use
to true only after review. Core datasets require full validated reconstruction;
benchmark-only data are separate; independent datasets require curated data
and frozen plan. The registry does not certify source rights or data quality.
The underlying commands still verify manifests and artifacts.

Use a secret manager to set QUANT_API_TOKEN (random at least 32 characters).
In separate operator-controlled processes:

```sh
python -m research_api.server --registry data/api/registry.json
python -m research_api.worker --registry data/api/registry.json --timeout 1800
```

API binds to loopback only; do not expose Python's development HTTP server
directly to the internet. Use a private authenticated TLS gateway and
network isolation, rate limits, disk/CPU quotas and process supervision
before remote use. Single tenant, shared bearer token, no per-user isolation.
Use one dedicated worker initially; SQLite atomic claim prevents duplicate
claims. No automatic replay of running jobs after a process crash. After
confirming the worker/subprocess is stopped, an operator can mark a job
interrupted using --mark-interrupted JOB_ID. Queued jobs alone can be
cancelled. Failed experiments can be resubmitted with a new idempotency key.
Store the working tree, database and data on persistent protected volumes.
Do not place broker credentials in this environment.

## API surface

All calls require Authorization: Bearer TOKEN. JSON bodies only.
No arbitrary shell commands, custom paths, URLs, external data collection,
broker access or raw-file download.

| Method | Path | Purpose |
|---|---|---|
| GET | /v1/health | Service status |
| GET | /v1/strategies | Catalog; historical reported checkpoints distinguished from actual runs |
| GET | /v1/datasets | Operator-approved dataset catalog and readiness (manifest pins only) |
| POST | /v1/jobs | Submit bounded experiment, HTTP 202 |
| GET | /v1/jobs?limit=20&offset=0 | Paginated jobs |
| GET | /v1/jobs/{id} | Status |
| POST | /v1/jobs/{id}/cancel | Cancel queued job |
| GET | /v1/jobs/{id}/result | Sealed aggregate results only, after success |
| GET | /v1/jobs/{id}/signals?date=2025-01-02 | Historical factor percentiles for one parity decision date, no raw facts |
| POST | /v1/compare | Comparable successful parity/benchmark jobs |

Kinds: parity, robustness, independent, benchmark. The worker runs the
existing CLI modules with fixed argv, no shell. For parity send dataset,
strategy (S01–S08 except S09, S10, S11, SPY, QQQ, EqualWeight or all),
start, end, fee. Benchmark uses dataset/start/end and fixed fee.
Robustness uses dataset, strategy, random_trials (1–1000), bootstrap_trials
(1–10000), seed; fixed historical period. Independent uses only dataset
with the registered frozen plan. Defaults match existing research modules.
Example request:
```json
{"kind":"parity","dataset":"common34-v1","strategy":"S01","start":"2013-01-01","end":"2025-12-31","fee":0.001}
```
Send Idempotency-Key with POST /v1/jobs for retry safety (80-character
alphanumeric/hyphen/underscore ID); same key and identical normalized
request + dataset pins returns the same job. Reuse with different parameters
is HTTP 409. Active queue cap 32; max body 16 KiB. State is queued, running,
succeeded, failed or cancelled. Result files live in data/api/runs/{id};
only completion-marker-sealed summaries are exposed. A failed or partial
run is not a successful result. Comparison enforces same input pins, mode,
code fingerprint, period and fees. A comparison is not alpha validation.

## Fin Lab integration contract

Use a backend-only HTTP client, with request timeout and retries for reads.
For write retries reuse the idempotency key. Poll status, do not hold a
long-lived MCP request awaiting a backtest. Suggested tool mapping:

| MCP tool | API |
|---|---|
| research_list_strategies | GET /v1/strategies |
| research_list_datasets | GET /v1/datasets |
| research_submit_experiment | POST /v1/jobs |
| research_list_experiments | GET /v1/jobs |
| research_get_experiment | GET /v1/jobs/{id} |
| research_get_result | GET /v1/jobs/{id}/result |
| research_get_signal_ranks | GET /v1/jobs/{id}/signals |
| research_compare_experiments | POST /v1/compare |
| research_cancel_queued_experiment | POST /v1/jobs/{id}/cancel |

Implement in Fin Lab behind its existing user authorization. Enforce
per-user access to research runs and dataset entitlements at that boundary;
the research service is intentionally single-tenant. Do not mix with
trading_* tools or expose broker secrets. The MCP tools should carry the
evidence label and limitations from the result, not transform historical
scores into order recommendations. A future dashboard can use the same
backend client. The private service must be deployed separately; no actual
Fin Lab integration, remote deployment or MCP registration in this PR.
No real stock strategies validated by this API.
