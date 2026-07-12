# ADR-0003: Dual API generation - Cerberus -> Pydantic (strangler migration)

## Status
Accepted; in progress. The Pydantic generation is read-only today.

## Context
The original services validate with **Cerberus** schemas (`_validator_*` methods)
and hand-build JSON in `_to_json`. This is verbose and untyped: request and
response shapes are dictionaries described by schema dicts, with no static types
and easy drift between validator and serializer. `base_rest_pydantic` offers a
typed alternative where request/response models are **Pydantic** classes with
`orm_mode`, giving IDE support, reuse, and less boilerplate.

We want to adopt Pydantic without breaking storefront clients already calling the
Cerberus endpoints.

## Decision
Run **two API generations in parallel behind separate route prefixes**:

| Generation | Validation | Prefixes | Auth |
|---|---|---|---|
| Legacy | Cerberus | `/sync_product_api/v1/`, `/sync_order_api/v1/` | `user` |
| New | Pydantic (`core/*`) | `/sync_pydantic_product_api/v1/`, `/sync_pydantic_order_api/v1/` | `public` |

Both generations share the same staging models. New endpoints are added to the
Pydantic generation incrementally; clients migrate prefix-by-prefix; the Cerberus
generation is retired only once no client depends on it. This is a
**strangler-fig** migration, not a big-bang rewrite.

## Consequences
**Positive**
- Typed request/response models; less duplicated validation/serialization.
- Existing integrations keep working during the migration.
- Cutover is incremental and reversible (isolated by prefix, shared models).

**Negative / costs**
- Two code paths to maintain until the migration completes.
- Behavioral parity between generations must be watched (e.g. auth policy differs).

**Honest current state**
- The Pydantic generation implements only `get`/`search` (read-only); **all writes
  remain on Cerberus**, so this is not yet a completed migration.
- Pydantic endpoints are `auth="public"` while their Cerberus counterparts are
  `auth="user"` - an inconsistency to resolve.
- `PydanticSyncOrder` declares fields the `sync.order` model does not have, so the
  order Pydantic endpoints do not function yet.

See the roadmap in [design-proposal.md](../design-proposal.md#9-rollout--migration-plan).
