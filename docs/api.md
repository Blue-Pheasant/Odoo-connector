# API Reference

REST API exposed by the addon via OCA `base_rest`. Endpoints are grouped into
**collections**; a controller binds a URL prefix (`_root_path`) to a collection,
and each service in that collection contributes a `_usage` URL segment.

Path shape: `/<root_path>/<usage>/<method-or-id>`

> **Status.** The product legacy endpoints are the exercised path. Pydantic
> endpoints are read-only, and the order Pydantic endpoints do not function yet
> (DTO/model mismatch). See
> [architecture.md -> Known gaps](architecture.md#5-known-gaps--roadmap).

## Authentication

| Auth mode | Meaning | Used by |
|---|---|---|
| `user` | Requires an authenticated Odoo session (session cookie / configured API-key auth). | Legacy product & order endpoints |
| `public` | No authentication. | All Pydantic endpoints, `ping` |

> ⚠️ The Pydantic read endpoints are `auth="public"`, so staging data is readable
> without authentication. Treat this as a known security gap, not intended design.

## Collections & prefixes

| Collection | Prefix | Default auth | Service(s) |
|---|---|---|---|
| `base.rest.product.services` | `/sync_product_api/v1/` | `user` | `sync_product` (Cerberus) |
| `base.rest.pydantic.product.services` | `/sync_pydantic_product_api/v1/` | `public` | `sync_product_pydantic` |
| `base.rest.order.services` | `/sync_order_api/v1/` | `user` | `sync_order` (Cerberus) |
| `base.rest.pydantic.order.services` | `/sync_pydantic_order_api/v1/` | `public` | `sync_order_pydantic` |
| `base.rest.ping.services` | `/ping/v1/` | `public` | `exception` (test harness) |

---

## Product - legacy (Cerberus)

Service `sync_product`, prefix `/sync_product_api/v1/`, auth `user`. Routes follow
`base_rest`'s conventional method->verb mapping.

| Operation | Method | Path | Body / params |
|---|---|---|---|
| Get by uuid | `GET` | `/sync_product_api/v1/sync_product/<uuid>` | - |
| Search by name | `GET` | `/sync_product_api/v1/sync_product?name=<name>` | `name` (required) |
| Create | `POST` | `/sync_product_api/v1/sync_product` | product body (below) |
| Update | `PUT` | `/sync_product_api/v1/sync_product/<uuid>` | partial product body |

**Request body (create)** - validated by `_validator_create`. Required:
`name`, `uuid`, `sale_ok`, `store_id`, `category`, `type`, `list_price`.

```json
{
  "name": "Cold Brew 500ml",
  "uuid": "prod-8f2c1e",
  "sale_ok": true,
  "purchase_ok": false,
  "store_id": "store-hcm-01",
  "category": "Beverage",
  "type": "consu",
  "list_price": 45000.0,
  "standard_price": 20000.0,
  "barcode": "8938500001234",
  "image_url": "https://cdn.example.com/coldbrew.jpg",
  "available_in_pos": true
}
```

**Response** - shaped by `_to_json`; includes the workflow state:

```json
{
  "id": 12,
  "name": "Cold Brew 500ml",
  "uuid": "prod-8f2c1e",
  "sale_ok": true,
  "store_id": "store-hcm-01",
  "category": "Beverage",
  "type": "consu",
  "list_price": 45000.0,
  "barcode": "8938500001234",
  "image_url": "https://cdn.example.com/coldbrew.jpg",
  "work_flow_state": "Unaccept"
}
```

**Search response** - `{ "count": <int>, "rows": [ <product>, ... ] }`.

> On create/update, if `image_url` is set the service fetches it
> (`_import_image_by_url`: 3s timeout, 10 MB / 42 MP caps) and stores the image on
> the record.

## Product - Pydantic (read-only)

Service `sync_product_pydantic`, prefix `/sync_pydantic_product_api/v1/`, auth
`public`. Paths come from explicit `@restapi.method` decorators.

| Operation | Method | Path | Input DTO | Output DTO |
|---|---|---|---|---|
| Get by id | `GET` | `/sync_pydantic_product_api/v1/sync_product_pydantic/<id>` (also `/<id>/get`) | - | `PydanticSyncProduct` |
| Search | `GET` | `/sync_pydantic_product_api/v1/sync_product_pydantic/` (also `/search`) | `SyncProductSearchParam` (`id`, `name`) | `[PydanticSyncProductShortInfo]` |

DTOs: [`core/pydantic_sync_product.py`](../core/pydantic_sync_product.py),
[`core/pydantic_sync_product_short.py`](../core/pydantic_sync_product_short.py),
[`core/sync_product_search_param.py`](../core/sync_product_search_param.py).

---

## Order - legacy (Cerberus)

Service `sync_order`, prefix `/sync_order_api/v1/`, auth `user`.

| Operation | Method | Path | Notes |
|---|---|---|---|
| Create | `POST` | `/sync_order_api/v1/sync_order` | ⚠️ writes `sale.order` **directly** (no staging gate) |
| Get by id | `GET` | `/sync_order_api/v1/sync_order/<id>` | reads `sync.order` |
| Search | `GET` | `/sync_order_api/v1/sync_order?name=<name>` | |
| Update | `PUT` | `/sync_order_api/v1/sync_order/<id>` | |

**Request body (create)** - validated by `_validator_create`. Required: `state`,
`partner_id`, and an `order_line` list.

```json
{
  "state": "sale",
  "partner_id": "44",
  "client_order_ref": "ECOM-1007",
  "picking_policy": "direct",
  "order_line": [
    { "product_id": "72", "product_uniquid": "8938500001234", "product_uom_qty": 2 }
  ]
}
```

> ⚠️ **Behavioral caveat.** If `partner_id`/`product_id` cannot be resolved the
> service falls back to hardcoded IDs (`partner_id=44`, `product_id=72`). This is
> prototype behavior - see gaps.

## Order - Pydantic (read-only, non-functional)

Service `sync_order_pydantic`, prefix `/sync_pydantic_order_api/v1/`, auth `public`.
Same route shape as the product Pydantic service.

> ⚠️ `PydanticSyncOrder` declares fields not present on the `sync.order` model
> (`ordered_at`, `partner_phone`, `total_price`, …), and search filters on `name`
> which the model lacks. These endpoints will error at runtime until the DTO and
> model are aligned.

---

## Error handling

Exception -> HTTP mapping is performed by **`base_rest` itself**, not by this addon.
`services/exception_services.py` is a framework **test harness** (exposed under
`/ping/v1/exception/<method>`) that demonstrates the mapping. It is documentation
of behavior, not application error-handling code.

| Trigger endpoint | Raised exception | HTTP status | Body |
|---|---|---|---|
| `/ping/v1/exception/user_error` | `odoo.exceptions.UserError` | `400 Bad Request` | message in JSON |
| `/ping/v1/exception/validation_error` | `odoo.exceptions.ValidationError` | `400 Bad Request` | message in JSON |
| `/ping/v1/exception/session_expired` | `odoo.http.SessionExpiredException` | `401 Unauthorized` | no description |
| `/ping/v1/exception/missing_error` | `odoo.exceptions.MissingError` | `404 Not Found` | no description |
| `/ping/v1/exception/access_error` | `odoo.exceptions.AccessError` | `403 Forbidden` | no description |
| `/ping/v1/exception/access_denied` | `odoo.exceptions.AccessDenied` | `403 Forbidden` | no description |
| `/ping/v1/exception/http_exception` | `werkzeug ... MethodNotAllowed` | `405 Method Not Allowed` | framework default |
| `/ping/v1/exception/bare_exception` | bare `IOError` | `500 Internal Server Error` | no description |

Source: [`services/exception_services.py`](../services/exception_services.py).

---

## Notes on route generation

- **Legacy (Cerberus) services** rely on `base_rest`'s convention that maps the
  method name (`get`/`search`/`create`/`update`) to an HTTP verb and path, with
  the request/response validated by the matching `_validator_*` schema. The exact
  path binding is whatever the installed `base_rest` version generates for these
  method names.
- **Pydantic services** declare routes explicitly via `@restapi.method(...)`, so
  their paths are exactly as listed above.
- A client example that pushes data into these endpoints lives in
  [`tool/`](../tool/).
