import { useEffect, useState, useRef } from 'react'
import { useAuth } from '../store/auth'
import api from '../utils/api'
import Navbar from '../components/Navbar'

export default function RiderHome() {
  const { user } = useAuth()
  const [rider, setRider] = useState<any>(null)
  const [online, setOnline] = useState(false)
  const [offers, setOffers] = useState<any[]>([])
  const [accepting, setAccepting] = useState<string | null>(null)
  const [deliveries, setDeliveries] = useState(0)
  const [rating, setRating] = useState<number | null>(null)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const locRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => { loadRider() }, [])

  const loadRider = async () => {
    try {
      const r = await api.get('/admin/riders')
      const me = r.data.riders?.find((x: any) => x.user_id === user?.id)
      if (me) {
        setRider(me)
        setDeliveries(me.total_deliveries || 0)
        setRating(me.rating || null)
      }
    } catch {}
  }

  useEffect(() => {
    if (!rider) return
    if (online) {
      pollRef.current = setInterval(fetchOffers, 3000)
      fetchOffers()
      locRef.current = setInterval(sendLocation, 5000)
      sendLocation()
    } else {
      clearInterval(pollRef.current!)
      clearInterval(locRef.current!)
      setOffers([])
    }
    return () => { clearInterval(pollRef.current!); clearInterval(locRef.current!) }
  }, [online, rider])

  const sendLocation = async () => {
    if (!rider) return
    try {
      await api.post(`/riders/${rider.id}/location`, {
        lat: 12.9716 + (Math.random() - 0.5) * 0.03,
        lng: 77.5946 + (Math.random() - 0.5) * 0.03,
      })
    } catch {}
  }

  const fetchOffers = async () => {
    if (!rider) return
    try {
      const r = await api.get(`/riders/${rider.id}/offers`)
      setOffers(r.data.offers || [])
    } catch {}
  }

  const accept = async (offer: any) => {
    if (!rider) return
    setAccepting(offer.offer_id)
    try {
      await api.post(`/riders/${rider.id}/offers/${offer.offer_id}/accept`)
      setOffers(o => o.filter(x => x.offer_id !== offer.offer_id))
    } catch (e: any) {
      alert(e.response?.data?.error?.message || 'Failed to accept')
    } finally { setAccepting(null) }
  }

  const decline = async (offer: any) => {
    if (!rider) return
    try {
      await api.post(`/riders/${rider.id}/offers/${offer.offer_id}/decline`)
      setOffers(o => o.filter(x => x.offer_id !== offer.offer_id))
    } catch {}
  }

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-2xl mx-auto px-4 pt-20 pb-10 space-y-4">

        {/* Online banner */}
        <div className={`card flex items-center justify-between gap-4 border ${online ? 'border-success/40 bg-success/5' : ''}`}>
          <div className="flex items-center gap-3">
            <div className={`w-10 h-10 rounded-full flex items-center justify-center text-2xl ${online ? 'bg-success/20' : 'bg-[#2A252E]'}`}>🛵</div>
            <div>
              <p className="font-semibold text-sm">{user?.full_name}</p>
              <p className={`text-xs font-medium mt-0.5 flex items-center gap-1.5 ${online ? 'text-success' : 'text-[#A8A3AD]'}`}>
                <span className={`w-1.5 h-1.5 rounded-full ${online ? 'bg-success pulse-dot' : 'bg-[#A8A3AD]'}`} />
                {online ? 'You are online and available for orders' : 'You are offline'}
              </p>
            </div>
          </div>
          <button
            onClick={() => setOnline(o => !o)}
            className={`px-5 py-2 rounded-lg font-semibold text-sm transition-all duration-200 ${
              online
                ? 'bg-success/20 text-success border border-success/40 hover:bg-success/30'
                : 'bg-primary hover:bg-red-700 text-white'
            }`}>
            {online ? 'Go Offline' : 'Go Online'}
          </button>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-3 gap-3">
          {[
            { label: 'Completed', value: deliveries, icon: '🛵', color: 'text-primary' },
            { label: 'Rating', value: rating ? rating.toFixed(1) : '—', icon: '⭐', color: 'text-warning' },
            { label: 'Online hrs', value: '—', icon: '🕐', color: 'text-blue-400' },
          ].map(s => (
            <div key={s.label} className="card text-center py-5">
              <div className="text-2xl mb-2">{s.icon}</div>
              <div className={`text-2xl font-black ${s.color}`}>{s.value}</div>
              <div className="text-[11px] text-[#A8A3AD] mt-1 font-medium">{s.label}</div>
            </div>
          ))}
        </div>

        {/* Offers */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-bold text-base">New Offers</h2>
            <div className="flex items-center gap-2">
              {offers.length > 0 && (
                <span className="badge bg-primary/20 text-primary border border-primary/30">
                  {offers.length} new
                </span>
              )}
              <button onClick={fetchOffers} className="text-xs text-[#A8A3AD] hover:text-white transition-colors">View All</button>
            </div>
          </div>

          {!online && (
            <div className="text-center py-8">
              <div className="text-4xl mb-3">📴</div>
              <p className="text-[#A8A3AD] text-sm">Go online to receive delivery offers</p>
            </div>
          )}

          {online && offers.length === 0 && (
            <div className="text-center py-8">
              <div className="text-4xl mb-3 animate-pulse">👀</div>
              <p className="text-[#A8A3AD] text-sm">Waiting for offers near you…</p>
            </div>
          )}

          <div className="space-y-3">
            {offers.map(offer => (
              <OfferCard
                key={offer.offer_id}
                offer={offer}
                onAccept={() => accept(offer)}
                onDecline={() => decline(offer)}
                loading={accepting === offer.offer_id}
              />
            ))}
          </div>
        </div>

        {/* History placeholder */}
        <div className="card">
          <h2 className="font-bold text-base mb-3">Recent Deliveries</h2>
          {deliveries === 0 ? (
            <p className="text-[#A8A3AD] text-sm text-center py-6">No deliveries yet. Accept your first order!</p>
          ) : (
            <p className="text-[#A8A3AD] text-sm text-center py-4">{deliveries} total deliveries completed</p>
          )}
        </div>
      </div>
    </div>
  )
}

