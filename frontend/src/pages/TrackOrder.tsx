import { useEffect, useState, useRef } from 'react'
import { useParams, Link } from 'react-router-dom'
import { MapContainer, TileLayer, Marker, Popup, Polyline } from 'react-leaflet'
import L from 'leaflet'
import { useAuth } from '../store/auth'

const STATUS_STEPS = ['PLACED', 'ACCEPTED', 'READY', 'PICKED_UP', 'DELIVERED']
const STEP_LABELS: Record<string, string> = {
  PLACED: 'Order Placed', ACCEPTED: 'Preparing', READY: 'Ready', PICKED_UP: 'On the Way', DELIVERED: 'Delivered'
}

const riderIcon = L.divIcon({ className: '', html: '<div style="font-size:28px">🛵</div>' })
const restaurantIcon = L.divIcon({ className: '', html: '<div style="font-size:28px">🍽</div>' })
const homeIcon = L.divIcon({ className: '', html: '<div style="font-size:28px">🏠</div>' })

export default function TrackOrder() {
  const { orderId } = useParams<{ orderId: string }>()
  const { token } = useAuth()
  const [order, setOrder] = useState<any>(null)
  const [riderLocation, setRiderLocation] = useState<{ lat: number; lng: number } | null>(null)
  const [eta, setEta] = useState<any>(null)
  const [connected, setConnected] = useState(false)
  const eventSourceRef = useRef<EventSource | null>(null)

  useEffect(() => {
    if (!orderId || !token) return

    const url = `/api/orders/${orderId}/track?token=${token}`
    const es = new EventSource(url)
    eventSourceRef.current = es

    es.addEventListener('snapshot', (e) => {
      const data = JSON.parse(e.data)
      setOrder(data)
      setRiderLocation(data.rider_location)
      setEta(data.eta)
      setConnected(true)
    })

    es.addEventListener('status_change', (e) => {
      const data = JSON.parse(e.data)
      setOrder((o: any) => o ? { ...o, status: data.status } : o)
    })

    es.addEventListener('location_update', (e) => {
      const data = JSON.parse(e.data)
      setRiderLocation({ lat: data.lat, lng: data.lng })
    })

    es.addEventListener('eta_update', (e) => {
      const data = JSON.parse(e.data)
      setEta(data.eta)
    })

    es.onerror = () => setConnected(false)

    return () => { es.close() }
  }, [orderId, token])

  const stepIndex = order ? STATUS_STEPS.indexOf(order.status) : -1

  const mapCenter: [number, number] = riderLocation
    ? [riderLocation.lat, riderLocation.lng]
    : order?.restaurant ? [order.restaurant.lat || 12.9716, order.restaurant.lng || 77.5946]
    : [12.9716, 77.5946]

  return (
    <div className="min-h-screen bg-bg pt-6 px-4 max-w-3xl mx-auto">
      <Link to="/orders" className="text-muted hover:text-white text-sm flex items-center gap-1 mb-4">← Back to Orders</Link>

      <div className="card mb-4">
        <div className="flex items-center justify-between mb-3">
          <h1 className="font-bold text-lg">Track Your Order</h1>
          <span className={`badge ${connected ? 'bg-success/20 text-success' : 'bg-primary/20 text-primary'}`}>
            {connected ? '● Live' : '○ Connecting'}
          </span>
        </div>

        {/* Map */}
        <div className="h-56 rounded-xl overflow-hidden mb-4">
          <MapContainer center={mapCenter} zoom={14} style={{ height: '100%', width: '100%' }} className="rounded-xl">
            <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            {order?.restaurant?.lat && (
              <Marker position={[order.restaurant.lat, order.restaurant.lng]} icon={restaurantIcon}>
                <Popup>{order.restaurant.name}</Popup>
              </Marker>
            )}
            {order?.delivery && (
              <Marker position={[order.delivery.lat, order.delivery.lng]} icon={homeIcon}>
                <Popup>Delivery location</Popup>
              </Marker>
            )}
            {riderLocation && (
              <Marker position={[riderLocation.lat, riderLocation.lng]} icon={riderIcon}>
                <Popup>Rider</Popup>
              </Marker>
            )}
            {riderLocation && order?.delivery && (
              <Polyline
                positions={[[riderLocation.lat, riderLocation.lng], [order.delivery.lat, order.delivery.lng]]}
                color="#E11D2E" weight={3} dashArray="6,8"
              />
            )}
          </MapContainer>
        </div>

        {/* ETA */}
        {eta?.eta_minutes && (
          <div className="bg-bg rounded-xl p-4 flex items-center gap-4 mb-4">
            <div className="text-3xl font-black text-primary">{Math.round(eta.eta_minutes)}</div>
            <div>
              <p className="text-xs text-muted">Estimated Arrival</p>
              <p className="font-semibold">minutes</p>
            </div>
            {eta.distance_km && <p className="ml-auto text-muted text-sm">{eta.distance_km} km</p>}
          </div>
        )}

        {/* Steps */}
        <div className="flex justify-between items-center relative">
          <div className="absolute left-0 right-0 h-0.5 bg-border top-4 z-0" />
          {STATUS_STEPS.map((step, i) => (
            <div key={step} className="flex flex-col items-center z-10 flex-1">
              <div className={`w-8 h-8 rounded-full border-2 flex items-center justify-center text-xs mb-1 ${
                i <= stepIndex ? 'bg-primary border-primary text-white' : 'bg-bg border-border text-muted'
              }`}>
                {i < stepIndex ? '✓' : i + 1}
              </div>
              <span className="text-xs text-muted text-center">{STEP_LABELS[step]}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Status banner */}
      {order?.status && (
        <div className="bg-primary/10 border border-primary/30 rounded-xl p-4 text-center">
          <p className="font-medium">
            {order.status === 'PICKED_UP' ? '🛵 Your order is out for delivery.' :
             order.status === 'DELIVERED' ? '✅ Your order has been delivered!' :
             order.status === 'CANCELLED' ? '❌ Order cancelled.' :
             `Order is ${STEP_LABELS[order.status] || order.status}.`}
            {eta?.eta_minutes && order.status !== 'DELIVERED' ? ` Estimated arrival: ${Math.round(eta.eta_minutes)} min` : ''}
          </p>
        </div>
      )}

      {/* Support */}
      <div className="mt-4 flex justify-center">
        <Link to="/support" className="btn-secondary text-sm py-2">💬 Contact Support</Link>
      </div>
    </div>
  )
}
