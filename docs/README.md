# Documentation

Technical documentation for **Odoo Connector** - a one-way integration addon that
syncs products, customers, and orders from an e-commerce platform into Odoo ERP,
built on the OCA `base_rest` framework.

> **Start here:** the [implementation-status table](architecture.md#implementation-status)
> is the source of truth for what is actually wired up. The product ingest path is
> working end-to-end; order and customer paths are partial or design-only.

## Overview

```mermaid
flowchart LR
    ECOM["E-commerce platform"] -->|HTTP| API["REST API (base_rest)"]
    API --> STG[("Staging model<br/>work_flow_state = Unaccept")]
    STG -->|staff approval wizard| MASTER[("ERP master<br/>work_flow_state = Accepted")]
    MASTER --> DOWN["Inventory / PoS / Sales / Invoicing"]
```

External data is never written straight into ERP master data: it lands in staging
models and a staff member promotes it through an explicit approval gate.

Editable diagram sources:
[business](diagrams/odoo-connector-business.drawio) /
[technical](diagrams/odoo-connector-technical.drawio) (draw.io).

## Contents

| Document | What it covers |
|----------|----------------|
| [architecture.md](architecture.md) | Layers, request/approval/error sequences, data model, file map, and known gaps. |
| [design-proposal.md](design-proposal.md) | Problem, goals/non-goals, requirements, alternatives considered, risks, rollout. |
| [adr/](adr/) | Architecture Decision Records - one file per significant decision. |
| [api.md](api.md) | REST endpoints, auth, request/response DTOs, examples, error-code table. |

### Architecture Decision Records

- [ADR-0001](adr/adr-0001-staging-and-human-approval-gate.md) - Staging models with a human approval gate
- [ADR-0002](adr/adr-0002-rest-via-oca-base_rest-over-xmlrpc.md) - REST via OCA `base_rest` instead of XML-RPC
- [ADR-0003](adr/adr-0003-dual-api-cerberus-to-pydantic-migration.md) - Dual API generation: Cerberus -> Pydantic
- [ADR-0004](adr/adr-0004-layered-controller-service-model.md) - Layered controller / service / model separation

## Historical notes

The `architecture/` and `development/` folders contain earlier project notes and
diagrams. Some describe intended features (scheduled actions, reporting) that are
not implemented in the current code; treat the documents above as authoritative.
