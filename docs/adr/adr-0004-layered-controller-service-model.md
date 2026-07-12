# ADR-0004: Layered controller / service / model separation

## Status
Accepted.

## Context
The addon exposes a REST API, holds non-trivial business logic (validation, image
import, ORM<>DTO mapping, promotion), and persists data. If these concerns mix -
e.g. business logic in controllers, or persistence details in the HTTP layer - the
API surface cannot evolve independently, and the Cerberus->Pydantic migration
([ADR-0003](adr-0003-dual-api-cerberus-to-pydantic-migration.md)) would be
impossible without touching business logic.

## Decision
Enforce a layered structure:

- **Controllers** ([controllers/](../../controllers/)) - register route prefixes,
  bind to a service collection, set default auth. **No business logic.**
- **Services** ([services/](../../services/)) - all business logic: CRUD, search,
  image import, validation, ORM<>DTO mapping, promotion helpers.
- **Models** ([models/](../../models/)) - staging persistence + `work_flow_state`.
- **Core DTOs** ([core/](../../core/)) - Pydantic request/response models.
- **Wizard** ([wizard/](../../wizard/)) - human-triggered promotion to master data.

Because two controller generations bind to service collections rather than calling
logic inline, the REST surface can be swapped without touching services.

## Consequences
**Positive**
- Controllers stay thin; business logic is testable independently of HTTP.
- The dual-API migration is possible precisely because services are
  controller-agnostic.
- Clear file->responsibility mapping (see [architecture.md](../architecture.md)).

**Negative / costs**
- More files and indirection than a single-file controller for a small addon.
- `base_rest`'s collection/component/usage wiring must be understood to trace a
  request from URL to method.

**Where the boundary leaks (gaps)**
- `sync.product._update_image` puts a raw SQL write in the **model** layer.
- `sync_order_services` contains debug `print()` and commented-out logic - service
  code that needs cleanup.
