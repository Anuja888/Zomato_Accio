import { useEffect, useState, useRef } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../store/auth'

const STATUS_STEPS = [
  { key: 'PLACED',    label: 'Order Placed' },
  { key: 'ACCEPTED',  label: 'Preparing' },
  { key: 'READY',     label: 'Ready' },
  { key: 'PICKED_UP', label: 'On the Way' },
  { key: 'DELIVERED', label: 'Delivered' },
]

export default function TrackOrder() {
  const { orderId } = useParams<{ orderId: string }>()
  const { token } = useAuth()
  const navigate = useNavigate()
  const [snapshot, setSnapshot] = useState<any>(null)
  const [status, setStatus] = useState('')
  const [riderLoc, setRiderLoc] = useState<{ lat: number; lng: number } | null>(null)
  const [eta, setEta] = useState<any>(null)
  const [connected, setConnected] = useState(false)
  const esRef = useRef<EventSource | null>(null)

  useEffect(() => {
    if (!orderId) return
    if (!token) { navigate('/login'); return }
    const url = `/api/orders/${orderId}/track?token=${token}`
    const es = new EventSource(url)
    esRef.current = es

    es.addEventListener('snapshot', e => {
      const d = JSON.parse(e.data)
      setSnapshot(d); setStatus(d.status)
      if (d.rider_location) setRiderLoc(d.rider_location)
      if (d.eta) setEta(d.eta)
      setConnected(true)
    })
    es.addEventListener('status_change', e => {
      const d = JSON.parse(e.data); setStatus(d.status)
    })
    es.addEventListener('location_update', e => {
      const d = JSON.parse(e.data); setRiderLoc({ lat: d.lat, lng: d.lng })
    })
    es.addEventListener('eta_update', e => {
      const d = JSON.parse(e.data); if (d.eta) setEta(d.eta)
    })
    es.onerror = () => setConnected(false)
    return () => { es.close() }
  }, [orderId, token])

  const stepIndex = STATUS_STEPS.findIndex(s => s.key === status)

  return (
    <div className="min-h-screen bg-bg">
      <div className="max-w-2xl mx-auto px-4 pt-6 pb-10">
        {/* Back */}
        <Link to="/orders" className="flex items-center gap-2 text-sm text-[#A8A3AD] hover:text-white mb-5 transition-colors">
          ← Track Your Order
        </Link>

        <div className="card shadow-card">
          {/* Connected badge */}
          <div className="flex items-center justify-between mb-4">
            <h1 className="font-bold text-lg">Track Your Order</h1>
            <span className={`badge ${connected ? 'bg-success/15 text-success border border-success/30' : 'bg-[#2A252E] text-[#A8A3AD]'}`}>
              <span className={`w-1.5 h-1.5 rounded-full ${connected ? 'bg-success pulse-dot' : 'bg-[#A8A3AD]'}`} />
              {connected ? 'Live' : 'Connecting…'}
            </span>
          </div>

          {/* Map placeholder / actual map */}
          <MapView riderLoc={riderLoc} delivery={snapshot?.delivery} restaurant={snapshot?.restaurant} />

          {/* ETA box */}
          {eta?.eta_minutes != null && (
            <div className="flex items-center gap-4 bg-[#0D0A0E] rounded-xl p-4 my-4 border border-[#2A252E]">
              <div className="text-center">
                <p className="text-xs text-[#A8A3AD] font-medium">ETA</p>
                <p className="text-4xl font-black text-primary leading-none">{Math.round(eta.eta_minutes)}</p>
                <p className="text-xs text-[#A8A3AD]">min</p>
              </div>
              <div className="flex-1 pl-2 border-l border-[#2A252E]">
                {eta.distance_km && <p className="text-sm font-semibold">{eta.distance_km} km away</p>}
                <p className="text-xs text-[#A8A3AD] mt-0.5">
                  {eta.breakdown?.travel_minutes != null
                    ? `Travel ${eta.breakdown.travel_minutes}m${eta.breakdown.prep_remaining_minutes > 0 ? ` · Prep ${eta.breakdown.prep_remaining_minutes}m` : ''}`
                    : 'Calculating…'}
                </p>
              </div>
            </div>
          )}

          {/* Step tracker */}
          <div className="relative mt-5 mb-5">
            {/* track line */}
            <div className="absolute top-4 left-4 right-4 h-0.5 bg-[#2A252E]" />
            {stepIndex >= 0 && (
              <div
                className="absolute top-4 left-4 h-0.5 bg-primary transition-all duration-700"
                style={{ width: `${(stepIndex / (STATUS_STEPS.length - 1)) * calc100()}` }}
              />
            )}
            <div className="relative flex justify-between">
              {STATUS_STEPS.map((step, i) => {
                const done = i <= stepIndex
                const active = i === stepIndex
                return (
                  <div key={step.key} className="flex flex-col items-center gap-1.5" style={{ flex: 1 }}>
                    <div className={`w-8 h-8 rounded-full border-2 flex items-center justify-center text-xs font-bold z-10 transition-all duration-300 ${
                      done ? 'bg-primary border-primary text-white' : 'bg-[#17141A] border-[#2A252E] text-[#A8A3AD]'
                    } ${active ? 'ring-4 ring-primary/20' : ''}`}>
                      {done && i < stepIndex ? '✓' : i + 1}
                    </div>
                    <span className={`text-[10px] text-center leading-tight font-medium ${done ? 'text-white' : 'text-[#A8A3AD]'}`}>
                      {step.label}
                    </span>
                  </div>
                )
              })}
            </div>
          </div>

          {/* Rider card */}
          <div className="flex items-center gap-3 bg-[#0D0A0E] rounded-xl p-3 border border-[#2A252E]">
            <div className="w-10 h-10 rounded-full bg-gradient-to-br from-primary/30 to-primary/5 border border-primary/20 flex items-center justify-center text-xl flex-shrink-0">
              🧑
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold">
                {snapshot?.rider_id ? 'Rider Assigned' : 'Finding your rider…'}
              </p>
              <p className="text-xs text-[#A8A3AD]">
                {snapshot?.rider_id ? '⭐ 4.9 · 2.3k trips' : 'Please wait'}
              </p>
            </div>
            {snapshot?.rider_id && (
              <div className="flex gap-2">
                <a href="tel:+91" className="w-8 h-8 bg-success/15 hover:bg-success/25 border border-success/30 rounded-full flex items-center justify-center text-sm transition-colors">📞</a>
                <Link to="/support" className="w-8 h-8 bg-primary/15 hover:bg-primary/25 border border-primary/30 rounded-full flex items-center justify-center text-sm transition-colors">💬</Link>
              </div>
            )}
          </div>

          {/* Status banner */}
          <div className={`mt-4 rounded-xl p-3 text-sm text-center font-medium border ${
            status === 'DELIVERED' ? 'bg-success/10 border-success/30 text-success'
            : status === 'CANCELLED' ? 'bg-primary/10 border-primary/30 text-primary'
            : 'bg-[#0D0A0E] border-[#2A252E] text-[#A8A3AD]'
          }`}>
            {status === 'DELIVERED'  ? '✅ Your order has been delivered!' :
             status === 'CANCELLED'  ? '❌ This order was cancelled.' :
             status === 'PICKED_UP'  ? `🛵 Your order is out for delivery.${eta?.eta_minutes ? ` Estimated arrival: ${Math.round(eta.eta_minutes)} min` : ''}` :
             status === 'READY'      ? '✅ Food is ready — waiting for rider pickup.' :
             status === 'ACCEPTED'   ? '👨‍🍳 Restaurant is preparing your food.' :
             status === 'PLACED'     ? '🕐 Order placed — awaiting confirmation.' :
             !connected              ? 'Connecting to live updates…' : 'Loading…'}
          </div>
        </div>
      </div>
    </div>
  )
}

