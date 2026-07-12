# ADR-0002: REST via OCA `base_rest` instead of Odoo XML-RPC

## Status
Accepted.

## Context
Storefronts need to push catalogue/customer/order data into Odoo over HTTP. Odoo
ships native **XML-RPC / JSON-RPC**, which exposes model names and method calls
directly. We want a stable, resource-oriented HTTP contract that storefront
developers can integrate against without learning Odoo's internal RPC semantics
or coupling to a specific Odoo client library.

## Decision
Build the integration surface on the **OCA `base_rest` framework**
(`base_rest`, `base_rest_datamodel`, `base_rest_pydantic`), declared in
[`__manifest__.py`](../../__manifest__.py). Controllers are thin `RestController`
subclasses that register a `_root_path` and bind it to a service `_collection_name`;
services are `Component`s that declare a `_usage`, and the framework generates
REST routes and handles request/response validation and exception->HTTP mapping.

## Decision drivers
- Resource-style URLs and HTTP verbs instead of RPC method dispatch.
- First-class per-service request/response validation (Cerberus or Pydantic).
- Centralized, framework-provided exception->HTTP translation.
- Reuse of Odoo's ORM, security, and transaction model (addon runs in-process).

## Consequences
**Positive**
- Clean, documented HTTP contract decoupled from Odoo's RPC dialect.
- Validation and error handling are framework concerns, not per-endpoint code.

**Negative / costs**
- Adds a dependency on the OCA rest-framework stack and its version compatibility
  with the target Odoo release.
- `base_rest` conventions (collections, components, usages) are a learning curve
  compared to a plain `http.Controller`.

## Alternatives considered
- **Native XML-RPC/JSON-RPC** - rejected as the primary surface; couples clients
  to Odoo internals and lacks a REST-shaped, schema-first contract.
- **Plain `http.Controller` routes** - rejected; would re-implement validation,
  routing conventions, and error mapping by hand.
