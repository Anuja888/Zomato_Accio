# ASSUMPTIONS.md

## Decisions made without explicit PS guidance

### Auth
- JWT access tokens expire in 24h, refresh tokens in 7 days.
- Admin account seeded with `admin@tomato.live` / `Admin@123`. Credentials in `.env.example`.
- Role values: `customer`, `restaurant`, `rider`, `admin`.

### Cancellation rules
- Customer: may cancel while `PLACED` only.
- Restaurant: may cancel while `PLACED` or `ACCEPTED`.
- Admin: may cancel any order before `DELIVERED`.
- Cancellation releases reserved rider slots and all PENDING offers for that order.

### Order creation body
```json
{ "restaurant_id": "uuid", "items": [{"name": "str", "qty": 1, "price": 9.99}], "delivery": {"lat": 0.0, "lng": 0.0} }
```
Server computes `total = sum(qty * price)`.

### Status update body
```json
{ "status": "ACCEPTED" }
```

### Location update body
```json
{ "lat": 12.9716, "lng": 77.5946 }
```

### Support body
```json
{ "question": "Where is my order?", "order_id": "uuid (optional)" }
```

### Payment
- Timestamp tolerance: 5 minutes (300 seconds).
- A payment for a cancelled order is stored with `flagged_for_refund = true`; order stays cancelled.
- Payment amount must equal order total (checked in integer cents to avoid float issues; we store amounts as integers in paise/cents).

### Dispatch
- Default radius: 5 km.
- Offer timeout: 30 seconds.
- Sweeper interval: 1 second.
- Rider capacity default: 2 (overridable via `POST /api/eval/actors`).
- Lock order in accept transaction: `order → rider → offer` (consistent with alphabetical table name order to avoid deadlocks).
- After all riders in radius have been tried (one round), start a fresh round (counter resets, `offered_to` list clears per-round).
- Backoff between retries: 2s, 4s, 8s (capped at 30s).

### ETA
- Formula: `straight_line_km × 1.4 (road factor) / 30 km/h (rider speed) × 60 = minutes`.
- Before pickup, add remaining prep time: `max(0, expected_ready_at - now)`.
- Prep time default: 15 minutes from ACCEPTED.
- If rider has batched stops, add 3 min per earlier stop.

### Ratings
- Customers rate after `DELIVERED`. Scale 1–5.
- Rider rating stored as rolling average in `riders.rating`.

### Menus
- Restaurants own menu items with `name`, `description`, `price`, `available` flag.
- Order items reference menu item name and price at time of order (snapshot, no FK to menu).

### Online hours
- Rider `online_since` timestamp in Redis; accumulated in `riders.total_online_seconds` on go-offline.

### Idempotency
- `Idempotency-Key` header scoped per customer (same key from two customers = two orders).
- Stored as `(customer_id, idempotency_key, request_hash, response_json)`.
- Concurrent duplicate requests use `ON CONFLICT DO NOTHING` + re-read.

### Rate limiting
- Per-IP: 200 req/min on public endpoints.
- Simulator and eval endpoints are excluded from rate limiting when `ENABLE_EVAL_HOOKS=true`.

### Deployment
- Render.com (free tier has no sleep for web services on paid plan; using starter plan).
- PostgreSQL and Redis as Render managed services.
- Environment variables set via Render dashboard.

### Frontend
- Vite + React 18 + Tailwind CSS 3.
- Map: Leaflet (open source, no API key).
- Rider movement on map is labelled "simulated movement" when driven by simulator.

### Decline endpoint (from Section 6)
- `POST /api/riders/:id/offers/:offerId/decline` — marks offer DECLINED, releases slot, triggers next-rider dispatch.

### Simulator
- `G2`: 200 orders, 100 riders, all near a configurable lat/lng centre.
- Uses `POST /api/eval/actors` for token acquisition.
- Riders move in random walk at ~20 km/h (≈27 m per 5-second tick).

### Stored amounts
- All monetary values stored as integers in the smallest currency unit (paise for ₹, cents for $).
- API surfaces them as integers; frontend divides by 100 for display.
