# Technical Design Proposal - E-commerce -> Odoo ERP Connector

| | |
|---|---|
| **Status** | Prototype / proposal |
| **Author** | Blue Pheasant |
| **Scope** | One-way sync of products, customers, and orders from an e-commerce platform into Odoo ERP |
| **Related** | [architecture.md](architecture.md), [ADRs](adr/), [api.md](api.md) |

> Non-functional targets in this document are stated as **design goals**, not
> measured results. This is a prototype; no production SLOs have been observed.

## 1. Problem statement & context

Small and medium enterprises (SMEs) adopting Odoo as their ERP typically already
run one or more sales channels on an external e-commerce platform. Product
catalogues, customers, and orders are created on the storefront, but finance,
inventory, PoS, and reporting live in Odoo. Without integration, staff re-key
data by hand - slow, and a source of errors that are expensive to unwind once a
wrong record has been invoiced or stock-moved.

We need a mechanism to move catalogue, customer, and order data from the
storefront into Odoo **reliably and safely**, without letting unverified external
data corrupt ERP master records.

## 2. Goals & non-goals

### Goals
- Ingest **products, customers, and orders** from an e-commerce platform into Odoo.
- Keep a **human checkpoint** between external data and ERP master data.
- Expose a **clean HTTP/REST surface** that any storefront can call, independent of
  Odoo's native RPC.
- Keep the ingest surface **swappable** so the validation/serialization stack can
  evolve without rewriting storefront clients in lockstep.

### Non-goals
- **Two-way sync** or write-back from Odoo to the storefront.
- **Real-time / event-streaming** delivery. Catalogue and customer sync are
  batch-friendly; near-real-time is not a requirement.
- **Conflict resolution / merge** of concurrent edits on both sides.
- Being a general-purpose ETL platform. This is a focused, domain-specific connector.

## 3. Requirements

### Functional
- FR1 - Accept product/customer/order payloads over HTTP.
- FR2 - Persist incoming data to staging without touching ERP master data.
- FR3 - Let staff review staged records and promote approved ones to ERP master.
- FR4 - Import product images referenced by URL.
- FR5 - Return consistent, typed responses and machine-readable errors.

### Non-functional (design goals)
- **Data integrity** - external data cannot become ERP master data without an
  explicit human action. This is the primary quality attribute.
- **Reliability** - a malformed payload fails its own request and never partially
  corrupts master data. Staging is append-friendly and idempotent-by-`uuid`.
- **Security** - authenticated write endpoints; secrets outside the repo; no SQL
  built by string interpolation. *(See gaps - the prototype does not fully meet
  the last two yet.)*
- **Maintainability** - thin controllers, business logic in services, persistence
  in models, so the REST layer can change without touching domain logic.
- **Portability** - any storefront that can make an HTTP request can integrate;
  no Odoo client library required.

## 4. Proposed solution

A layered Odoo addon on top of OCA `base_rest`, with two structural pillars:

1. **Staging + approval gate.** Incoming records land in staging models
   (`sync.product`, `sync.order`, `sync_partner`) carrying a
   `work_flow_state` (`Unaccept -> Accepted`). A wizard promotes approved rows into
   ERP master models (`product.template`, `sale.order`, `res.partner`). Master
   data is only ever created by a staff action. -> [ADR-0001](adr/adr-0001-staging-and-human-approval-gate.md)

2. **Layered controller -> service -> model.** Controllers register routes and auth
   only; services hold business logic; models persist. -> [ADR-0004](adr/adr-0004-layered-controller-service-model.md)

The REST surface is provided by OCA `base_rest` rather than Odoo's default
XML-RPC -> [ADR-0002](adr/adr-0002-rest-via-oca-base_rest-over-xmlrpc.md), and a
second, Pydantic-based API generation was started alongside the original
Cerberus-validated one -> [ADR-0003](adr/adr-0003-dual-api-cerberus-to-pydantic-migration.md).

See [architecture.md](architecture.md) for diagrams and the request sequences.

## 5. Alternatives considered

### 5.1 Write straight into ERP master data (no staging)
**Rejected.** Simplest to build, but it makes the storefront a direct writer of
ERP master data. External data quality is untrusted, and master records are
expensive to correct once downstream documents (invoices, stock moves) reference
them. Staging + approval trades a manual step and some latency for integrity and
auditability - acceptable because catalogue/customer sync is not real-time-critical.
*(Note: the order path currently violates this and writes `sale.order` directly -
tracked as a gap, not an endorsed alternative.)*

