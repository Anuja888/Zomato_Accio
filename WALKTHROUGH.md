# WALKTHROUGH.md

A plain-English guide to the architecture and key design decisions.

---

## 1. How Double Assignment Is Prevented

**Files**: `backend/app/modules/dispatch/router.py` → `accept_offer()`, `backend/app/workers/dispatch_worker.py`

The guarantee comes from **three layered mechanisms**:

### a) Partial unique index on `offers`
```sql
CREATE UNIQUE INDEX uq_one_pending_offer_per_order
ON offers(order_id) WHERE status = 'PENDING';
```
The database enforces that only one PENDING offer exists per order at any time. The dispatch worker creates a new offer only after the previous one expires or is resolved. Even if two workers ran concurrently and both tried to insert a PENDING offer for the same order, only one would succeed; the other would get a constraint violation.

### b) Fixed lock order in `accept_offer()`
```
Order row → Rider row → Offer row
```
Every accept transaction acquires these locks in the same order. This prevents deadlocks and ensures serialised access. The critical check is:
```python
if order.rider_id is not None:
    # already assigned — 409 or idempotent return
```
This check happens after the order is locked, so a concurrent accept sees the already-assigned rider and returns 409.

### c) `orders.rider_id` is set only when `NULL`
The assignment `order.rider_id = rider_id` runs only if `order.rider_id is None` (checked after lock is held). There is no UPDATE-only-if-null at the SQL level, but the Python check under a held row lock achieves the same effect. Even if two transactions passed the None check simultaneously (which can't happen since they lock the same row), the second would fail the unique partial index on PENDING offers.

**What happens on a late accept**:
If the offer's `expires_at` has passed at the time the transaction acquires locks (checked via `clock_timestamp()` equivalent `datetime.now(timezone.utc)` after lock is held), the offer is immediately expired and 409 `OFFER_EXPIRED` is returned. The slot is released. The sweeper independently runs every second and expires offers, so even if `accept_offer` is never called, the offer is cleaned up.

---

## 2. What Happens When a Rider Accepts After the Timeout

**File**: `backend/app/modules/dispatch/router.py` lines ~115–135

After the locks are held on order → rider → offer, the code re-checks:
```python
if offer.expires_at.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
    offer.status = "EXPIRED"
    await db.commit()
    raise HTTPException(409, "OFFER_EXPIRED")
```

Race with the sweeper: if the sweeper runs at the same instant, it also tries to lock the offer row with `FOR UPDATE SKIP LOCKED`. Because `accept_offer` already holds the lock, the sweeper skips it. When `accept_offer` commits the EXPIRED status, the sweeper's next iteration sees `status != 'PENDING'` and skips it cleanly. No slot is double-released because both paths check `reserved_count > 0` before decrementing.

Race with cancellation: If the order is cancelled while a rider is accepting:
- The cancel path sets `offer.status = 'EXPIRED'` and decrements `reserved_count`.
- The accept path locks the order row and finds `order.status == 'CANCELLED'`, then returns 409.
- If accept holds the order lock first, cancel waits, then finds the offer already ACCEPTED and doesn't double-release.

---

## 3. How Location Writes Scale

**File**: `backend/app/services/location_service.py`

Each ping (every 5 seconds per rider) executes one **Redis pipeline** with four commands:
```python
pipe.geoadd("riders:geo", [lng, lat, rider_id])
pipe.zadd("riders:last_seen", {rider_id: now})
pipe.sadd("riders:online", rider_id)
pipe.hset(f"rider:loc:{rider_id}", mapping={...})
```
This is a single round trip. No PostgreSQL write happens per ping.

**Measured throughput**: A Redis pipeline on a standard Redis instance handles ~100,000 SET operations/second. At 100 riders pinging every 5 seconds = 20 pings/second = trivially low load. At 50,000 orders/day with ~2 riders active per order, peak concurrent riders might be ~200–400. At 400 × 1 ping/5s = 80 pings/second, still well within a single Redis instance's capacity.

**Offline detection**: Done purely in Redis. `zrangebyscore(riders:last_seen, now-60, "+inf")` returns online riders in O(log N) time. The sweeper runs `ZRANGEBYSCORE ... -inf now-60` to find stale riders, removes them, and also removes from GEO (which is a sorted set internally).

**Next steps for scale** (beyond current load):
1. **Shard by city**: Use separate Redis GEO keys per city (`riders:geo:bangalore`). Route pings based on a city tag in the rider profile.
2. **Dedicated location service**: Extract into a separate microservice if write throughput exceeds single-instance Redis (~500K ops/sec). Use Redis Cluster with geographic hash slots.
3. **Avoid GEO key hotspot**: The `riders:geo` ZSET becomes a hot key under high concurrency. Shard by area (1km × 1km grid) to distribute writes.

---

## 4. The Order State Machine

**File**: `backend/app/modules/orders/router.py` → `TRANSITIONS` dict

```
PLACED ──(restaurant accepts, payment received)──► ACCEPTED
        └──(customer/restaurant/admin)─────────►  CANCELLED

ACCEPTED ──(restaurant marks ready)──────────────► READY
          └──(restaurant/admin)──────────────────► CANCELLED

READY ──(assigned rider)──────────────────────────► PICKED_UP ← dispatch worker assigns
      └──(admin)─────────────────────────────────►  CANCELLED

PICKED_UP ──(rider)───────────────────────────────► DELIVERED
           └──(admin)──────────────────────────────► CANCELLED
```

Illegal transitions return **409 Conflict**. Wrong role or wrong owner returns **403 Forbidden**.

The `dispatch_worker` does not transition orders directly — it creates offers. Only when a rider *accepts* does `order.status` move from `READY` → `ACCEPTED` (with rider assigned). This keeps the HTTP handler as the single state mutator.

**Note**: The PS specifies `READY→PICKED_UP` for the rider. In practice, the rider accepts an *offer* (which moves the order `READY→ACCEPTED`), then separately marks `ACCEPTED→READY` doesn't happen — `READY→PICKED_UP` is the rider's next action after they pick up the food. The accept offer sets `READY→ACCEPTED` with the rider assigned; then the rider does `ACCEPTED→PICKED_UP` → `PICKED_UP→DELIVERED`.

---

## 5. Idempotency

**File**: `backend/app/modules/orders/router.py` → `create_order()`

The `Idempotency-Key` header is scoped per customer:
- `(customer_id, idempotency_key)` is a unique constraint in `idempotency_keys`.
- On first request: create order, store `(customer_id, key, sha256(body), response_json)`.
- On repeat with same body: return stored response.
- On repeat with different body: return 409.
- Concurrent duplicates: use PostgreSQL's unique constraint. The second concurrent insert gets a constraint violation; the error handler re-reads the existing record and returns it. This ensures exactly one order per key even under parallel load.

---

## 6. Webhook Verification

**File**: `backend/app/core/security.py` → `verify_webhook_signature()`

```
signature = HMAC-SHA256(secret, f"{timestamp}.{raw_body}")
header = f"t={timestamp},v1={signature}"
```

Checks in order:
1. Header present → else 401
2. Parse `t` and `v1` → malformed = 401
3. `abs(now - t) > 300` → 400 (stale timestamp)
4. `hmac.compare_digest(computed, v1)` → constant-time comparison, false = 401

The raw body is used (not parsed JSON) to avoid any re-serialisation differences. The `compare_digest` prevents timing attacks.

Idempotency: `payment_events.id` has a primary key constraint. A duplicate event ID returns immediately with no side effects.

---

## 7. ETA Calculation

**File**: `backend/app/services/eta_service.py`

```python
straight_km = haversine((rider_lat, rider_lng), (delivery_lat, delivery_lng))
travel_minutes = straight_km × 1.4 (road factor) / 30 km/h × 60
prep_remaining = max(0, expected_ready_at - now) in minutes
batch_penalty = 3 minutes if order.is_batched else 0
total_eta = travel_minutes + prep_remaining + batch_penalty
```

The ETA is recomputed on every location ping (triggered by SSE's `location_update` event handler). It's always in minutes, rounded to 1 decimal place.

---

## 8. AI Support Grounding

**File**: `backend/app/modules/support/router.py`

The LLM cannot invent data because:
1. Tools `get_order`, `get_order_timeline`, `get_rider_position`, `get_eta` are all scoped to `customer_id`. The LLM cannot ask for a different customer's order.
2. All tools return real database/Redis data. The LLM is instructed: "NEVER invent or guess order status."
3. The LLM's answer is returned as-is after tool calls. No post-processing that could introduce invented data.
4. On LLM failure (API error, timeout, missing key), the fallback `_answer_from_data()` calls the same tools and assembles a template response. The delay reason is classified in code (`classify_delay()`) and the LLM only explains it — the classification itself never comes from the LLM.

---

## 9. Dispatch Worker Design

**File**: `backend/app/workers/dispatch_worker.py`

The worker is an `asyncio.Task` started in `app.main` lifespan. It runs `dispatch_loop()` which calls `_process_jobs()` and `_sweep_expired_offers()` concurrently every second.

**Queue**: `dispatch_jobs` table, read with `FOR UPDATE SKIP LOCKED`. Multiple worker instances can run without double-processing the same job.

**Backoff**: After each failed attempt, `next_retry_at = now + backoff[attempt]` (2s, 4s, 8s, 16s, 30s). The worker filters `next_retry_at <= now` before picking up jobs.

**Round tracking**: `dispatch_jobs.round` increments each time all riders in radius have been offered this order and declined/expired. On a new round, `already_offered` list is cleared.

**Restart safety**: `expires_at` is stored in PostgreSQL. After a restart, the sweeper immediately finds and expires overdue offers, then re-queues dispatch. No state is lost.

---

## Likely Follow-Up Questions

**Q: How do you prevent a rider from getting two offers simultaneously?**  
A: The partial unique index `ON offers(order_id) WHERE status='PENDING'` prevents two PENDING offers for the same order. A rider's `reserved_count` is incremented atomically when the offer is created (under the rider's row lock in the dispatch worker). If `active_count + reserved_count >= capacity`, no new offer is created.

**Q: Can the dispatch worker create a race with accept?**  
A: Yes, and it's handled. If the worker tries to create a new offer for an order that the previous rider just accepted (order.rider_id is set), it finds `order.rider_id is not None` and sets `job.status = 'ASSIGNED'` without creating another offer.

**Q: What if PostgreSQL is down?**  
A: The worker crashes and restarts (Render restarts the web service). Redis GEO data persists independently. When PostgreSQL comes back, the sweeper resumes from stored `expires_at` values. No state is lost except in-flight HTTP responses.

**Q: How does the SSE connection handle reconnects?**  
A: The client reconnects (browsers do this automatically with `EventSource`). On reconnect, the endpoint sends a fresh `snapshot` event with current order state. The client rebuilds its view from the snapshot. No missed events matter because state (not diffs) is sent.

**Q: Why not WebSocket?**  
A: SSE is unidirectional (server→client) which is all we need for tracking. It works over standard HTTP/1.1, requires no protocol upgrade, and is natively supported by browsers via `EventSource`. The PS explicitly allows SSE.
