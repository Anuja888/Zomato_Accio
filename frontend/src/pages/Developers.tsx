import Navbar from '../components/Navbar'
import { Link } from 'react-router-dom'

const ENDPOINTS = [
  { m: 'GET',  c: 'bg-blue-500/20 text-blue-400',    path: '/api/orders/:id',                   desc: 'Get order details' },
  { m: 'POST', c: 'bg-success/20 text-success',       path: '/api/orders',                       desc: 'Create a new order' },
  { m: 'GET',  c: 'bg-blue-500/20 text-blue-400',    path: '/api/orders/:id/track',             desc: 'Track order (SSE)' },
  { m: 'POST', c: 'bg-success/20 text-success',       path: '/api/riders/:id/location',          desc: 'Update rider location' },
  { m: 'POST', c: 'bg-success/20 text-success',       path: '/api/payments/webhook',             desc: 'Payment webhook' },
  { m: 'POST', c: 'bg-warning/20 text-warning',       path: '/api/eval/actors',                  desc: 'Create test actors' },
  { m: 'GET',  c: 'bg-blue-500/20 text-blue-400',    path: '/api/riders/:id/offers',            desc: 'Get live offers' },
  { m: 'POST', c: 'bg-success/20 text-success',       path: '/api/riders/:id/offers/:id/accept', desc: 'Accept offer' },
  { m: 'POST', c: 'bg-primary/20 text-primary',       path: '/api/support/ask',                  desc: 'AI support' },
]

