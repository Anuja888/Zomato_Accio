import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'
import api from '../utils/api'
import { useAuth } from '../store/auth'

const NAV = [
  { label: 'Dashboard', icon: '📊', path: '/admin' },
  { label: 'Orders', icon: '📦', path: '/admin?tab=orders' },
  { label: 'Riders', icon: '🛵', path: '/admin?tab=riders' },
  { label: 'Restaurants', icon: '🍽', path: '/admin?tab=restaurants' },
  { label: 'Payments', icon: '💳', path: '/admin?tab=payments' },
  { label: 'Analytics', icon: '📈', path: '/admin?tab=analytics' },
  { label: 'Settings', icon: '⚙️', path: '/admin?tab=settings' },
]

export default function AdminDashboard() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const [stats, setStats] = useState<any>(null)
  const [orders, setOrders] = useState<any[]>([])
  const [riders, setRiders] = useState<any[]>([])
  const [payments, setPayments] = useState<any[]>([])
  const [tab, setTab] = useState('dashboard')
  const [sidebarOpen, setSidebarOpen] = useState(false)

  useEffect(() => {
    fetchStats()
  }, [])

  const fetchStats = async () => {
    try {
      const [statsRes, ordersRes, ridersRes, paymentsRes] = await Promise.all([
        api.get('/admin/stats'),
        api.get('/admin/orders'),
        api.get('/admin/riders'),
        api.get('/admin/payments'),
      ])
      setStats(statsRes.data)
      setOrders(ordersRes.data.orders || [])
      setRiders(ridersRes.data.riders || [])
      setPayments(paymentsRes.data.events || [])
    } catch {}
  }

  const mockTrendData = Array.from({ length: 7 }, (_, i) => ({
    day: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][i],
    orders: Math.floor(Math.random() * 300) + 100,
  }))

  return (
    <div className="min-h-screen flex bg-bg">
      {/* Sidebar */}
      <aside className={`fixed inset-y-0 left-0 z-50 w-56 bg-card border-r border-border flex flex-col lg:static lg:translate-x-0 transition-transform ${sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}>
        <div className="p-5 border-b border-border">
          <Link to="/" className="font-black text-lg">🍅 Tomato <span className="text-primary">Live</span></Link>
          <p className="text-xs text-muted mt-1">Admin Panel</p>
        </div>
        <nav className="flex-1 p-3 space-y-1">
          {NAV.map(n => (
            <button key={n.label} onClick={() => { setTab(n.label.toLowerCase()); setSidebarOpen(false) }}
              className={`w-full text-left px-3 py-2.5 rounded-lg text-sm flex items-center gap-3 transition-colors ${tab === n.label.toLowerCase() ? 'bg-primary/20 text-white font-medium' : 'text-muted hover:text-white hover:bg-white/5'}`}>
              {n.icon} {n.label}
            </button>
          ))}
        </nav>
        <div className="p-3 border-t border-border">
          <button onClick={() => { logout(); navigate('/') }} className="w-full text-left px-3 py-2 rounded-lg text-sm text-muted hover:text-white">
            🚪 Logout
          </button>
        </div>
      </aside>

      {/* Mobile overlay */}
      {sidebarOpen && <div className="fixed inset-0 bg-black/50 z-40 lg:hidden" onClick={() => setSidebarOpen(false)} />}

      {/* Main */}
      <main className="flex-1 overflow-auto">
        <div className="sticky top-0 bg-bg/90 backdrop-blur border-b border-border px-6 py-4 flex items-center justify-between z-10">
          <button className="lg:hidden text-muted" onClick={() => setSidebarOpen(true)}>☰</button>
          <h1 className="font-bold text-lg capitalize">{tab === 'dashboard' ? 'Analytics Dashboard' : tab}</h1>
          <button onClick={fetchStats} className="text-sm text-muted hover:text-white">↻ Refresh</button>
        </div>

        <div className="p-6">
          {tab === 'dashboard' && stats && (
            <>
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
                {[
                  { label: 'Total Orders', value: stats.total_orders?.toLocaleString(), icon: '📦', change: '+12%' },
                  { label: 'Success Rate', value: `${stats.success_rate}%`, icon: '✅', change: '+0.5%' },
                  { label: 'Avg Dispatch', value: `${(stats.avg_dispatch_seconds / 60).toFixed(1)} min`, icon: '⚡', change: '-0.3' },
                  { label: 'Revenue', value: `₹${(stats.total_revenue / 100).toLocaleString()}`, icon: '💰', change: '+18%' },
                ].map(s => (
                  <div key={s.label} className="card">
                    <div className="text-xl mb-2">{s.icon}</div>
                    <div className="font-black text-2xl">{s.value}</div>
                    <div className="text-muted text-xs mt-1">{s.label}</div>
                    <div className="text-success text-xs mt-0.5">{s.change}</div>
                  </div>
                ))}
              </div>

              <div className="grid lg:grid-cols-3 gap-4">
                <div className="lg:col-span-2 card">
                  <h3 className="font-bold mb-4">Orders Trend</h3>
                  <ResponsiveContainer width="100%" height={200}>
                    <AreaChart data={mockTrendData}>
                      <defs>
                        <linearGradient id="cg" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#E11D2E" stopOpacity={0.3} />
                          <stop offset="95%" stopColor="#E11D2E" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <XAxis dataKey="day" stroke="#A8A3AD" tick={{ fill: '#A8A3AD', fontSize: 12 }} />
                      <YAxis stroke="#A8A3AD" tick={{ fill: '#A8A3AD', fontSize: 12 }} />
                      <Tooltip contentStyle={{ background: '#17141A', border: '1px solid #2A252E', borderRadius: 8 }} />
                      <Area type="monotone" dataKey="orders" stroke="#E11D2E" fill="url(#cg)" strokeWidth={2} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>

                <div className="card">
                  <h3 className="font-bold mb-4">Top Areas</h3>
                  {[
                    { area: 'Banjara Hills', pct: 32 },
                    { area: 'Madhapur', pct: 28 },
                    { area: 'Gachibowli', pct: 22 },
                    { area: 'Kondapur', pct: 18 },
                  ].map(a => (
                    <div key={a.area} className="mb-3">
                      <div className="flex justify-between text-sm mb-1">
                        <span>{a.area}</span><span className="text-muted">{a.pct}%</span>
                      </div>
                      <div className="h-1.5 bg-border rounded-full">
                        <div className="h-full bg-primary rounded-full" style={{ width: `${a.pct}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}

          {tab === 'orders' && (
            <div className="card overflow-auto">
              <table className="w-full text-sm">
                <thead><tr className="text-muted border-b border-border">
                  {['Order ID', 'Status', 'Total', 'Customer', 'Placed At'].map(h => <th key={h} className="text-left py-3 px-2 font-medium">{h}</th>)}
                </tr></thead>
                <tbody>
                  {orders.map(o => (
                    <tr key={o.id} className="border-b border-border/50 hover:bg-white/5">
                      <td className="py-3 px-2 font-mono text-xs">{o.id.slice(0, 12)}...</td>
                      <td className="py-3 px-2"><StatusBadge status={o.status} /></td>
                      <td className="py-3 px-2">₹{(o.total / 100).toFixed(2)}</td>
                      <td className="py-3 px-2 text-muted text-xs">{o.customer_id?.slice(0, 8)}...</td>
                      <td className="py-3 px-2 text-muted text-xs">{new Date(o.placed_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {orders.length === 0 && <p className="text-muted text-center py-8">No orders</p>}
            </div>
          )}

          {tab === 'riders' && (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
              {riders.map(r => (
                <div key={r.id} className="card">
                  <div className="flex items-center gap-3 mb-3">
                    <div className="w-10 h-10 bg-primary/20 rounded-full flex items-center justify-center">🛵</div>
                    <div>
                      <p className="font-medium">{r.name}</p>
                      <p className="text-xs text-muted">{r.email}</p>
                    </div>
                    <span className={`ml-auto badge ${r.is_online ? 'bg-success/20 text-success' : 'bg-border text-muted'}`}>
                      {r.is_online ? '● Online' : '○ Offline'}
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-2 text-center text-xs">
                    <div><p className="font-bold">{r.capacity}</p><p className="text-muted">Cap</p></div>
                    <div><p className="font-bold">{r.active_count}</p><p className="text-muted">Active</p></div>
                    <div><p className="font-bold">{r.rating ? r.rating.toFixed(1) : '—'}</p><p className="text-muted">Rating</p></div>
                  </div>
                </div>
              ))}
              {riders.length === 0 && <p className="text-muted col-span-3 text-center py-8">No riders</p>}
            </div>
          )}

          {tab === 'payments' && (
            <div className="card overflow-auto">
              <table className="w-full text-sm">
                <thead><tr className="text-muted border-b border-border">
                  {['Event ID', 'Order ID', 'Amount', 'Flagged', 'Date'].map(h => <th key={h} className="text-left py-3 px-2 font-medium">{h}</th>)}
                </tr></thead>
                <tbody>
                  {payments.map(p => (
                    <tr key={p.id} className="border-b border-border/50">
                      <td className="py-3 px-2 font-mono text-xs">{p.id.slice(0, 16)}...</td>
                      <td className="py-3 px-2 font-mono text-xs">{p.order_id?.slice(0, 12)}...</td>
                      <td className="py-3 px-2">₹{(p.amount / 100).toFixed(2)}</td>
                      <td className="py-3 px-2">{p.flagged_for_refund ? <span className="text-warning">⚠ Refund</span> : <span className="text-success">✓</span>}</td>
                      <td className="py-3 px-2 text-muted text-xs">{new Date(p.created_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {payments.length === 0 && <p className="text-muted text-center py-8">No payments</p>}
            </div>
          )}
        </div>
      </main>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    PLACED: 'bg-warning/20 text-warning',
    ACCEPTED: 'bg-blue-500/20 text-blue-400',
    READY: 'bg-purple-500/20 text-purple-400',
    PICKED_UP: 'bg-primary/20 text-primary',
    DELIVERED: 'bg-success/20 text-success',
    CANCELLED: 'bg-border text-muted',
  }
  return <span className={`badge ${colors[status] || 'bg-border text-muted'}`}>{status}</span>
}
