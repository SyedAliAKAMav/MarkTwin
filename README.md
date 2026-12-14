# MarketTwin

**Turn fragmented industrial sales data into a commercial decision model.**

A portfolio prototype of an industrial B2B client deployment. Synthetic ERP invoices, CRM opportunities and market research are reconciled into a unified account-product model for sales opportunity prioritisation. No affiliation with STRATOS or Palantir, no actual customer data, no production deployment.

## Business case

A fictional equipment manufacturer sells pumps, valves and filtration across five European territories. Sales teams have invoices and open opportunities but lack a reliable view of where account potential remains uncovered. MarketTwin integrates the three sources at account-product grain and produces traceable commercial briefings.

[Open the standalone dashboard source](demo.html). Generate the live dashboard using the steps below.

## Try it

Open `demo.html` in a browser (standalone snapshot, no installation or API calls). For the actual local pipeline and read-only HTTP API, use Python 3.10+:

```sh
python pipeline.py
python server.py
```

Visit http://127.0.0.1:8080. Filter by territory/product and choose a commercial briefing. The server is loopback-only, not a multi-user service. The offline demo has a bundled synthetic snapshot; it is marked generated in `.gitattributes`.

## Architecture

```mermaid
flowchart LR
    ERP[ERP invoices] --> S[Python normalization and crosswalk]
    CRM[CRM opportunities] --> S
    M[Market potential] --> S
    S --> Q[Rejects and reconciliation]
    S --> P[PySpark / SQLite SQL]
    P --> G[Account-product model]
    G --> A[Read-only Python REST API]
    A --> D[JavaScript commercial dashboard]
    G --> T[Bounded briefing tools]
    T --> A
    L[Optional LLM tool router] --> T
```

### Data engineering decisions

- Bronze: reproducible, seeded synthetic CSV files (raw ERP/CRM/market, account master and source crosswalk). Different identifiers, case, whitespace, duplicates, currencies, invalid rows, credit notes and out-of-window records are deliberate.
- Silver: canonical account IDs and products, fixed illustrative EUR FX rates, signed integer-cent invoice values, stage probabilities, a fixed 12-month reporting window. Unknown and invalid records are quarantined; exact duplicates counted; conflicting duplicate IDs and ambiguous account links fail the run.
- Gold: account-product grain. Pre-aggregate invoice and opportunity facts separately before joining to market data, preventing many-to-many fanout. Reconcile both fact totals and row grain before releasing the snapshot.
- The SQLite run creates a relational database with staged tables and the final model. The optional Spark path writes staged and final Parquet datasets and executes the same SQL against Spark temp views. Python normalization currently loads the small demo dataset into driver memory. A scaled deployment would read raw source data directly with Spark, distribute normalization and join the crosswalk in Spark; no claim of large-scale performance.
- Snapshot JSON provides source counts, rejects and model rows. For this sample, output is 150 rows. The demo regenerates its fixture each run; production ingestion would accept immutable versioned source deliveries, watermark incremental loads, validate schemas, and publish atomically after checks pass. The local DB is disposable, not a production warehouse.

### KPI definitions

Reporting period: 2025-12-01 inclusive to 2026-12-01 exclusive. The CRM stage is a snapshot; fixed weights are qualification 20%, proposal 50%, negotiation 80%. These are illustrative assumptions, not calibrated win probabilities.

- Revenue: net accepted ERP invoices, including credit notes, converted to EUR cents at fictional fixed FX rates.
- Market potential: synthetic annual spend estimate, not a guaranteed addressable amount.
- Penetration: revenue / potential × 100.
- Whitespace: max(0, annual potential − trailing 12-month revenue), per account-product.
- Weighted pipeline: sum(open opportunity amount × stage probability), truncating sub-cent amounts per opportunity.
- Uncovered potential: max(0, whitespace − weighted pipeline), per account-product. Summed only after clipping at grain. This is a prioritization heuristic, not forecast revenue. Overlapping CRM opportunities, stale market estimates and customer budget validation need real-world review.

### Spark execution (optional)

Use Python 3.10 or 3.11 and Java 17 with `JAVA_HOME` configured. Install in a virtual environment:

```sh
python -m pip install -r requirements.txt
python pipeline.py --engine spark --out spark-output
python server.py --snapshot spark-output/snapshot.json
```

The code includes explicit Spark schemas, Parquet materialization and Spark SQL. **Not executed in the build environment**: PySpark was absent and installation failed. The local SQLite path is tested. An opt-in parity test compares all model fields and audits on the same input with Spark. Run `RUN_SPARK=1 python -m unittest discover -s tests -v` (PowerShell: `$env:RUN_SPARK='1'` first). The CI workflow runs both modes on GitHub when enabled; results are not yet verified.

### Optional AI workflow

The default commercial briefing is deterministic, not generative AI. It calls read-only functions for ranked opportunities, territory review and source quality, returning evidence and an action suggestion. No arbitrary SQL or customer writeback. `agent.py` optionally uses a model's function call to select the same validated tool and filters. The model does not generate financial values and does not receive the snapshot; tool results are returned locally as structured evidence. Only fictional questions should be sent. Configure `OPENAI_API_KEY` and `OPENAI_MODEL` locally, then:

```sh
python agent.py "Which pump accounts in DACH should we investigate?" --allow-external-ai
```

API use may cost money; no live model test has been performed. Mocked tests cover valid tool selection and rejection of unexpected tools/arguments and non-synthetic snapshots. The UI uses the deterministic workflow, not the optional external model. See https://platform.openai.com/docs/guides/function-calling for the API design.

### How this could map to Foundry / AIP

See [Foundry deployment design](FOUNDRY_DESIGN.md). This is a conceptual translation, not a deployed Foundry project or Palantir experience.

### Tests

```sh
python -m unittest discover -s tests -v
node --check web/app.js
```

14 local tests passed (including HTTP, normalization, duplicate conflict, credit/FX, reconciliation, repeatability, ranking and mocked AI routing). The Spark parity test is skipped by default. Chromium rendered the standalone demo using injected page content; the territory filter and priorities/quality briefing controls were verified. Normal file navigation and the live server UI were not browser-tested; the HTTP endpoints were tested separately. Regenerate the standalone demo with `python pipeline.py && python build_demo.py`.

### Scope and privacy

All data is fictional; no customer data, real SAP/Salesforce access, hardcoded keys, tracking, or deployed production environment. Fixed FX is illustrative, not live. For production add secure identity and per-tenant access controls, incremental connectors, schema evolution, orchestration, monitoring, lineage, audit logging, atomic publishing, change approvals, quality thresholds, market forecast calibration and user acceptance testing. Do not expose this local HTTP service to the internet.