### 5.2 Odoo's native XML-RPC / JSON-RPC
**Rejected as the primary surface.** It works, but it exposes Odoo's internal
model/method semantics to every storefront, couples clients to Odoo's RPC dialect,
and offers no first-class request/response schema or REST-shaped URLs. OCA
`base_rest` gives resource-style endpoints, per-service validation, and a
documented HTTP contract.

### 5.3 A standalone middleware service (separate app + queue)
**Rejected for this scope.** A separate integration service with a message queue
would decouple ingest from Odoo and add durability/retries. But it doubles the
deployment surface and operational burden for an SME, and duplicates auth and the
data model. Running inside Odoo as an addon keeps one deployment and reuses Odoo's
ORM, security, and UI. If throughput/decoupling ever become real requirements,
this is the natural next step.

### 5.4 Fully automatic promotion (no human gate)
**Rejected.** Auto-accepting removes the manual step but also removes the integrity
guarantee that is the whole point. A rules-based auto-accept for high-confidence
records (with the wizard as fallback) is a reasonable future refinement.

## 6. Data model

Staging models are deliberately flat and loosely typed so ingest tolerates upstream
variation; normalization happens at promotion. Field-level detail and an ER sketch
are in [architecture.md -> Data model](architecture.md#4-data-model).

| Staging model | Promotes to | Gate field |
|---|---|---|
| `sync.product` ([models/sync_product.py](../models/sync_product.py)) | `product.template` | `work_flow_state` |
| `sync.order` ([models/sync_order.py](../models/sync_order.py)) | `sale.order` | - (no gate yet) |
| `sync_partner` ([models/sync_partner.py](../models/sync_partner.py)) | `res.partner` (intended) | - (not implemented) |

## 7. API design

Two generations run behind separate route prefixes:

| Generation | Validation | Prefixes | Auth | Methods |
|---|---|---|---|---|
| **Legacy** | Cerberus `_validator_*` | `/sync_product_api/v1/`, `/sync_order_api/v1/` | `user` | `get/search/create/update` (product); `create` (order) |
| **Pydantic** | Pydantic DTOs (`core/`) | `/sync_pydantic_product_api/v1/`, `/sync_pydantic_order_api/v1/` | `public` | `get/search` (read-only) |

Full endpoint list, request/response DTOs, examples, and the error-code table are
in [api.md](api.md).

## 8. Risks & mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| External data corrupts ERP master | Med | High | Staging + human approval gate (product path). Extend to orders. |
| SQL injection via string-built queries | Med | High | Replace `.format()` SQL with ORM writes / parameterized queries. |
| Unauthenticated read of staging data (`auth=public`) | Med | Med | Set Pydantic controllers to `auth=user`; least-privilege ACLs. |
| Order path bypasses the gate | High (present) | High | Route orders through `sync.order` + an approval wizard. |
| DTO/model drift (order Pydantic) | High (present) | Med | Contract tests binding DTO fields to model fields. |
| Image import fetches arbitrary URLs (SSRF/size) | Med | Med | Size/pixel caps exist; add host allow-listing and scheme checks. |
| Duplicate ingest | Med | Med | De-dupe on `uuid`/`uniquid`; enforce uniqueness at the model. |

## 9. Rollout / migration plan

**Cerberus -> Pydantic (strangler).** The legacy Cerberus services carry today's
write traffic; the Pydantic generation is stood up alongside them on separate URL
prefixes so nothing existing breaks. Planned progression:

1. **Now** - Pydantic endpoints are read-only (`get/search`); all writes on Cerberus.
2. **Next** - port `create/update` to Pydantic; add contract tests; align the order
   DTO with its model.
3. **Then** - migrate storefront clients to the Pydantic prefixes.
4. **Finally** - retire the Cerberus services and the duplicate routes.

Because the two generations are isolated by prefix and share the same models, the
cutover is incremental and reversible rather than a big-bang rewrite.
-> [ADR-0003](adr/adr-0003-dual-api-cerberus-to-pydantic-migration.md)

## 10. Open questions

- Should orders ever auto-promote, or always require approval like products?
- Is customer sync in scope for v1, or deferred? (Model exists; no service.)
- What is the authentication model for storefront clients - Odoo user, API key,
  or a dedicated integration user with a scoped ACL?
