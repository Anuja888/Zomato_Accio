# Tomato Live 🍅

**Real-time food delivery platform** — order dispatch, live tracking, AI support.

[![Live API](https://img.shields.io/badge/Live_API-tomato--live--api.onrender.com-E11D2E)](https://tomato-live-api.onrender.com)
[![Live App](https://img.shields.io/badge/Live_App-tomato--live--frontend.onrender.com-E11D2E)](https://tomato-live-frontend.onrender.com)
[![API Docs](https://img.shields.io/badge/Docs-/docs-blue)](https://tomato-live-api.onrender.com/docs)

---

## Live URLs

| Resource | URL |
|---|---|
| **API** | `https://tomato-live-api.onrender.com` |
| **Frontend** | `https://tomato-live-frontend.onrender.com` |
| **OpenAPI Docs** | `https://tomato-live-api.onrender.com/docs` |
| **Health** | `https://tomato-live-api.onrender.com/health` |

## Demo Credentials

| Role | Email | Password |
|---|---|---|
| **Admin** | `admin@tomato.live` | `Admin@123` |
| **Customer** | Register at `/register` | Your choice |
| **Restaurant** | Register at `/register` | Your choice |
| **Rider** | Register at `/register` | Your choice |

## Payment Webhook Secret

```
PAYMENT_WEBHOOK_SECRET=whsec_aiopen_r2_test
```

## Quick Start (Docker)

```bash
git clone https://github.com/YOUR_USERNAME/tomato-live
cd tomato-live
cp backend/.env.example backend/.env
# Edit backend/.env with your values
docker compose up --build
```

API: `http://localhost:8000`  
Frontend: `http://localhost:80`  
Docs: `http://localhost:8000/docs`

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│                     API Gateway (FastAPI)                  │
│  auth | orders | dispatch | locations | tracking |        │
│  payments | support | admin | eval                        │
└─────────────┬────────────────────────┬───────────────────┘
              │                        │
     ┌────────▼────────┐    ┌──────────▼──────────┐
     │   PostgreSQL    │    │        Redis          │
     │  source of      │    │  GEO positions        │
     │  truth          │    │  pub/sub events       │
     │  dispatch queue │    │  last-seen timestamps │
     └─────────────────┘    └─────────────────────┘
              │
     ┌────────▼────────┐
     │ Dispatch Worker  │
     │ (async task,     │
     │  FOR UPDATE      │
     │  SKIP LOCKED)    │
     └─────────────────┘
```

## Module Map

| Module | Files | Purpose |
|---|---|---|
| `auth` | `modules/auth/router.py` | JWT register/login/refresh |
| `orders` | `modules/orders/router.py` | CRUD + state machine |
| `dispatch` | `modules/dispatch/router.py` | Offer accept/decline |
| `locations` | `modules/locations/router.py` | Rider GPS pings |
| `tracking` | `modules/tracking/router.py` | SSE streaming |
| `payments` | `modules/payments/router.py` | Webhook + mock-pay |
| `support` | `modules/support/router.py` | LLM + fallback |
| `admin` | `modules/admin/router.py` | Stats + management |
| `eval` | `modules/eval/router.py` | Test hook actors |
| `restaurants` | `modules/restaurants/router.py` | Menu + orders |
| Dispatch worker | `workers/dispatch_worker.py` | Async job processor |
| Location service | `services/location_service.py` | Redis GEO |
| ETA service | `services/eta_service.py` | Straight-line + prep |
| Delay service | `services/delay_service.py` | Reason classification |
| Pub/Sub | `services/pubsub.py` | Redis channels |

## Database Schema

```sql
users           (id, email, hashed_password, full_name, role, is_active, phone)
restaurants     (id, user_id, name, address, lat, lng)
menu_items      (id, restaurant_id, name, description, price, available)
riders          (id, user_id, capacity, active_count, reserved_count, rating)
orders          (id, customer_id, restaurant_id, rider_id, status, total, ...)
order_items     (id, order_id, name, qty, price)
order_timeline  (id, order_id, status, actor_id, actor_role, note, created_at)
offers          (id, order_id, rider_id, status, expires_at)
                UNIQUE INDEX ON (order_id) WHERE status = 'PENDING'
payment_events  (id [PK=provider_id], order_id, event_type, amount, flagged)
idempotency_keys(id, customer_id, key, request_hash, response_json)
                UNIQUE (customer_id, key)
dispatch_jobs   (id, order_id, status, attempt, round, next_retry_at)
ratings         (id, order_id, rider_id, customer_id, score)
system_settings (key, value, updated_at)
```

## Key API Endpoints

```
POST /api/auth/register        Register user (customer/rider/restaurant)
POST /api/auth/login           Get JWT tokens
GET  /api/auth/me              Current user profile

POST /api/orders               Create order (Idempotency-Key header)
GET  /api/orders/:id           Get order
POST /api/orders/:id/status    Update status
GET  /api/orders/:id/track     SSE tracking stream
GET  /api/orders/:id/timeline  Status history

POST /api/riders/:id/location              Update location
GET  /api/riders/:id/offers                Live offers
POST /api/riders/:id/offers/:id/accept     Accept offer
POST /api/riders/:id/offers/:id/decline    Decline offer

POST /api/payments/webhook     HMAC-signed webhook
POST /api/payments/mock-pay    Frontend mock payment

POST /api/support/ask          AI support

POST /api/eval/actors          Test hook (ENABLE_EVAL_HOOKS=true)

GET  /api/admin/stats          Dashboard stats
GET  /api/admin/orders         All orders
GET  /api/admin/riders         All riders with online status
```

## Simulator

```bash
# G2: 200 orders, 100 riders
python scripts/simulator.py --url https://tomato-live-api.onrender.com --mode g2

# Eval load: 100 riders, 300 orders in 2 minutes
python scripts/simulator.py --url https://tomato-live-api.onrender.com --mode eval
```

## Running Tests

```bash
cd backend
pytest tests/ -v --asyncio-mode=auto
```

## Environment Variables

See `backend/.env.example` for the full list. Required:
- `DATABASE_URL` — PostgreSQL async URL
- `REDIS_URL` — Redis URL
- `JWT_SECRET` — Random secret for JWT signing
- `PAYMENT_WEBHOOK_SECRET` — Set to `whsec_aiopen_r2_test`
- `ENABLE_EVAL_HOOKS` — Set to `true` on deployment

## Tech Stack

- **Backend**: FastAPI, PostgreSQL (asyncpg), Redis, SQLAlchemy async, Alembic
- **Dispatch**: PostgreSQL `FOR UPDATE SKIP LOCKED` queue, asyncio background task
- **Realtime**: SSE via `sse-starlette`, Redis pub/sub
- **Auth**: JWT (python-jose), bcrypt (passlib)
- **AI Support**: OpenAI GPT-4o-mini with tool calls + template fallback
- **Frontend**: React 18, Vite, Tailwind CSS, Leaflet, Recharts, Zustand
- **Deploy**: Render.com, Docker
