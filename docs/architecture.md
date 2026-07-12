# Architecture

Odoo Connector is a one-way integration addon that ingests **products, customers,
and orders** from an external **e-commerce platform** into an **Odoo ERP**. It is
built as a layered Odoo module on top of the OCA `base_rest` framework.

The defining design choice is that external data is **never written straight into
ERP master data**. It lands in *staging models* first, and a staff member promotes
it to real ERP records through an explicit **approval gate**. See
[ADR-0001](adr/adr-0001-staging-and-human-approval-gate.md) for the rationale.

> **Read this first - implementation status.** This repository is a working
> prototype, not a finished product. Exactly one path is wired end-to-end
> (product ingest -> staging -> approval -> `product.template`). The table below is
> the source of truth for what is real; the rest of this document describes the
> intended design and calls out where code and intent diverge.

## Implementation status

| Domain | Staging model | Legacy API (Cerberus) | Pydantic API | Approval wizard | Promotes to | Status |
|---|---|---|---|---|---|---|
| **Product** | `sync.product` | `get / search / create / update`, `auth=user` | `get / search` (read-only), `auth=public` | `accept.sync.product` | `product.template` | ✅ **Working end-to-end** |
| **Order** | `sync.order` | `create` writes `sale.order` **directly** (bypasses staging), `auth=user` | `get / search` (read-only), `auth=public` | - | `sale.order` | ⚠️ **Partial / WIP** |
| **Customer** | `sync_partner` (model only) | - | - | - | `res.partner` (intended) | ❌ **Design-only** |
| **Ping / errors** | - | `exception.service` test harness | - | - | - | 🧪 base_rest demo |

Legend: ✅ implemented and exercised, ⚠️ present but incomplete/inconsistent ,
❌ not implemented, 🧪 framework scaffolding.

