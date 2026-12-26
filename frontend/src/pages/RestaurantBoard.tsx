import { useEffect, useState } from 'react'
import api from '../utils/api'
import Navbar from '../components/Navbar'

const COLS = ['PLACED', 'ACCEPTED', 'READY']

export default function RestaurantBoard() {
  const [orders, setOrders] = useState<any[]>([])
  const [restaurantId, setRestaurantId] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    getMyRestaurant()
  }, [])

  const getMyRestaurant = async () => {
    try {
      const me = await api.get('/auth/me')
      const userId = me.data.id
      const rests = await api.get('/admin/restaurants')
      const mine = rests.data.restaurants?.find((r: any) => r.user_id === userId)
      if (mine) {
        setRestaurantId(mine.id)
        fetchOrders(mine.id)
      }
    } catch {} finally { setLoading(false) }
  }

  const fetchOrders = async (rid?: string) => {
    const id = rid || restaurantId
    if (!id) return
    try {
      const res = await api.get(`/restaurants/${id}/orders`)
      setOrders(res.data.orders || [])
    } catch {}
  }

  const updateStatus = async (orderId: string, status: string) => {
    try {
      await api.post(`/orders/${orderId}/status`, { status })
      fetchOrders()
    } catch (err: any) {
      alert(err.response?.data?.error?.message || 'Failed')
    }
  }

  if (loading) return <div className="min-h-screen bg-bg flex items-center justify-center"><p className="text-muted">Loading...</p></div>

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-6xl mx-auto px-4 pt-24 pb-8">
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-black">Restaurant Board</h1>
          <button onClick={() => fetchOrders()} className="text-sm text-muted hover:text-white">↻ Refresh</button>
        </div>

        <div className="grid md:grid-cols-3 gap-4">
          {COLS.map(col => (
            <div key={col} className="card">
              <h3 className="font-bold mb-3 flex items-center gap-2">
                {col === 'PLACED' ? '🆕' : col === 'ACCEPTED' ? '👨‍🍳' : '✅'} {col}
                <span className="ml-auto badge bg-border text-muted">
                  {orders.filter(o => o.status === col).length}
                </span>
              </h3>
              <div className="space-y-2">
                {orders.filter(o => o.status === col).map(order => (
                  <div key={order.id} className="bg-bg border border-border rounded-xl p-3">
                    <p className="font-mono text-xs text-muted">#{order.id.slice(0, 10)}</p>
                    <p className="font-bold text-sm my-1">₹{(order.total / 100).toFixed(2)}</p>
                    {!order.is_paid && <p className="text-xs text-warning mb-2">⚠ Awaiting payment</p>}
                    <div className="flex gap-1.5">
                      {col === 'PLACED' && (
                        <>
                          <button onClick={() => updateStatus(order.id, 'ACCEPTED')} disabled={!order.is_paid}
                            className={`flex-1 text-xs py-1.5 rounded-lg font-medium transition-colors ${order.is_paid ? 'bg-success/20 text-success hover:bg-success/30' : 'bg-border text-muted cursor-not-allowed'}`}>
                            Accept
                          </button>
                          <button onClick={() => updateStatus(order.id, 'CANCELLED')} className="flex-1 text-xs py-1.5 rounded-lg font-medium bg-primary/10 text-primary hover:bg-primary/20">
                            Cancel
                          </button>
                        </>
                      )}
                      {col === 'ACCEPTED' && (
                        <button onClick={() => updateStatus(order.id, 'READY')} className="w-full text-xs py-1.5 rounded-lg font-medium bg-success/20 text-success hover:bg-success/30">
                          Mark Ready
                        </button>
                      )}
                    </div>
                  </div>
                ))}
                {orders.filter(o => o.status === col).length === 0 && (
                  <p className="text-muted text-xs text-center py-4">No orders</p>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
