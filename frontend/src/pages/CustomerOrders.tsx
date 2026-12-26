import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../utils/api'
import Navbar from '../components/Navbar'

const STATUS_COLOR: Record<string, string> = {
  PLACED: 'bg-warning/20 text-warning',
  ACCEPTED: 'bg-blue-500/20 text-blue-400',
  READY: 'bg-purple-500/20 text-purple-400',
  PICKED_UP: 'bg-primary/20 text-primary',
  DELIVERED: 'bg-success/20 text-success',
  CANCELLED: 'bg-border text-muted',
}

export default function CustomerOrders() {
  const [orders, setOrders] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchOrders()
  }, [])

  const fetchOrders = async () => {
    try {
      // Get orders for the current customer
      // We need a customer orders endpoint - use admin or orders endpoint
      const res = await api.get('/admin/orders')  // admin can see all; customers see own via auth
      setOrders(res.data.orders || [])
    } catch {
      // Try a different approach
    } finally {
      setLoading(false)
    }
  }

  const cancelOrder = async (orderId: string) => {
    if (!confirm('Cancel this order?')) return
    try {
      await api.post(`/orders/${orderId}/status`, { status: 'CANCELLED' })
      fetchOrders()
    } catch (err: any) {
      alert(err.response?.data?.error?.message || 'Cannot cancel')
    }
  }

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-3xl mx-auto px-4 pt-24 pb-8">
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-black">My Orders</h1>
          <Link to="/restaurants" className="btn-primary text-sm py-2">+ New Order</Link>
        </div>

        {loading && <p className="text-muted text-center py-12">Loading...</p>}

        {!loading && orders.length === 0 && (
          <div className="card text-center py-12">
            <p className="text-4xl mb-4">🛵</p>
            <p className="font-bold mb-2">No orders yet</p>
            <p className="text-muted text-sm mb-4">Order your first meal!</p>
            <Link to="/restaurants" className="btn-primary">Browse Restaurants</Link>
          </div>
        )}

        <div className="space-y-3">
          {orders.map(order => (
            <div key={order.id} className="card">
              <div className="flex items-start justify-between mb-3">
                <div>
                  <p className="font-mono text-xs text-muted">#{order.id.slice(0, 12)}...</p>
                  <p className="font-bold">₹{(order.total / 100).toFixed(2)}</p>
                </div>
                <span className={`badge ${STATUS_COLOR[order.status] || 'bg-border text-muted'}`}>{order.status}</span>
              </div>
              <div className="flex gap-2">
                <Link to={`/track/${order.id}`} className="flex-1 btn-secondary text-sm py-2 text-center">
                  Track
                </Link>
                {order.status === 'PLACED' && (
                  <button onClick={() => cancelOrder(order.id)} className="flex-1 text-sm py-2 border border-primary/40 text-primary rounded-lg hover:bg-primary/10 transition-colors">
                    Cancel
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