export default function Developers() {
  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-6xl mx-auto px-5 pt-24 pb-16">

        {/* Hero */}
        <div className="flex items-start justify-between mb-8 flex-wrap gap-4">
          <div>
            <div className="flex items-center gap-3 mb-3">
              <div className="w-10 h-10 rounded-xl bg-primary/15 border border-primary/30 flex items-center justify-center">📡</div>
              <div>
                <h1 className="font-black text-2xl">API Documentation</h1>
                <p className="text-sm text-[#A8A3AD]">Interactive documentation for the Tomato Live API</p>
              </div>
            </div>
          </div>
          <a href="/docs" target="_blank"
            className="btn-primary text-sm py-2 px-5">
            GET /docs →
          </a>
        </div>

        <div className="grid lg:grid-cols-5 gap-5">

          {/* Left sidebar nav */}
          <div className="lg:col-span-1">
            <div className="card sticky top-6 space-y-0.5">
              {['Authentication','Riders','Orders','Payments','Support','WebSocket','Schemas'].map(s => (
                <div key={s} className="text-sm text-[#A8A3AD] hover:text-white cursor-pointer py-1.5 px-2 rounded-lg hover:bg-white/5 transition-colors">
                  {s}
                </div>
              ))}
              <hr className="border-[#2A252E] my-2" />
              <div className="text-xs text-[#A8A3AD] px-2 font-medium">Testing Hook</div>
              <div className="text-sm text-warning/80 hover:text-warning cursor-pointer py-1.5 px-2 rounded-lg hover:bg-white/5 transition-colors">
                /api/eval/actors
              </div>
            </div>
          </div>

          {/* Main content */}
          <div className="lg:col-span-4 space-y-5">

            {/* Key Endpoints */}
            <div className="card">
              <h2 className="font-bold mb-4">Key Endpoints</h2>
              <div className="space-y-2">
                {ENDPOINTS.map(ep => (
                  <div key={ep.path} className="flex items-center gap-3 p-3 bg-[#0D0A0E] rounded-xl hover:bg-[#0D0A0E]/80 transition-colors">
                    <span className={`badge ${ep.c} font-mono text-[10px] w-12 justify-center flex-shrink-0`}>{ep.m}</span>
                    <code className="text-sm font-mono flex-1 text-white truncate">{ep.path}</code>
                    <span className="text-xs text-[#A8A3AD] hidden sm:block flex-shrink-0">{ep.desc}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid md:grid-cols-2 gap-5">
              {/* Auth */}
              <div className="card">
                <h2 className="font-bold mb-3">🔑 Authentication</h2>
                <p className="text-xs text-[#A8A3AD] mb-3">All protected endpoints require a JWT Bearer token.</p>
                <div className="bg-[#0D0A0E] rounded-xl p-3 font-mono text-xs text-success border border-[#2A252E]">
                  Authorization: Bearer &lt;token&gt;
                </div>
                <p className="text-xs text-[#A8A3AD] mt-2">Roles: <span className="text-white">customer · restaurant · rider · admin</span></p>
              </div>

              {/* Webhook */}
              <div className="card">
                <h2 className="font-bold mb-3">💳 Payment Webhook</h2>
                <div className="bg-[#0D0A0E] rounded-xl p-3 font-mono text-xs border border-[#2A252E] space-y-1">
                  <p className="text-[#A8A3AD]">X-Signature: t=&lt;unix&gt;,v1=&lt;hex&gt;</p>
                  <p className="text-success">HMAC-SHA256(secret, "{`t.body`}")</p>
                </div>
                <p className="text-xs text-[#A8A3AD] mt-2">Secret: <code className="text-warning">whsec_aiopen_r2_test</code></p>
              </div>

              {/* SSE */}
              <div className="card">
                <h2 className="font-bold mb-3">📡 SSE Events</h2>
                <div className="space-y-1.5">
                  {['snapshot','status_change','location_update','eta_update','heartbeat'].map(e => (
                    <div key={e} className="flex items-center gap-2">
                      <span className="w-1.5 h-1.5 bg-primary rounded-full flex-shrink-0" />
                      <code className="text-xs text-success">{e}</code>
                    </div>
                  ))}
                </div>
                <p className="text-xs text-[#A8A3AD] mt-3">Auth via <code className="text-white">?token=</code> query param or Bearer header.</p>
              </div>

              {/* Error format */}
              <div className="card">
                <h2 className="font-bold mb-3">❌ Error Format</h2>
                <div className="bg-[#0D0A0E] rounded-xl p-3 font-mono text-xs border border-[#2A252E]">
                  <p className="text-[#A8A3AD]">{"{"}</p>
                  <p className="pl-4 text-white">"error": {"{"}</p>
                  <p className="pl-8 text-primary">"code": "OFFER_EXPIRED"</p>
                  <p className="pl-8 text-[#A8A3AD]">"message": "..."</p>
                  <p className="pl-8 text-[#A8A3AD]">"details": [...]</p>
                  <p className="pl-4 text-white">{"}"}</p>
                  <p className="text-[#A8A3AD]">{"}"}</p>
                </div>
              </div>

              {/* Eval hook */}
              <div className="card md:col-span-2">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="font-bold">🧪 Testing Hook</h2>
                  <span className="badge bg-warning/20 text-warning border border-warning/30">POST</span>
                </div>
                <code className="block text-xs text-[#A8A3AD] mb-2 font-mono">/api/eval/actors</code>
                <div className="grid md:grid-cols-2 gap-3">
                  <div className="bg-[#0D0A0E] rounded-xl p-3 border border-[#2A252E] font-mono text-xs">
                    <p className="text-[#A8A3AD] mb-1">Request body:</p>
                    <p className="text-white">{"{"}</p>
                    <p className="pl-4 text-success">"riders": 3,</p>
                    <p className="pl-4 text-success">"restaurants": 1,</p>
                    <p className="pl-4 text-success">"customers": 2,</p>
                    <p className="pl-4 text-success">"near": {"{"}"lat": 12.97, "lng": 77.59{"}"}</p>
                    <p className="pl-4 text-success">"rider_capacity": 2</p>
                    <p className="text-white">{"}"}</p>
                  </div>
                  <div className="bg-[#0D0A0E] rounded-xl p-3 border border-[#2A252E] font-mono text-xs">
                    <p className="text-[#A8A3AD] mb-1">Response:</p>
                    <p className="text-white">{"{"}</p>
                    <p className="pl-4 text-success">"riders": [{"{"}"id", "token", "capacity"{"}"}],</p>
                    <p className="pl-4 text-success">"restaurants": [{"{"}"id", "token"{"}"}],</p>
                    <p className="pl-4 text-success">"customers": [{"{"}"id", "token"{"}"}]</p>
                    <p className="text-white">{"}"}</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
