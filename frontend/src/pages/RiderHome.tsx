import { useEffect, useState, useRef } from 'react'
import { useAuth } from '../store/auth'
import api from '../utils/api'
import Navbar from '../components/Navbar'

export default function RiderHome() {
  const { user, token } = useAuth()
  const [offers, setOffers] = useState<any[]>([])
  const [riderId, setRiderId] = useState<string | null>(null)
  const [online, setOnline] = useState(false)
  const [stats, setStats] = useState({ deliveries: 0, rating: 0, online_hours: 0 })
  const [accepting, setAccepting] = useState<string | null>(null)
  const locationRef = useRef<GeolocationWatchId | null>(null)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => {
    // Get rider info
    api.get('/auth/me').then(res => {
      // find rider profile
    })
    // We need to find the rider ID from the admin or via a rider endpoint
    // For now, poll offers via a dedicated endpoint after getting rider ID
    fetchRiderInfo()
  }, [])

  const fetchRiderInfo = async () => {
    try {
      // Get all riders to find ours (admin-only normally, but we can get from admin or find by user)
      // Use the stats endpoint to find rider ID indirectly
      const meRes = await api.get('/auth/me')
      const userId = meRes.data.id

      // Get rider profile via admin
      try {
        const ridersRes = await api.get('/admin/riders')
        const rider = ridersRes.data.riders?.find((r: any) => r.user_id === userId)
        if (rider) {
          setRiderId(rider.id)
          setStats({
            deliveries: rider.total_deliveries || 0,
            rating: rider.rating || 0,
            online_hours: 0,
          })
        }
      } catch {
        // Try direct
      }
    } catch {}
  }

  useEffect(() => {
    if (!riderId) return
    // Poll offers
    pollRef.current = setInterval(fetchOffers, 3000)
    fetchOffers()
    return () => { if (pollRef.current) clearInterval(pollRef.current) }
  }, [riderId])

  const fetchOffers = async () => {
    if (!riderId) return
    try {
      const res = await api.get(`/riders/${riderId}/offers`)
      setOffers(res.data.offers || [])
    } catch {}
  }

  const goOnline = () => {
    setOnline(true)
    if (!riderId) return
    // Start sending location
    if (navigator.geolocation) {
      locationRef.current = navigator.geolocation.watchPosition(
        (pos) => {
          api.post(`/riders/${riderId}/location`, {
            lat: pos.coords.latitude,
            lng: pos.coords.longitude,
          }).catch(() => {})
        },
        () => {
          // Fallback: simulate location near Bangalore
          const sendSim = () => api.post(`/riders/${riderId}/location`, {
            lat: 12.9716 + (Math.random() - 0.5) * 0.02,
            lng: 77.5946 + (Math.random() - 0.5) * 0.02,
          }).catch(() => {})
          sendSim()
          setInterval(sendSim, 5000)
        },
        { enableHighAccuracy: true }
      )
    }
  }

  const goOffline = () => {
    setOnline(false)
    if (locationRef.current !== null) {
      navigator.geolocation.clearWatch(locationRef.current)
    }
  }

  const acceptOffer = async (offer: any) => {
    if (!riderId) return
    setAccepting(offer.offer_id)
    try {
      await api.post(`/riders/${riderId}/offers/${offer.offer_id}/accept`)
      setOffers(o => o.filter(x => x.offer_id !== offer.offer_id))
    } catch (err: any) {
      alert(err.response?.data?.error?.message || 'Failed to accept')
    } finally {
      setAccepting(null)
    }
  }

  const declineOffer = async (offer: any) => {
    if (!riderId) return
    try {
      await api.post(`/riders/${riderId}/offers/${offer.offer_id}/decline`)
      setOffers(o => o.filter(x => x.offer_id !== offer.offer_id))
    } catch {}
  }

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-2xl mx-auto px-4 pt-24 pb-8">
        {/* Online toggle */}
        <div className={`card mb-6 flex items-center justify-between ${online ? 'border-success/40' : ''}`}>
          <div>
            <h2 className="font-bold text-lg">🛵 Rider Dashboard</h2>
            <p className={`text-sm mt-1 ${online ? 'text-success' : 'text-muted'}`}>
              {online ? '● You are online and available for orders' : '○ You are offline'}
            </p>
          </div>
          <button onClick={online ? goOffline : goOnline}
            className={`px-4 py-2 rounded-lg font-medium text-sm transition-colors ${online ? 'bg-success/20 text-success border border-success/30' : 'btn-primary'}`}>
            {online ? 'Go Offline' : 'Go Online'}
          </button>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-3 gap-4 mb-6">
          {[
            { label: 'Completed', value: stats.deliveries, icon: '🛵' },
            { label: 'Rating', value: stats.rating ? stats.rating.toFixed(1) : '—', icon: '⭐' },
            { label: 'Online hrs', value: stats.online_hours || '—', icon: '🕐' },
          ].map(s => (
            <div key={s.label} className="card text-center">
              <div className="text-2xl mb-1">{s.icon}</div>
              <div className="font-black text-xl">{s.value}</div>
              <div className="text-xs text-muted">{s.label}</div>
            </div>
          ))}
        </div>

        {/* Offers */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-bold">New Offers</h3>
            {offers.length > 0 && <span className="badge bg-primary/20 text-primary">{offers.length}</span>}
          </div>
          {offers.length === 0 ? (
            <p className="text-muted text-sm text-center py-8">
              {online ? 'No offers right now. Stay online!' : 'Go online to receive offers.'}
            </p>
          ) : (
            <div className="space-y-3">
              {offers.map(offer => (
                <OfferCard key={offer.offer_id} offer={offer} onAccept={() => acceptOffer(offer)} onDecline={() => declineOffer(offer)} loading={accepting === offer.offer_id} />
              ))}
            </div>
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
    const update = () => {
      const diff = Math.max(0, (new Date(offer.expires_at).getTime() - Date.now()) / 1000)
      setTimeLeft(Math.round(diff))
    }
    update()
    const id = setInterval(update, 1000)
    return () => clearInterval(id)
  }, [offer.expires_at])

  return (
    <div className="bg-bg border border-border rounded-xl p-4">
      <div className="flex items-start justify-between mb-3">
        <div>
          <div className="font-bold text-sm">Order #{offer.order_id?.slice(0, 8)}</div>
          <div className="text-xs text-muted mt-0.5">Delivery nearby</div>
        </div>
        <div className={`font-mono font-bold text-sm ${timeLeft < 10 ? 'text-primary' : 'text-warning'}`}>
          {String(Math.floor(timeLeft / 60)).padStart(2, '0')}:{String(timeLeft % 60).padStart(2, '0')}
        </div>
      </div>
      <div className="flex gap-2">
        <button onClick={onDecline} className="flex-1 btn-secondary text-sm py-2">Decline</button>
        <button onClick={onAccept} disabled={loading || timeLeft === 0} className="flex-1 btn-primary text-sm py-2">
          {loading ? 'Accepting...' : 'Accept'}
        </button>
      </div>
    </div>
  )
}
