# Conceptual Foundry and AIP deployment

No Foundry environment was used. The following design is a migration proposal based on public documentation, not evidence of hands-on Palantir deployment.

| Local prototype | Proposed Foundry implementation |
|---|---|
| Synthetic CSV delivery | Governed ERP, CRM and market dataset connections |
| Python normalization, shared SQL and Spark Parquet | Versioned data transforms / Pipeline Builder with quality checks |
| Account and product master | Account and Product object types; stable keys |
| Invoice and opportunity facts | Invoice and Opportunity object types; links to account and product |
| Account-product model | AccountProductPotential object type, key account_id + product; links to account and product; snapshot metadata and measures |
| Dashboard | Workshop application showing customer, territory and product views |
| Read-only tools | Functions and AIP Logic query tools scoped to permitted objects and properties |
| Optional tool routing | AIP workflow routing a commercial question to validated evidence retrieval |

The Foundry Pipeline Builder supports dataset and Ontology outputs. AIP Logic supports tool calling using Ontology data and functions within the invoking user's permissions. Use those capabilities to retrieve scoped evidence and cite stable object identifiers; no autonomous outreach or writeback. Add evaluation cases for unknown entities, mismatched permissions, stale data, ambiguous filters, numerical correctness and conflicting estimates. Any proposed CRM action must have a human approval step and access checks.

Official references:
- https://www.palantir.com/docs/foundry/pipeline-builder/outputs-overview
- https://www.palantir.com/docs/foundry/logic/blocks
- https://www.palantir.com/docs/foundry/functions

## Deployment acceptance

1. Confirm fiscal period, credit treatment, currencies and definitions with sales/finance owners.
2. Inventory source schemas; sign off crosswalk and account-product grain; reconcile net revenue and opportunity totals against exports.
3. Review rejects with system owners. Establish tolerances, lineage and freshness checks.
4. Pilot one territory with a commercial lead. Capture whether ranked opportunities are actionable, which assumptions fail, and whether workflows reduce manual preparation time.
5. Promote only after data sign-off, access control review, approved evaluation cases and rollback plan. Extract reusable connector contracts and mapping patterns for future clients.
