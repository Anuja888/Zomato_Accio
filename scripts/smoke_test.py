"""
Smoke test: eval actors → create order → pay → accept → ready → ping → 
            get offer → accept offer → pick up → deliver.
Paste raw responses as required.
"""
import asyncio, hashlib, hmac, json, time, uuid
import httpx

BASE = "http://localhost:8000"
SECRET = "whsec_aiopen_r2_test"


def sign(body: bytes) -> str:
    t = str(int(time.time()))
    payload = t.encode() + b"." + body
    sig = hmac.new(SECRET.encode(), payload, hashlib.sha256).hexdigest()
    return f"t={t},v1={sig}"


def show(label, resp):
    print(f"\n{'='*60}")
    print(f"[{label}] {resp.request.method} {resp.request.url}")
    print(f"Status: {resp.status_code}")
    try:
        print(json.dumps(resp.json(), indent=2)[:800])
    except Exception:
        print(resp.text[:400])


async def run():
    async with httpx.AsyncClient(base_url=BASE, timeout=30) as c:

        # ── 1. Eval actors ──────────────────────────────────────────────────
        r = await c.post("/api/eval/actors", json={
            "riders": 2, "restaurants": 1, "customers": 1,
            "near": {"lat": 12.9716, "lng": 77.5946},
            "rider_capacity": 2,
        })
        show("A3: eval/actors", r)
        assert r.status_code == 200, f"FAIL: {r.text}"
        actors = r.json()
        rider   = actors["riders"][0]
        rest    = actors["restaurants"][0]
        cust    = actors["customers"][0]
        print(f"\n  rider_id={rider['id'][:12]}...  rest_id={rest['id'][:12]}...  cust_id={cust['id'][:12]}...")

        # ── 2. Create order ─────────────────────────────────────────────────
        idem = uuid.uuid4().hex
        r = await c.post("/api/orders",
            headers={"Authorization": f"Bearer {cust['token']}", "Idempotency-Key": idem},
            json={
                "restaurant_id": rest["id"],
                "items": [{"name": "Veg Burger", "qty": 2, "price": 15000}],
                "delivery": {"lat": 12.9800, "lng": 77.6000},
            })
        show("A6: create order", r)
        assert r.status_code == 201, f"FAIL: {r.text}"
        order = r.json()
        assert all(k in order for k in ("id","status","total")), f"Missing keys: {order}"
        print(f"\n  A7: id={order['id'][:12]}... status={order['status']} total={order['total']}")

        # ── 3. Pay ──────────────────────────────────────────────────────────
        body = json.dumps({"id": f"evt_{uuid.uuid4().hex}", "type": "payment.succeeded",
                           "data": {"order_id": order["id"], "amount": order["total"]}}).encode()
        r = await c.post("/api/payments/webhook", content=body,
                          headers={"X-Signature": sign(body), "Content-Type": "application/json"})
        show("G1: payment webhook", r)
        assert r.status_code == 200, f"FAIL: {r.text}"

        # ── 4. Restaurant accepts ────────────────────────────────────────────
        r = await c.post(f"/api/orders/{order['id']}/status",
                          headers={"Authorization": f"Bearer {rest['token']}"},
                          json={"status": "ACCEPTED"})
        show("state: ACCEPTED", r)
        assert r.status_code == 200 and r.json()["status"] == "ACCEPTED"

        # ── 5. Restaurant marks ready ────────────────────────────────────────
        r = await c.post(f"/api/orders/{order['id']}/status",
                          headers={"Authorization": f"Bearer {rest['token']}"},
                          json={"status": "READY"})
        show("state: READY → dispatch enqueued", r)
        assert r.status_code == 200 and r.json()["status"] == "READY"

        # ── 6. Rider pings location ──────────────────────────────────────────
        r = await c.post(f"/api/riders/{rider['id']}/location",
                          headers={"Authorization": f"Bearer {rider['token']}"},
                          json={"lat": 12.9716, "lng": 77.5946})
        show("D1: rider location ping", r)
        assert r.status_code == 200

        # ── 7. Wait for dispatch worker to create offer (up to 15 s) ─────────
        print("\n  Waiting up to 15s for dispatch worker to send offer...")
        offer_id = None
        for attempt in range(15):
            await asyncio.sleep(1)
            r = await c.get(f"/api/riders/{rider['id']}/offers",
                             headers={"Authorization": f"Bearer {rider['token']}"})
            offers = r.json().get("offers", [])
            if offers:
                offer_id = offers[0]["offer_id"]
                print(f"  Offer arrived after {attempt+1}s: {offers[0]}")
                break

        show("A5: GET /riders/:id/offers", r)

        if not offer_id:
            print("\n  DISPATCH WORKER did not send an offer within 15s")
            print("  (Worker runs as background asyncio task — checking if it started)")
            return

        # ── 8. Accept offer ──────────────────────────────────────────────────
        r = await c.post(f"/api/riders/{rider['id']}/offers/{offer_id}/accept",
                          headers={"Authorization": f"Bearer {rider['token']}"})
        show("E1/E6: accept offer", r)
        assert r.status_code == 200, f"Accept failed: {r.text}"

        # ── 9. Rider picks up ────────────────────────────────────────────────
        r = await c.post(f"/api/orders/{order['id']}/status",
                          headers={"Authorization": f"Bearer {rider['token']}"},
                          json={"status": "PICKED_UP"})
        show("state: PICKED_UP", r)
        assert r.status_code == 200

        # ── 10. Rider delivers ───────────────────────────────────────────────
        r = await c.post(f"/api/orders/{order['id']}/status",
                          headers={"Authorization": f"Bearer {rider['token']}"},
                          json={"status": "DELIVERED"})
        show("state: DELIVERED", r)
        assert r.status_code == 200 and r.json()["status"] == "DELIVERED"

        # ── 11. Final order state ────────────────────────────────────────────
        r = await c.get(f"/api/orders/{order['id']}",
                         headers={"Authorization": f"Bearer {cust['token']}"})
        show("final GET /orders/:id", r)
        final = r.json()
        assert final["status"] == "DELIVERED"
        assert final["id"] == order["id"]
        assert final["total"] == order["total"]
        assert final["rider_id"] is not None

        print("\n" + "="*60)
        print("SMOKE TEST PASSED ✓")
        print(f"  order_id:  {final['id']}")
        print(f"  status:    {final['status']}")
        print(f"  total:     {final['total']}")
        print(f"  rider_id:  {final['rider_id'][:12]}...")
        print("="*60)


asyncio.run(run())
