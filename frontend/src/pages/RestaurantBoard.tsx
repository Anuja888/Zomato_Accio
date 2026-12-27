import { useEffect, useState } from 'react'
import api from '../utils/api'
import Navbar from '../components/Navbar'
import { useAuth } from '../store/auth'

const COLS = [
  { key: 'PLACED',   label: 'New Orders',  icon: '🆕', color: 'border-warning/30' },
  { key: 'ACCEPTED', label: 'Preparing',   icon: '👨‍🍳', color: 'border-blue-500/30' },
  { key: 'READY',    label: 'Ready',       icon: '✅', color: 'border-success/30' },
]

export default function RestaurantBoard() {
  const { user } = useAuth()
  const [restaurantId, setRestaurantId] = useState('')
  const [orders, setOrders] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [acting, setActing] = useState<string | null>(null)

  useEffect(() => { getMyRestaurant() }, [])
  useEffect(() => {
    if (!restaurantId) return
    load()
    const id = setInterval(load, 10000)
    return () => clearInterval(id)
  }, [restaurantId])

  const getMyRestaurant = async () => {
    try {
      const r = await api.get('/admin/restaurants')
      const mine = r.data.restaurants?.find((x: any) => x.user_id === user?.id)
      if (mine) setRestaurantId(mine.id)
    } catch {}
    setLoading(false)
  }

  const load = async () => {
    if (!restaurantId) return
    try {
      const r = await api.get(`/restaurants/${restaurantId}/orders`)
      setOrders(r.data.orders || [])
    } catch {}
  }

  const updateStatus = async (orderId: string, status: string) => {
    setActing(orderId)
    try {
      await api.post(`/orders/${orderId}/status`, { status })
      await load()
    } catch (e: any) { alert(e.response?.data?.error?.message || 'Failed') }
    setActing(null)
  }

  if (loading) return (
    <div className="min-h-screen bg-bg flex items-center justify-center">
      <div className="text-[#A8A3AD]">Loading restaurant…</div>
    </div>
  )

  if (!restaurantId) return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="flex items-center justify-center min-h-screen">
        <div className="card text-center max-w-sm">
          <div className="text-4xl mb-4">🍽</div>
          <p className="font-bold mb-2">No restaurant found</p>
          <p className="text-[#A8A3AD] text-sm">Your account doesn't have a restaurant linked yet.</p>
        </div>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-6xl mx-auto px-4 pt-20 pb-10">
        <div className="flex items-center justify-between mb-6">
          <h1 className="font-black text-2xl">Order Board</h1>
          <div className="flex items-center gap-3">
            <span className="text-xs text-[#A8A3AD]">Auto-refreshes every 10s</span>
            <button onClick={load} className="btn-secondary text-xs py-2 px-3">↻ Refresh</button>
          </div>
        </div>

        <div className="grid md:grid-cols-3 gap-4">
          {COLS.map(col => {
            const colOrders = orders.filter(o => o.status === col.key)
            return (
              <div key={col.key} className={`card border ${col.color}`}>
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <span>{col.icon}</span>
                    <h2 className="font-bold text-sm">{col.label}</h2>
                  </div>
                  {colOrders.length > 0 && (
                    <span className="badge bg-[#2A252E] text-[#A8A3AD] font-mono">{colOrders.length}</span>
                  )}
                </div>

                <div className="space-y-3 min-h-[120px]">
                  {colOrders.length === 0 && (
                    <div className="text-center py-8">
                      <p className="text-[#A8A3AD] text-xs">No orders</p>
                    </div>
                  )}
                  {colOrders.map(order => (
                    <div key={order.id} className="bg-[#0D0A0E] border border-[#2A252E] rounded-xl p-3">
                      <div className="flex items-center justify-between mb-2">
                        <p className="font-mono text-xs text-[#A8A3AD]">#{order.id.slice(0,10)}…</p>
                        {order.is_paid
                          ? <span className="badge bg-success/15 text-success text-[10px]">✓ Paid</span>
                          : <span className="badge bg-warning/15 text-warning text-[10px]">⚠ Unpaid</span>}
                      </div>
                      <p className="font-black text-base mb-2">₹{(order.total/100).toFixed(2)}</p>
                      <p className="text-xs text-[#A8A3AD] mb-3">{new Date(order.placed_at).toLocaleTimeString()}</p>

                      <div className="flex gap-2">
                        {col.key === 'PLACED' && (
                          <>
                            <button
                              onClick={() => updateStatus(order.id, 'ACCEPTED')}
                              disabled={!order.is_paid || acting === order.id}
                              className={`flex-1 text-xs py-1.5 rounded-lg font-semibold transition-colors ${
                                order.is_paid
                                  ? 'bg-success/20 text-success hover:bg-success/30 border border-success/30'
                                  : 'bg-[#2A252E] text-[#A8A3AD] cursor-not-allowed'
                              }`}>
                              {acting === order.id ? '…' : 'Accept'}
                            </button>
                            <button
                              onClick={() => updateStatus(order.id, 'CANCELLED')}
                              disabled={acting === order.id}
                              className="flex-1 text-xs py-1.5 rounded-lg font-semibold border border-primary/30 text-primary hover:bg-primary/10 transition-colors">
                              Cancel
                            </button>
                          </>
                        )}
                        {col.key === 'ACCEPTED' && (
                          <button
                            onClick={() => updateStatus(order.id, 'READY')}
                            disabled={acting === order.id}
                            className="w-full text-xs py-1.5 rounded-lg font-semibold bg-blue-500/20 text-blue-400 hover:bg-blue-500/30 border border-blue-500/30 transition-colors">
                            {acting === order.id ? 'Updating…' : 'Mark Ready'}
                          </button>
                        )}
                        {col.key === 'READY' && (
                          <div className="w-full text-center text-xs text-[#A8A3AD] py-1.5">
                            Waiting for rider pickup
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )
          })}
        </div>

        {/* History */}
        <div className="mt-6 card">
          <h2 className="font-bold mb-4">Recent History</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[#2A252E]">
                  {['Order ID','Status','Total','Paid','Time'].map(h => (
                    <th key={h} className="text-left py-2 px-3 text-xs text-[#A8A3AD] uppercase tracking-wide font-semibold">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {orders.filter(o => ['DELIVERED','CANCELLED','PICKED_UP'].includes(o.status)).slice(0,10).map(o => (
                  <tr key={o.id} className="border-b border-[#2A252E]/50 hover:bg-white/[0.02]">
                    <td className="py-2.5 px-3 font-mono text-xs text-[#A8A3AD]">{o.id.slice(0,13)}…</td>
                    <td className="py-2.5 px-3">
                      <span className={`badge text-[10px] ${
                        o.status === 'DELIVERED' ? 'bg-success/20 text-success' :
                        o.status === 'CANCELLED' ? 'bg-[#2A252E] text-[#A8A3AD]' : 'bg-primary/20 text-primary'
                      }`}>{o.status}</span>
                    </td>
                    <td className="py-2.5 px-3 font-semibold">₹{(o.total/100).toFixed(2)}</td>
                    <td className="py-2.5 px-3">{o.is_paid ? '✓' : '✗'}</td>
                    <td className="py-2.5 px-3 text-xs text-[#A8A3AD]">{new Date(o.placed_at).toLocaleTimeString()}</td>
                  </tr>
                ))}
                {orders.filter(o=>['DELIVERED','CANCELLED','PICKED_UP'].includes(o.status)).length === 0 && (
                  <tr><td colSpan={5} className="text-center py-8 text-[#A8A3AD] text-xs">No completed orders yet</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}