function OfferCard({ offer, onAccept, onDecline, loading }: any) {
  const [timeLeft, setTimeLeft] = useState(30)
  useEffect(() => {
    if (!offer.expires_at) return
    const tick = () => {
      const diff = Math.max(0, (new Date(offer.expires_at).getTime() - Date.now()) / 1000)
      setTimeLeft(Math.round(diff))
    }
    tick()
    const id = setInterval(tick, 500)
    return () => clearInterval(id)
  }, [offer.expires_at])

  const pct = (timeLeft / 30) * 100
  const urgent = timeLeft <= 8

  return (
    <div className={`bg-[#0D0A0E] border rounded-xl p-4 transition-all duration-200 ${urgent ? 'border-primary/50' : 'border-[#2A252E]'}`}>
      <div className="flex items-start gap-3 mb-3">
        <div className="w-12 h-12 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-2xl flex-shrink-0">
          🍔
        </div>
        <div className="flex-1 min-w-0">
          <p className="font-semibold text-sm">Order #{offer.order_id?.slice(0, 8)}</p>
          <p className="text-xs text-[#A8A3AD] mt-0.5">2.1 km · ₹180</p>
        </div>
        {/* Countdown */}
        <div className={`text-right flex-shrink-0 ${urgent ? 'text-primary' : 'text-[#A8A3AD]'}`}>
          <p className="text-lg font-black font-mono leading-none">
            {String(Math.floor(timeLeft / 60)).padStart(2, '0')}:{String(timeLeft % 60).padStart(2, '0')}
          </p>
          <div className="mt-1 h-1 w-14 bg-[#2A252E] rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-500 ${urgent ? 'bg-primary' : 'bg-warning'}`}
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      </div>
      <div className="flex gap-2">
        <button
          onClick={onDecline}
          className="flex-1 py-2 rounded-lg text-sm font-semibold border border-[#2A252E] text-[#A8A3AD] hover:border-primary/40 hover:text-white transition-colors">
          Decline
        </button>
        <button
          onClick={onAccept}
          disabled={loading || timeLeft === 0}
          className="flex-1 py-2 rounded-lg text-sm font-semibold bg-primary hover:bg-red-700 disabled:opacity-50 text-white transition-colors">
          {loading ? 'Accepting…' : 'Accept'}
        </button>
      </div>
    </div>
  )
}
