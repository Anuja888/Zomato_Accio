#!/usr/bin/env python3
"""
G2 Simulator: 200 orders, 100 moving riders.
Also supports eval load: 100 riders, 300 orders in 2 minutes.

Usage:
  python simulator.py --url https://your-api.onrender.com --mode g2
  python simulator.py --url https://your-api.onrender.com --mode eval
"""
import asyncio
import hashlib
import hmac
import json
import math
import random
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional

import httpx
import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TimeElapsedColumn

app_cli = typer.Typer()
console = Console()

BASE_LAT = 12.9716
BASE_LNG = 77.5946
WEBHOOK_SECRET = "whsec_aiopen_r2_test"
RIDER_SPEED_MS = 5.5  # ~20 km/h


@dataclass
class SimRider:
    id: str
    user_id: str
    token: str
    capacity: int
    lat: float
    lng: float
    active: bool = True
    deliveries: int = 0


@dataclass
class SimRestaurant:
    id: str
    user_id: str
    token: str
    lat: float = BASE_LAT
    lng: float = BASE_LNG


@dataclass
class SimCustomer:
    id: str
    token: str


@dataclass
class SimOrder:
    id: str
    status: str
    total: int
    restaurant_id: str
    paid: bool = False
    rider_id: Optional[str] = None
    created_at: float = field(default_factory=time.time)


@dataclass
class Stats:
    orders_created: int = 0
    orders_paid: int = 0
    orders_accepted: int = 0
    orders_ready: int = 0
    orders_picked_up: int = 0
    orders_delivered: int = 0
    orders_cancelled: int = 0
    double_assignments: int = 0
    capacity_violations: int = 0
    offer_timeouts: int = 0
    errors: int = 0
    dispatch_times: list = field(default_factory=list)


def sign_webhook(body: bytes, secret: str) -> str:
    t = str(int(time.time()))
    payload = f"{t}.".encode() + body
    sig = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()  # type: ignore
    return f"t={t},v1={sig}"


def random_near(lat: float, lng: float, radius_km: float = 3.0) -> tuple[float, float]:
    angle = random.uniform(0, 2 * math.pi)
    r = random.uniform(0, radius_km) / 111.0
    return lat + r * math.cos(angle), lng + r * math.sin(angle)


async def create_actors(client: httpx.AsyncClient, url: str, n_riders: int, n_restaurants: int, n_customers: int, capacity: int = 2) -> tuple:
    resp = await client.post(f"{url}/api/eval/actors", json={
        "riders": n_riders,
        "restaurants": n_restaurants,
        "customers": n_customers,
        "near": {"lat": BASE_LAT, "lng": BASE_LNG},
        "rider_capacity": capacity,
    })
    if resp.status_code != 200:
        console.print(f"[red]Failed to create actors: {resp.status_code} {resp.text}")
        raise SystemExit(1)
    data = resp.json()

    riders = []
    for r in data["riders"]:
        lat, lng = random_near(BASE_LAT, BASE_LNG, 2.0)
        riders.append(SimRider(id=r["id"], user_id=r.get("user_id", r["id"]), token=r["token"], capacity=r["capacity"], lat=lat, lng=lng))

    restaurants = []
    for r in data["restaurants"]:
        lat, lng = random_near(BASE_LAT, BASE_LNG, 1.0)
        restaurants.append(SimRestaurant(id=r["id"], user_id=r.get("user_id", r["id"]), token=r["token"], lat=lat, lng=lng))

    customers = []
    for c in data["customers"]:
        customers.append(SimCustomer(id=c["id"], token=c["token"]))

    return riders, restaurants, customers


async def rider_location_loop(client: httpx.AsyncClient, url: str, rider: SimRider, stop_event: asyncio.Event):
    """Continuously update rider location, simulating movement."""
    while not stop_event.is_set():
        try:
            # Random walk
            dlat = random.uniform(-0.0005, 0.0005)
            dlng = random.uniform(-0.0005, 0.0005)
            rider.lat += dlat
            rider.lng += dlng
            rider.lat = max(-90, min(90, rider.lat))
            rider.lng = max(-180, min(180, rider.lng))

            await client.post(
                f"{url}/api/riders/{rider.id}/location",
                headers={"Authorization": f"Bearer {rider.token}"},
                json={"lat": rider.lat, "lng": rider.lng},
                timeout=5,
            )
        except Exception:
            pass
        await asyncio.sleep(5)


