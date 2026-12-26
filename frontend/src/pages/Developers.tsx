import Navbar from '../components/Navbar'

const ENDPOINTS = [
  { method: 'POST', path: '/api/orders', desc: 'Create a new order', color: 'bg-success/20 text-success' },
  { method: 'GET', path: '/api/orders/:id', desc: 'Get order details', color: 'bg-blue-500/20 text-blue-400' },
  { method: 'GET', path: '/api/orders/:id/track', desc: 'Track order (SSE)', color: 'bg-blue-500/20 text-blue-400' },
  { method: 'POST', path: '/api/riders/:id/location', desc: 'Update rider location', color: 'bg-success/20 text-success' },
  { method: 'POST', path: '/api/payments/webhook', desc: 'Payment webhook', color: 'bg-success/20 text-success' },
  { method: 'POST', path: '/api/eval/actors', desc: 'Create test actors', color: 'bg-warning/20 text-warning' },
  { method: 'GET', path: '/api/riders/:id/offers', desc: 'Get rider offers', color: 'bg-blue-500/20 text-blue-400' },
  { method: 'POST', path: '/api/riders/:id/offers/:id/accept', desc: 'Accept offer', color: 'bg-success/20 text-success' },
]

export default function Developers() {
  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-5xl mx-auto px-6 pt-24 pb-16">
        <div className="mb-8">
          <h1 className="text-4xl font-black mb-2">API Documentation</h1>
          <p className="text-muted">Interactive documentation for the Tomato Live API</p>
          <a href="/docs" className="inline-flex items-center gap-2 mt-4 btn-primary">
            GET /docs
          </a>
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <div className="card">
            <h2 className="font-bold text-lg mb-4">🔑 Authentication</h2>
            <p className="text-muted text-sm mb-3">All protected endpoints require a JWT Bearer token.</p>
            <code className="block bg-bg p-3 rounded-lg text-xs text-success">
              Authorization: Bearer &lt;access_token&gt;
            </code>
            <p className="text-xs text-muted mt-3">Roles: customer, restaurant, rider, admin</p>
          </div>

          <div className="card">
            <h2 className="font-bold text-lg mb-4">🎯 Testing Hook</h2>
            <p className="text-muted text-sm mb-3">Create test actors for automated testing:</p>
            <code className="block bg-bg p-3 rounded-lg text-xs text-warning whitespace-pre">{`POST /api/eval/actors
{
  "riders": 5,
  "restaurants": 2,
  "customers": 10,
  "near": {"lat": 12.97, "lng": 77.59},
  "rider_capacity": 2
}`}</code>
          </div>

          <div className="card lg:col-span-2">
            <h2 className="font-bold text-lg mb-4">🔗 Key Endpoints</h2>
            <div className="space-y-2">
              {ENDPOINTS.map(ep => (
                <div key={ep.path} className="flex items-center gap-3 p-3 bg-bg rounded-lg">
                  <span className={`badge ${ep.color} font-mono text-xs w-14 justify-center`}>{ep.method}</span>
                  <code className="text-sm font-mono flex-1">{ep.path}</code>
                  <span className="text-muted text-xs">{ep.desc}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h2 className="font-bold text-lg mb-4">💳 Payment Webhook</h2>
            <p className="text-muted text-sm mb-3">HMAC-SHA256 signed webhook:</p>
            <code className="block bg-bg p-3 rounded-lg text-xs whitespace-pre">{`X-Signature: t=<unix>,v1=<hex>
HMAC-SHA256(secret, "<t>.<body>")`}</code>
            <p className="text-xs text-muted mt-2">Secret: <span className="text-warning">whsec_aiopen_r2_test</span></p>
          </div>

          <div className="card">
            <h2 className="font-bold text-lg mb-4">📡 SSE Tracking</h2>
            <p className="text-muted text-sm mb-3">Real-time events via Server-Sent Events:</p>
            <div className="space-y-1">
              {['snapshot', 'status_change', 'location_update', 'eta_update', 'heartbeat'].map(e => (
                <div key={e} className="flex items-center gap-2 text-xs">
                  <span className="w-2 h-2 bg-primary rounded-full" />
                  <code className="text-success">{e}</code>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h2 className="font-bold text-lg mb-4">❌ Error Format</h2>
            <code className="block bg-bg p-3 rounded-lg text-xs text-primary whitespace-pre">{`{
  "error": {
    "code": "OFFER_EXPIRED",
    "message": "...",
    "details": [...]
  }
}`}</code>
          </div>

          <div className="card">
            <h2 className="font-bold text-lg mb-4">🌐 WebSocket (Riders)</h2>
            <p className="text-muted text-sm mb-3">Riders receive offers via Redis pub/sub channel:</p>
            <code className="block bg-bg p-3 rounded-lg text-xs whitespace-pre">{`rider:offers:<rider_id>
{
  "type": "new_offer",
  "offer_id": "...",
  "order_id": "..."
}`}</code>
          </div>
        </div>
      </div>
    </div>
  )
}