See [Known gaps & roadmap](#known-gaps--roadmap) for the full list.

## 1. Business view

Data moves in **one direction** (e-commerce -> ERP) and passes through a staging
area with a human approval gate. The end-to-end product flow - the one path that
is fully implemented - looks like this:

```mermaid
flowchart LR
    ECOM["E-commerce platform<br/>(client script in tool/)"]
    subgraph ODOO["Odoo addon"]
        API["REST API<br/>(base_rest)"]
        STG[("Staging model<br/>sync.product<br/>work_flow_state = Unaccept")]
        WIZ["Approval wizard<br/>accept.sync.product<br/>(staff action)"]
    end
    MASTER[("ERP master<br/>product.template<br/>work_flow_state = Accepted")]
    DOWN["Downstream Odoo<br/>(Inventory, PoS, Sales, Invoicing)"]

    ECOM -->|HTTP POST| API --> STG
    STG -->|staff selects & confirms| WIZ --> MASTER --> DOWN
```

1. A client (see `tool/`) pushes product data over HTTP to the REST API.
2. The service writes it to the `sync.product` staging model with
   `work_flow_state = 'Unaccept'`.
3. A staff member selects pending rows in the Odoo UI and runs the
   **Accept products** action.
4. The wizard creates a `product.template` (ERP master) and flips the staged
   record to `Accepted`. Downstream Odoo modules consume the master record.

> Business-domain diagram (source):
> [`diagrams/odoo-connector-business.drawio`](diagrams/odoo-connector-business.drawio).
> Export a PNG/SVG for GitHub rendering (see the repository README checklist).

## 2. Technical view

A layered Odoo addon on top of OCA `base_rest`, `base_rest_datamodel`,
`base_rest_pydantic`, `component`, and `extendable`
(see [`__manifest__.py`](../__manifest__.py)).

```mermaid
flowchart TD
    Client -->|HTTP| Controller
    Controller -->|"_collection_name binds route -> service collection"| Service
    Service -->|ORM read/write| Model[("Staging model")]
    Model --> DB[(PostgreSQL)]
    Service -.->|"validate / serialize"| DTO["DTO<br/>(Cerberus schema or Pydantic model)"]
    Wizard["Approval wizard"] -->|promote| Master[("ERP master model")]
    Model -. "staff-triggered promotion" .-> Wizard
    Service -.->|errors| Exc["base_rest -> HTTP status mapping"]
```

| Layer | Responsibility | Key files |
|-------|----------------|-----------|
| **Controller** | Register REST route prefixes and bind them to a service collection; set default auth. No business logic. | [`controllers/`](../controllers/) |
| **Service** | Business logic: CRUD, search, image import by URL, ORM<>DTO mapping. Two generations (Cerberus, Pydantic). | [`services/`](../services/) |
| **Model** | Staging models carrying `work_flow_state`. | [`models/`](../models/) |
| **Core (DTO)** | Pydantic request/response models (`orm_mode`) for the new API generation. | [`core/`](../core/) |
| **Wizard** | Human-triggered promotion of staged records into ERP master data. | [`wizard/`](../wizard/) |
| **Security** | Per-model access rules. | [`security/ir.model.access.csv`](../security/ir.model.access.csv) |
| **Views** | Odoo UI (tree/form + menu) for staging models and the wizard. | [`views/`](../views/), `wizard/*.xml` |
| **Utils / Tools** | `utils/` internal helpers; `tool/` are standalone client scripts that push data into the API. | [`utils/`](../utils/), [`tool/`](../tool/) |

> Technical diagram (source):
> [`diagrams/odoo-connector-technical.drawio`](diagrams/odoo-connector-technical.drawio).

### File -> responsibility

| File | Responsibility |
|------|----------------|
| `controllers/product_controller.py` | Routes `/sync_product_api/v1/` (auth=user) and `/sync_pydantic_product_api/v1/` (auth=public). |
| `controllers/order_controller.py` | Routes `/sync_order_api/v1/` (auth=user) and `/sync_pydantic_order_api/v1/` (auth=public). |
| `controllers/ping_controller.py` | Routes `/ping/v1/` -> base_rest ping + exception test services. |
| `controllers/partner_controller.py` | **Empty** - no customer endpoint is registered. |
| `services/sync_product_services.py` | Legacy Cerberus product service: `get/search/create/update`, image import, `_to_json`. |
| `services/sync_product_pydantic_services.py` | Pydantic product service: `get/search` (read-only). |
| `services/sync_order_services.py` | Legacy order service: `create` writes to `sale.order` directly. |
| `services/sync_order_pydantic_services.py` | Pydantic order service: `get/search` (read-only). |
| `services/exception_services.py` | base_rest test harness demonstrating exception -> HTTP mapping. |
| `models/sync_product.py` | `sync.product` staging model + `work_flow_state` + `_update_image`. |
| `models/sync_order.py` | `sync.order` staging model (minimal fields). |
| `models/sync_partner.py` | `sync_partner` staging model (no service consumes it yet). |
| `core/pydantic_sync_product*.py`, `core/pydantic_sync_order.py` | Response DTOs (`from_orm`). |
| `core/sync_product_search_param.py`, `core/sync_order_search_param.py` | Search-input DTOs. |
| `core/naive_orm_model.py` | Base Pydantic model with `orm_mode` + Odoo getter. |
| `wizard/accept_sync_product.py` | Promotes selected `sync.product` rows to `product.template`. |

### How routing works (base_rest)

Controllers are thin `RestController` subclasses; the framework auto-generates
routes from a `_root_path` + `_collection_name` pair, and dispatches to the
matching `Component` service (`_collection` + `_usage`):

```python
# controllers/product_controller.py
class SyncProductApiController(main.RestController):
    _root_path = "/sync_product_api/v1/"
    _collection_name = "base.rest.product.services"
    _default_auth = "user"
```

```python
# services/sync_product_services.py
class SyncProductService(Component):
    _inherit = "base.rest.service"
    _usage = "sync_product"                       # -> URL segment
    _collection = "base.rest.product.services"    # <- matches controller
```

The resulting endpoint is `/<root_path>/<usage>/<method>`. See
[api.md](api.md) for the full endpoint list.

## 3. Request flow (sequence)

### 3a. Product create (legacy Cerberus API - the working path)

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant Ctl as SyncProductApiController
    participant Svc as SyncProductService
    participant M as sync.product (ORM)
    participant Img as Image importer

    C->>Ctl: POST /sync_product_api/v1/sync_product/ (auth=user)
    Ctl->>Svc: dispatch create(**params)
    Note over Svc: Cerberus validates against _validator_create()
    Svc->>M: create(vals)  -> work_flow_state = "Unaccept"
    Svc->>Img: _import_image_by_url(image_url)
    Img-->>Svc: base64 (or ValueError)
    Svc->>M: _update_image(id, base64)
    Svc-->>Ctl: _to_json(product)
    Ctl-->>C: 200 JSON
```

### 3b. Approval / promotion (staff-triggered)

```mermaid
sequenceDiagram
    autonumber
    participant S as Staff (Odoo UI)
    participant W as accept.sync.product wizard
    participant SP as sync.product
    participant PT as product.template

    S->>SP: select rows -> run "Accept products"
    S->>W: create_products()
    loop each selected record with state = "Unaccept"
        W->>W: _prepare_product_values(record)
        W->>PT: create(product_vals)
        W->>SP: write(work_flow_state = "Accepted")
    end
    W-->>S: close window
```

### 3c. Error path

Domain and HTTP exceptions are translated into HTTP responses by **base_rest
itself**, not by hand-rolled handlers in this addon. `services/exception_services.py`
is a *test harness* (its own docstrings say "Services to test how exceptions are
handled by base_rest") exposed through `/ping/v1/`. The mapping it demonstrates is
documented in [api.md -> Error handling](api.md#error-handling).

## 4. Data model

Staging models are intentionally **flat and loosely typed** (mostly `Char`) so
that ingest never fails on a type mismatch from an upstream platform; typing and
normalization happen at promotion time.

```mermaid
erDiagram
    "sync.product" {
        char name
        char uuid
        bool sale_ok
        char store_id
        float list_price
        char work_flow_state "Unaccept | Accepted"
    }
    "sync.order" {
        char uniquid
        datetime date_order
        char partner_id
        char product_id
    }
    "sync_partner" {
        char uniquid
        char display_name
        char email
        char city
    }
    "product.template" {
        char name
        float list_price
    }
    "sync.product" ||..|| "product.template" : "promoted by wizard"
```

- **`sync.product`** - the richest model; carries the `work_flow_state` gate
  (`default='Unaccept'`). Includes an image imported by URL.
- **`sync.order`** - minimal (`uniquid`, `date_order`, `partner_id`,
  `product_id`). The Pydantic order DTO expects many more fields than the model
  defines (see gaps).
- **`sync_partner`** - full contact/address shape, but no service, controller,
  wizard, or ACL row references it yet.

## 5. Known gaps & roadmap

These are documented deliberately: identifying them is part of the design story.

| # | Gap | Impact | Suggested fix |
|---|-----|--------|---------------|
| 1 | **Order path bypasses staging.** `sync_order_services.create` writes `sale.order` directly, with hardcoded fallbacks (`partner_id=44`, `product_id=72`). | Orders skip the approval gate that is the system's core guarantee. | Route order create through `sync.order` + an `accept.sync.order` wizard, mirroring products. |
| 2 | **Order Pydantic DTO ≠ model.** `PydanticSyncOrder` declares `ordered_at`, `partner_phone`, `total_price`, etc., none of which exist on `sync.order`. | `get/search` on the order Pydantic endpoint fail at runtime. | Align the DTO with the model (or extend the model) before exposing the endpoint. |
| 3 | **Order search by `name`.** The order search domain filters on `name`, but `sync.order` has no `name` field. | Order search errors at runtime. | Add a display field or search on `uniquid`. |
| 4 | **Customer sync unimplemented.** `sync_partner` model + diagrams exist; no service/controller/wizard/ACL. | Advertised feature is design-only. | Implement the partner service + approval, or scope it out of docs. |
| 5 | **Raw SQL string interpolation.** `sync.product._update_image` and `sync_order_services._get_partner_from_uniquid` build SQL via `.format()`. | SQL injection risk; not ORM-consistent. | Use ORM `write()` / parameterized `self._cr.execute(query, params)`. |
| 6 | **`auth="public"` on Pydantic read endpoints.** Legacy product read is `auth=user`; the Pydantic generation is `public`. | Unauthenticated read of staging data. | Decide one auth policy; default the Pydantic controllers to `user`. |
| 7 | **Pydantic generation is read-only.** Only `get/search` exist; all writes stay on Cerberus. | The "migration" is not yet a migration. | Port `create/update` to Pydantic, then retire the Cerberus services. |
| 8 | **Leftovers.** Debug `print()` calls, commented-out blocks, a dead `synchonorous_intergration` ACL row, empty `partner_controller.py`, vestigial `_name`/`_description` on Pydantic DTOs. | Noise; misleading ACL. | Clean up in a dedicated housekeeping pass. |

## Related documents

- [Design proposal](design-proposal.md) - the "why", alternatives, risks.
- [Architecture Decision Records](adr/) - individual decisions.
- [API reference](api.md) - endpoints, DTOs, error codes.