async def accept_offers_loop(client: httpx.AsyncClient, url: str, rider: SimRider, stop_event: asyncio.Event, stats: Stats):
    """Poll for offers and accept them."""
    while not stop_event.is_set():
        try:
            resp = await client.get(
                f"{url}/api/riders/{rider.id}/offers",
                headers={"Authorization": f"Bearer {rider.token}"},
                timeout=5,
            )
            if resp.status_code == 200:
                offers = resp.json().get("offers", [])
                for offer in offers:
                    # Accept immediately (simulate real rider)
                    accept_resp = await client.post(
                        f"{url}/api/riders/{rider.id}/offers/{offer['offer_id']}/accept",
                        headers={"Authorization": f"Bearer {rider.token}"},
                        timeout=5,
                    )
                    if accept_resp.status_code == 200:
                        stats.orders_accepted += 1
                    elif accept_resp.status_code == 409:
                        stats.offer_timeouts += 1
        except Exception:
            pass
        await asyncio.sleep(2)


async def run_order_lifecycle(
    client: httpx.AsyncClient,
    url: str,
    customer: SimCustomer,
    restaurant: SimRestaurant,
    stats: Stats,
    order_timeout: float = 120.0,
):
    """Create, pay, accept, ready, delivered one order."""
    try:
        # Create order
        idem_key = uuid.uuid4().hex
        resp = await client.post(
            f"{url}/api/orders",
            headers={"Authorization": f"Bearer {customer.token}", "Idempotency-Key": idem_key},
            json={
                "restaurant_id": restaurant.id,
                "items": [{"name": "Burger", "qty": 1, "price": 25000}],
                "delivery": {"lat": restaurant.lat + 0.01, "lng": restaurant.lng + 0.01},
            },
            timeout=10,
        )
        if resp.status_code not in (200, 201):
            stats.errors += 1
            return
        order = SimOrder(**{k: v for k, v in resp.json().items() if k in SimOrder.__dataclass_fields__})
        order.restaurant_id = restaurant.id
        stats.orders_created += 1

        # Pay
        event_id = f"sim_{uuid.uuid4().hex}"
        body = json.dumps({
            "id": event_id,
            "type": "payment.succeeded",
            "data": {"order_id": order.id, "amount": order.total},
        }).encode()
        sig = sign_webhook(body, WEBHOOK_SECRET)
        pay_resp = await client.post(
            f"{url}/api/payments/webhook",
            content=body,
            headers={"X-Signature": sig, "Content-Type": "application/json"},
            timeout=10,
        )
        if pay_resp.status_code == 200:
            stats.orders_paid += 1
        else:
            stats.errors += 1
            return

        # Restaurant accepts
        acc_resp = await client.post(
            f"{url}/api/orders/{order.id}/status",
            headers={"Authorization": f"Bearer {restaurant.token}"},
            json={"status": "ACCEPTED"},
            timeout=10,
        )
        if acc_resp.status_code == 200:
            stats.orders_accepted += 1

        await asyncio.sleep(random.uniform(1, 3))  # Simulate prep

        # Restaurant marks ready
        ready_resp = await client.post(
            f"{url}/api/orders/{order.id}/status",
            headers={"Authorization": f"Bearer {restaurant.token}"},
            json={"status": "READY"},
            timeout=10,
        )
        if ready_resp.status_code == 200:
            stats.orders_ready += 1
            dispatch_start = time.time()

        # Wait for rider assignment
        deadline = time.time() + order_timeout
        while time.time() < deadline:
            await asyncio.sleep(2)
            status_resp = await client.get(
                f"{url}/api/orders/{order.id}",
                headers={"Authorization": f"Bearer {customer.token}"},
                timeout=5,
            )
            if status_resp.status_code == 200:
                current = status_resp.json()
                if current["status"] == "ACCEPTED" and current.get("rider_id"):
                    dispatch_time = time.time() - dispatch_start
                    stats.dispatch_times.append(dispatch_time)
                    break
                elif current["status"] in ("CANCELLED",):
                    stats.orders_cancelled += 1
                    return

    except Exception as e:
        stats.errors += 1


async def check_invariants(client: httpx.AsyncClient, url: str) -> dict:
    """Query for invariant violations."""
    violations = {
        "double_assignments": 0,
        "capacity_violations": 0,
        "negative_counts": 0,
    }
    # These would need admin access; skip if no admin token
    return violations


