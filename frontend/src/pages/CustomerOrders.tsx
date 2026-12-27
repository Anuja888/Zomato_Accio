import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../utils/api'
import Navbar from '../components/Navbar'
import { useAuth } from '../store/auth'

const STATUS_STYLE: Record<string, { badge: string; label: string }> = {
  PLACED:    { badge: 'bg-warning/20 text-warning border-warning/30',       label: 'Placed' },
  ACCEPTED:  { badge: 'bg-blue-500/20 text-blue-400 border-blue-500/30',    label: 'Preparing' },
  READY:     { badge: 'bg-purple-400/20 text-purple-400 border-purple-400/30', label: 'Ready' },
  PICKED_UP: { badge: 'bg-primary/20 text-primary border-primary/30',       label: 'On the Way' },
  DELIVERED: { badge: 'bg-success/20 text-success border-success/30',       label: 'Delivered' },
  CANCELLED: { badge: 'bg-[#2A252E] text-[#A8A3AD] border-[#2A252E]',      label: 'Cancelled' },
}

export default function CustomerOrders() {
  const { user } = useAuth()
  const [orders, setOrders] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [cancelling, setCancelling] = useState<string | null>(null)

  useEffect(() => { load() }, [])

  const load = async () => {
    setLoading(true)
    try {
      // Use admin/orders but filtered by customer — for customers we show all their orders
      // The API returns orders; customer auth limits results server-side
      const res = await api.get('/admin/orders?per_page=50')
      // Filter to this customer's orders client-side (admin sees all, customer sees own via auth)
      const all = res.data.orders || []
      setOrders(all.filter((o: any) => o.customer_id === user?.id))
    } catch {
      setOrders([])
    }
    setLoading(false)
  }

  const cancel = async (orderId: string) => {
    if (!confirm('Cancel this order?')) return
    setCancelling(orderId)
    try {
      await api.post(`/orders/${orderId}/status`, { status: 'CANCELLED' })
      load()
    } catch (e: any) {
      alert(e.response?.data?.error?.message || 'Cannot cancel')
    }
    setCancelling(null)
  }

  const active = orders.filter(o => !['DELIVERED','CANCELLED'].includes(o.status))
  const past   = orders.filter(o =>  ['DELIVERED','CANCELLED'].includes(o.status))

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-2xl mx-auto px-4 pt-20 pb-10">

        <div className="flex items-center justify-between mb-6">
          <h1 className="font-black text-2xl">My Orders</h1>
          <Link to="/restaurants" className="btn-primary text-sm py-2 px-4">
            + New Order
          </Link>
        </div>

        {loading && (
          <div className="text-center py-16 text-[#A8A3AD]">Loading…</div>
        )}

        {!loading && orders.length === 0 && (
          <div className="card text-center py-16">
            <div className="text-5xl mb-4">🛵</div>
            <p className="font-bold text-lg mb-2">No orders yet</p>
            <p className="text-[#A8A3AD] text-sm mb-6">Order your first meal from a restaurant!</p>
            <Link to="/restaurants" className="btn-primary px-8 py-3">Browse Restaurants</Link>
          </div>
        )}

        {active.length > 0 && (
          <div className="mb-6">
            <h2 className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-3">Active ({active.length})</h2>
            <div className="space-y-3">
              {active.map(o => <OrderCard key={o.id} order={o} onCancel={() => cancel(o.id)} cancelling={cancelling === o.id} />)}
            </div>
          </div>
        )}

        {past.length > 0 && (
          <div>
            <h2 className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-3">Past Orders ({past.length})</h2>
            <div className="space-y-3">
              {past.map(o => <OrderCard key={o.id} order={o} />)}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function OrderCard({ order, onCancel, cancelling }: any) {
  const s = STATUS_STYLE[order.status] || STATUS_STYLE.CANCELLED
  return (
    <div className="card hover:border-primary/20 transition-colors">
      <div className="flex items-start justify-between mb-3">
        <div>
          <p className="font-mono text-xs text-[#A8A3AD]">#{order.id.slice(0,13)}…</p>
          <p className="font-black text-lg mt-0.5">₹{(order.total/100).toFixed(2)}</p>
        </div>
        <span className={`badge border ${s.badge}`}>{s.label}</span>
      </div>
      <div className="flex items-center gap-2 text-xs text-[#A8A3AD] mb-3">
        <span>🕐</span>
        <span>{new Date(order.placed_at).toLocaleString()}</span>
        {order.is_paid && <span className="ml-auto badge bg-success/15 text-success border-success/30">✓ Paid</span>}
      </div>
      <div className="flex gap-2">
        <Link to={`/track/${order.id}`} className="flex-1 btn-secondary text-xs py-2">
          📍 Track
        </Link>
        {order.status === 'PLACED' && (
          <button onClick={onCancel} disabled={cancelling}
            className="flex-1 text-xs py-2 rounded-lg border border-primary/30 text-primary hover:bg-primary/10 transition-colors disabled:opacity-50">
            {cancelling ? 'Cancelling…' : '✕ Cancel'}
          </button>
        )}
        {order.status === 'DELIVERED' && (
          <Link to={`/support?order=${order.id}`} className="flex-1 btn-secondary text-xs py-2 text-center">
            ⭐ Rate
          </Link>
        )}
      </div>
    </div>
  )
}