// Pure CSS map (no external tiles needed for demo, real map if Leaflet loads)
function MapView({ riderLoc, delivery, restaurant }: any) {
  const hasRider = riderLoc?.lat
  const hasDelivery = delivery?.lat

  return (
    <div className="relative bg-[#0D0A0E] rounded-xl overflow-hidden border border-[#2A252E]" style={{ height: 200 }}>
      {/* Dark map background with grid */}
      <div className="absolute inset-0 opacity-10"
        style={{ backgroundImage: 'linear-gradient(#E11D2E 1px,transparent 1px),linear-gradient(90deg,#E11D2E 1px,transparent 1px)', backgroundSize: '30px 30px' }} />

      {/* Route line SVG */}
      {hasRider && hasDelivery && (
        <svg className="absolute inset-0 w-full h-full" preserveAspectRatio="none">
          <line x1="40%" y1="50%" x2="75%" y2="40%" stroke="#E11D2E" strokeWidth="2" strokeDasharray="6,5" opacity="0.7" />
        </svg>
      )}

      {/* Markers */}
      <div className="absolute inset-0 flex items-center justify-around px-8">
        <MapPin emoji="🍽" label={restaurant?.name || 'Restaurant'} color="bg-warning/20 border-warning/40" />
        {hasRider && <MapPin emoji="🛵" label="Rider" color="bg-primary/20 border-primary/40" />}
        <MapPin emoji="🏠" label="Your location" color="bg-success/20 border-success/40" />
      </div>

      {/* Top right label */}
      <div className="absolute top-2 right-2 bg-[#17141A]/90 border border-[#2A252E] rounded-lg px-3 py-1.5 text-center backdrop-blur-sm">
        <p className="text-[9px] text-[#A8A3AD] uppercase tracking-wide">Illustration</p>
      </div>
    </div>
  )
}

function MapPin({ emoji, label, color }: { emoji: string; label: string; color: string }) {
  return (
    <div className="flex flex-col items-center gap-1">
      <div className={`w-10 h-10 rounded-full border ${color} flex items-center justify-center text-xl backdrop-blur-sm shadow-card`}>
        {emoji}
      </div>
      <span className="text-[10px] text-[#A8A3AD] font-medium text-center max-w-[60px] truncate">{label}</span>
    </div>
  )
}

function calc100() { return '100%' }