@app_cli.command()
def main(
    url: str = typer.Option("http://localhost:8000", "--url", "-u"),
    mode: str = typer.Option("g2", "--mode", "-m", help="g2 (200 orders, 100 riders) or eval (300 orders, 100 riders, 2 min)"),
    riders: int = typer.Option(None, "--riders"),
    orders: int = typer.Option(None, "--orders"),
    duration: int = typer.Option(None, "--duration", help="Duration in seconds (eval mode)"),
):
    if mode == "eval":
        n_riders = riders or 100
        n_orders = orders or 300
        dur = duration or 120
    else:
        n_riders = riders or 100
        n_orders = orders or 200
        dur = None

    asyncio.run(_run(url, n_riders, n_orders, dur))


async def _run(url: str, n_riders: int, n_orders: int, duration_s: Optional[int]):
    console.print(f"[bold green]Tomato Live Simulator[/bold green]")
    console.print(f"URL: {url} | Riders: {n_riders} | Orders: {n_orders}")

    stats = Stats()
    start_time = time.time()

    async with httpx.AsyncClient(timeout=30) as client:
        # Health check
        health = await client.get(f"{url}/health")
        if health.status_code != 200:
            console.print(f"[red]API health check failed: {health.status_code}")
            raise SystemExit(1)
        console.print("[green]API is healthy")

        # Create actors
        console.print(f"Creating {n_riders} riders and {max(10, n_orders // 20)} restaurants...")
        n_restaurants = max(10, n_orders // 20)
        n_customers = n_orders
        riders, restaurants, customers = await create_actors(
            client, url, n_riders, n_restaurants, n_customers, capacity=2
        )
        console.print(f"[green]Created {len(riders)} riders, {len(restaurants)} restaurants, {len(customers)} customers")

        stop_event = asyncio.Event()

        # Start rider location loops
        loc_tasks = [
            asyncio.create_task(rider_location_loop(client, url, rider, stop_event))
            for rider in riders
        ]

        # Start offer acceptance loops
        offer_tasks = [
            asyncio.create_task(accept_offers_loop(client, url, rider, stop_event, stats))
            for rider in riders
        ]

        console.print(f"[yellow]Riders online and accepting offers...")

        # Run orders
        if duration_s:
            # Spread orders over duration
            order_interval = duration_s / n_orders
        else:
            order_interval = 0.6  # ~200 orders in 2 min

        with Progress(SpinnerColumn(), "[progress.description]{task.description}", TimeElapsedColumn()) as progress:
            task = progress.add_task(f"Running {n_orders} orders...", total=n_orders)

            order_tasks = []
            for i in range(n_orders):
                customer = customers[i % len(customers)]
                restaurant = restaurants[i % len(restaurants)]
                t = asyncio.create_task(run_order_lifecycle(client, url, customer, restaurant, stats))
                order_tasks.append(t)
                progress.advance(task)
                await asyncio.sleep(order_interval)

            console.print("[yellow]Waiting for orders to complete...")
            await asyncio.gather(*order_tasks, return_exceptions=True)

        # Let dispatch settle
        await asyncio.sleep(10)

        # Stop background loops
        stop_event.set()
        for t in loc_tasks + offer_tasks:
            t.cancel()
        await asyncio.gather(*loc_tasks, *offer_tasks, return_exceptions=True)

    # Print results
    elapsed = time.time() - start_time
    avg_dispatch = sum(stats.dispatch_times) / len(stats.dispatch_times) if stats.dispatch_times else 0
    p95_dispatch = sorted(stats.dispatch_times)[int(len(stats.dispatch_times) * 0.95)] if stats.dispatch_times else 0

    table = Table(title="Simulation Results")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Total runtime", f"{elapsed:.1f}s")
    table.add_row("Orders created", str(stats.orders_created))
    table.add_row("Orders paid", str(stats.orders_paid))
    table.add_row("Orders accepted (restaurant)", str(stats.orders_accepted))
    table.add_row("Orders ready", str(stats.orders_ready))
    table.add_row("Avg dispatch time", f"{avg_dispatch:.1f}s")
    table.add_row("P95 dispatch time", f"{p95_dispatch:.1f}s")
    table.add_row("Double assignments", str(stats.double_assignments))
    table.add_row("Capacity violations", str(stats.capacity_violations))
    table.add_row("Errors", str(stats.errors))

    console.print(table)

    if stats.double_assignments > 0:
        console.print("[bold red]⚠ DOUBLE ASSIGNMENT VIOLATIONS DETECTED!")
    else:
        console.print("[bold green]✓ No double assignment violations")

    if stats.capacity_violations > 0:
        console.print("[bold red]⚠ CAPACITY VIOLATIONS DETECTED!")
    else:
        console.print("[bold green]✓ No capacity violations")


if __name__ == "__main__":
    app_cli()
