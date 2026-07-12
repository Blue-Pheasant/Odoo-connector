# ADR-0001: Staging models with a human approval gate

## Status
Accepted. Fully implemented for products; not yet for orders/customers (see Consequences).

## Context
External e-commerce data is untrusted in both quality and shape. Odoo ERP master
records (`product.template`, `sale.order`, `res.partner`) are consumed downstream
by inventory, invoicing, PoS, and reporting. A wrong master record is expensive to
correct once documents reference it. We need to ingest external data without
letting it directly become master data.

## Decision
Incoming data is written to **staging models** (`sync.product`, `sync.order`,
`sync_partner`), never to master data. Each staged record carries a
`work_flow_state` field defaulting to `Unaccept`. A staff member reviews staged
records in the Odoo UI and runs an **approval wizard** (`accept.sync.product`)
that creates the corresponding master record and flips the staged record to
`Accepted`. Master data is created only by this explicit human action.

## Consequences
**Positive**
- ERP master data integrity is protected by a human checkpoint.
- The promotion point is a single, auditable code path.
- Malformed ingest fails in staging without corrupting master data.

**Negative / costs**
- Adds latency and a manual step; unsuitable if real-time sync were required
  (it is not - see [design-proposal.md](../design-proposal.md) non-goals).
- Requires a wizard + ACL per domain.

**Current limitations**
- Only the **product** path implements the gate end-to-end.
- The **order** service currently writes `sale.order` directly, bypassing this
  decision - tracked as a gap in [architecture.md](../architecture.md#5-known-gaps--roadmap).
- **Customer** promotion is not implemented.
