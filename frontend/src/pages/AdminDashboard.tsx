import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'
import api from '../utils/api'
import { useAuth } from '../store/auth'

const NAV = [
  { id: 'dashboard',   icon: '📊', label: 'Dashboard' },
  { id: 'orders',      icon: '📦', label: 'Orders' },
  { id: 'riders',      icon: '🛵', label: 'Riders' },
  { id: 'restaurants', icon: '🍽', label: 'Restaurants' },
  { id: 'payments',    icon: '💳', label: 'Payments' },
  { id: 'analytics',   icon: '📈', label: 'Analytics' },
  { id: 'settings',    icon: '⚙️',  label: 'Settings' },
]

const STATUS_COLORS: Record<string, string> = {
  PLACED:    'bg-warning/20 text-warning',
  ACCEPTED:  'bg-blue-500/20 text-blue-400',
  READY:     'bg-purple-400/20 text-purple-400',
  PICKED_UP: 'bg-primary/20 text-primary',
  DELIVERED: 'bg-success/20 text-success',
  CANCELLED: 'bg-[#2A252E] text-[#A8A3AD]',
}

export default function AdminDashboard() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const [tab, setTab] = useState('dashboard')
  const [drawer, setDrawer] = useState(false)
  const [stats, setStats] = useState<any>(null)
  const [orders, setOrders] = useState<any[]>([])
  const [riders, setRiders] = useState<any[]>([])
  const [restaurants, setRestaurants] = useState<any[]>([])
  const [payments, setPayments] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => { load() }, [])

  const load = async () => {
    setLoading(true)
    try {
      const [s, o, r, rest, p] = await Promise.all([
        api.get('/admin/stats'),
        api.get('/admin/orders?per_page=50'),
        api.get('/admin/riders'),
        api.get('/admin/restaurants'),
        api.get('/admin/payments?per_page=50'),
      ])
      setStats(s.data)
      setOrders(o.data.orders || [])
      setRiders(r.data.riders || [])
      setRestaurants(rest.data.restaurants || [])
      setPayments(p.data.events || [])
    } catch {}
    setLoading(false)
  }

  // Trend: use real data from stats API (IST timezone, no invented numbers)
  const trendData = stats?.trend?.length > 0
    ? stats.trend.map((t: any) => ({
        day: new Date(t.date + 'T00:00:00+05:30').toLocaleDateString('en-IN', { weekday: 'short', timeZone: 'Asia/Kolkata' }),
        orders: t.orders,
      }))
    : [{ day: 'No data', orders: 0 }]

  // Top areas: from stats API, computed from real delivery coordinates
  const topAreas = stats?.top_areas || []

  return (
    <div className="flex h-screen bg-bg overflow-hidden">

      {/* Sidebar */}
      <aside className={`fixed lg:static inset-y-0 left-0 z-50 w-56 flex flex-col bg-card border-r border-[#2A252E] transition-transform duration-300 ${drawer ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}>
        <div className="p-5 border-b border-[#2A252E] flex-shrink-0">
          <Link to="/" className="flex items-center gap-2">
            <span className="text-xl">🍅</span>
            <span className="font-black text-base">Tomato <span className="text-primary">Live</span></span>
          </Link>
          <p className="text-xs text-[#A8A3AD] mt-1">Admin Panel</p>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-0.5">
          {NAV.map(n => (
            <button key={n.id}
              onClick={() => { setTab(n.id); setDrawer(false) }}
              className={`sidebar-link ${tab === n.id ? 'active' : ''}`}>
              <span className="text-base">{n.icon}</span>
              <span>{n.label}</span>
              {n.id === 'orders' && orders.length > 0 && (
                <span className="ml-auto badge bg-primary/20 text-primary text-[10px]">{orders.length}</span>
              )}
            </button>
          ))}
        </nav>

        <div className="p-3 border-t border-[#2A252E] flex-shrink-0">
          <button onClick={() => { logout(); navigate('/') }}
            className="sidebar-link w-full text-[#A8A3AD] hover:text-primary">
            <span>🚪</span> <span>Logout</span>
          </button>
        </div>
      </aside>

      {/* Overlay */}
      {drawer && <div className="fixed inset-0 bg-black/60 z-40 lg:hidden" onClick={() => setDrawer(false)} />}

      {/* Main */}
      <div className="flex-1 flex flex-col overflow-hidden">

        {/* Topbar */}
        <header className="flex-shrink-0 h-14 bg-bg border-b border-[#2A252E] flex items-center px-5 gap-4">
          <button className="lg:hidden p-1.5 rounded-lg border border-[#2A252E] text-[#A8A3AD]" onClick={() => setDrawer(true)}>
            ☰
          </button>
          <span className="font-semibold text-sm capitalize text-[#A8A3AD]">
            Admin <span className="text-white mx-1">›</span> {NAV.find(n=>n.id===tab)?.label}
          </span>
          <div className="ml-auto flex items-center gap-3">
            <select className="text-xs bg-card border border-[#2A252E] rounded-lg px-3 py-1.5 text-[#A8A3AD]">
              <option>Last 7 Days</option>
              <option>Last 30 Days</option>
            </select>
            <button onClick={load} className="text-xs text-[#A8A3AD] hover:text-white border border-[#2A252E] rounded-lg px-3 py-1.5 transition-colors">
              ↻ Refresh
            </button>
          </div>
        </header>

        {/* Content */}
        <main className="flex-1 overflow-y-auto p-5">
          {loading && (
            <div className="flex items-center justify-center h-64">
              <div className="text-[#A8A3AD] text-sm">Loading…</div>
            </div>
          )}

          {/* ── Dashboard ── */}
          {!loading && tab === 'dashboard' && (
            <div className="space-y-5">
              {/* KPI cards */}
              <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
                {[
                  { label: 'Total Orders',  value: stats?.total_orders?.toLocaleString() ?? '—', icon: '📦', change: '', up: true },
                  { label: 'Success Rate',  value: stats ? `${stats.success_rate}%` : '—',  icon: '✅', change: '', up: true },
                  { label: 'Avg Dispatch',  value: stats ? `${stats.avg_dispatch_seconds.toFixed(1)}s` : '—', icon: '⚡', change: '', up: true },
                  { label: 'Revenue',       value: stats ? `₹${(stats.total_revenue/100).toLocaleString()}` : '—', icon: '💰', change: '', up: true },
                ].map(k => (
                  <div key={k.label} className="card">
                    <div className="flex items-start justify-between mb-3">
                      <span className="text-2xl">{k.icon}</span>
                      <span className={`badge ${k.up ? 'bg-success/15 text-success' : 'bg-primary/15 text-primary'} text-[10px]`}>
                        {k.change}
                      </span>
                    </div>
                    <p className="text-2xl font-black">{k.value}</p>
                    <p className="text-xs text-[#A8A3AD] mt-1">{k.label}</p>
                  </div>
                ))}
              </div>

              {/* Chart + Top Areas */}
              <div className="grid xl:grid-cols-3 gap-4">
                <div className="card xl:col-span-2">
                  <h3 className="font-bold text-sm mb-4">Orders Trend</h3>
                  <ResponsiveContainer width="100%" height={200}>
                    <AreaChart data={trendData} margin={{ top: 0, right: 0, bottom: 0, left: -20 }}>
                      <defs>
                        <linearGradient id="grd" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%"  stopColor="#E11D2E" stopOpacity={0.3} />
                          <stop offset="95%" stopColor="#E11D2E" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid stroke="#2A252E" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="day" stroke="#2A252E" tick={{ fill: '#A8A3AD', fontSize: 11 }} />
                      <YAxis stroke="#2A252E" tick={{ fill: '#A8A3AD', fontSize: 11 }} />
                      <Tooltip
                        contentStyle={{ background: '#17141A', border: '1px solid #2A252E', borderRadius: 10, fontSize: 12 }}
                        labelStyle={{ color: '#fff' }}
                        itemStyle={{ color: '#E11D2E' }}
                      />
                      <Area type="monotone" dataKey="orders" stroke="#E11D2E" strokeWidth={2} fill="url(#grd)" />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>

                <div className="card">
                  <h3 className="font-bold text-sm mb-4">Top Areas</h3>
                  <div className="space-y-3">
                    {topAreas.length === 0 && (
                      <p className="text-xs text-[#A8A3AD] text-center py-4">No order data yet</p>
                    )}
                    {topAreas.map((a: any) => (
                      <div key={a.zone}>
                        <div className="flex justify-between text-sm mb-1.5">
                          <span className="text-[#A8A3AD]">{a.zone}</span>
                          <span className="font-semibold text-white">{a.pct}%</span>
                        </div>
                        <div className="h-1.5 bg-[#2A252E] rounded-full overflow-hidden">
                          <div
                            className="h-full bg-primary rounded-full transition-all duration-700"
                            style={{ width: `${a.pct}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Quick stats row */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                {[
                  { label: 'Online Riders',  value: riders.filter(r=>r.is_online).length, sub: `of ${riders.length} total` },
                  { label: 'Active Orders',  value: orders.filter(o=>!['DELIVERED','CANCELLED'].includes(o.status)).length, sub: 'in progress' },
                  { label: 'Restaurants',    value: restaurants.length, sub: 'registered' },
                  { label: 'Avg Rating',     value: riders.length ? (riders.reduce((s,r)=>s+(r.rating||0),0)/riders.length).toFixed(1) : '—', sub: 'rider avg' },
                ].map(s => (
                  <div key={s.label} className="card py-4">
                    <p className="text-xl font-black text-primary">{s.value}</p>
                    <p className="text-sm font-semibold mt-0.5">{s.label}</p>
                    <p className="text-xs text-[#A8A3AD]">{s.sub}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* ── Orders ── */}
          {!loading && tab === 'orders' && (
            <div className="card overflow-hidden p-0">
              <div className="p-4 border-b border-[#2A252E] flex items-center justify-between">
                <h2 className="font-bold">All Orders <span className="text-[#A8A3AD] font-normal text-sm">({orders.length})</span></h2>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-[#2A252E]">
                      {['Order ID','Status','Total','Customer','Restaurant','Placed At','Dispatch'].map(h => (
                        <th key={h} className="text-left py-3 px-4 text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide whitespace-nowrap">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {orders.map(o => (
                      <tr key={o.id} className="border-b border-[#2A252E]/50 hover:bg-white/[0.02] transition-colors">
                        <td className="py-3 px-4 font-mono text-xs text-[#A8A3AD]">{o.id.slice(0,13)}…</td>
                        <td className="py-3 px-4"><span className={`badge ${STATUS_COLORS[o.status]||'bg-[#2A252E] text-[#A8A3AD]'}`}>{o.status}</span></td>
                        <td className="py-3 px-4 font-semibold">₹{(o.total/100).toFixed(2)}</td>
                        <td className="py-3 px-4 text-xs">{(o as any).customer_name || o.customer_id?.slice(0,8)}</td>
                        <td className="py-3 px-4 text-xs">{(o as any).restaurant_name || o.restaurant_id?.slice(0,8)}</td>
                        <td className="py-3 px-4 text-xs text-[#A8A3AD] whitespace-nowrap">{new Date(o.placed_at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})}</td>
                        <td className="py-3 px-4 text-xs text-[#A8A3AD]">{(o as any).dispatch_seconds != null ? `${(o as any).dispatch_seconds}s` : '—'}</td>
                      </tr>
                    ))}
                    {orders.length === 0 && (
                      <tr><td colSpan={7} className="text-center py-16 text-[#A8A3AD]">No orders yet</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* ── Riders ── */}
          {!loading && tab === 'riders' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-bold">Riders <span className="text-[#A8A3AD] font-normal text-sm">({riders.length})</span></h2>
                <span className="badge bg-success/20 text-success">
                  {riders.filter(r=>r.is_online).length} online
                </span>
              </div>
              <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
                {riders.map(r => (
                  <div key={r.id} className="card hover:border-primary/30 transition-colors">
                    <div className="flex items-center gap-3 mb-3">
                      <div className="w-11 h-11 rounded-full bg-gradient-to-br from-primary/30 to-primary/5 border border-primary/20 flex items-center justify-center text-xl">🛵</div>
                      <div className="flex-1 min-w-0">
                        <p className="font-semibold text-sm truncate">{r.name}</p>
                        <p className="text-xs text-[#A8A3AD] truncate">{r.email}</p>
                      </div>
                      <span className={`badge ${r.is_online ? 'bg-success/15 text-success border border-success/30' : 'bg-[#2A252E] text-[#A8A3AD]'} flex-shrink-0`}>
                        <span className={`w-1.5 h-1.5 rounded-full ${r.is_online ? 'bg-success pulse-dot' : 'bg-[#A8A3AD]'}`} />
                        {r.is_online ? 'Online' : 'Offline'}
                      </span>
                    </div>
                    <div className="grid grid-cols-4 gap-2 text-center">
                      {[
                        { label: 'Cap', val: r.capacity },
                        { label: 'Active', val: r.active_count },
                        { label: 'Reserved', val: r.reserved_count },
                        { label: 'Rating', val: r.rating ? r.rating.toFixed(1) : '—' },
                      ].map(s => (
                        <div key={s.label} className="bg-[#0D0A0E] rounded-lg py-2">
                          <p className="text-sm font-bold text-white">{s.val}</p>
                          <p className="text-[10px] text-[#A8A3AD]">{s.label}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
                {riders.length === 0 && <p className="col-span-3 text-center text-[#A8A3AD] py-16">No riders registered</p>}
              </div>
            </div>
          )}

          {/* ── Restaurants ── */}
          {!loading && tab === 'restaurants' && (
            <div className="space-y-4">
              <h2 className="font-bold">Restaurants <span className="text-[#A8A3AD] font-normal text-sm">({restaurants.length})</span></h2>
              <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
                {restaurants.map(r => (
                  <div key={r.id} className="card hover:border-primary/30 transition-colors">
                    <div className="flex items-center gap-3 mb-2">
                      <div className="w-11 h-11 rounded-full bg-warning/15 border border-warning/30 flex items-center justify-center text-xl">🍽</div>
                      <div className="flex-1 min-w-0">
                        <p className="font-semibold text-sm truncate">{r.name}</p>
                        <p className="text-xs text-[#A8A3AD] truncate">{r.email}</p>
                      </div>
                      <span className={`badge ${r.is_active ? 'bg-success/15 text-success' : 'bg-[#2A252E] text-[#A8A3AD]'}`}>
                        {r.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </div>
                    {r.lat && <p className="text-xs text-[#A8A3AD]">📍 {r.lat.toFixed(4)}, {r.lng.toFixed(4)}</p>}
                  </div>
                ))}
                {restaurants.length === 0 && <p className="col-span-3 text-center text-[#A8A3AD] py-16">No restaurants registered</p>}
              </div>
            </div>
          )}

          {/* ── Payments ── */}
          {!loading && tab === 'payments' && (
            <div className="card overflow-hidden p-0">
              <div className="p-4 border-b border-[#2A252E]">
                <h2 className="font-bold">Payment Events <span className="text-[#A8A3AD] font-normal text-sm">({payments.length})</span></h2>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-[#2A252E]">
                      {['Event ID','Order ID','Amount','Status','Date'].map(h => (
                        <th key={h} className="text-left py-3 px-4 text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide whitespace-nowrap">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {payments.map(p => (
                      <tr key={p.id} className="border-b border-[#2A252E]/50 hover:bg-white/[0.02] transition-colors">
                        <td className="py-3 px-4 font-mono text-xs text-[#A8A3AD]">{p.id.slice(0,16)}…</td>
                        <td className="py-3 px-4 font-mono text-xs text-[#A8A3AD]">{p.order_id?.slice(0,13)}…</td>
                        <td className="py-3 px-4 font-semibold">₹{(p.amount/100).toFixed(2)}</td>
                        <td className="py-3 px-4">
                          {p.flagged_for_refund
                            ? <span className="badge bg-warning/20 text-warning">⚠ Refund</span>
                            : <span className="badge bg-success/20 text-success">✓ OK</span>}
                        </td>
                        <td className="py-3 px-4 text-xs text-[#A8A3AD] whitespace-nowrap">{new Date(p.created_at).toLocaleString()}</td>
                      </tr>
                    ))}
                    {payments.length === 0 && (
                      <tr><td colSpan={5} className="text-center py-16 text-[#A8A3AD]">No payment events yet</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* ── Analytics ── */}
          {!loading && tab === 'analytics' && (
            <div className="space-y-4">
              <h2 className="font-bold">Analytics</h2>
              <div className="grid md:grid-cols-2 gap-4">
                {[
                  { label: 'Avg Dispatch Time', value: stats ? `${(stats.avg_dispatch_seconds/60).toFixed(1)} min` : '—', desc: 'From READY to rider assigned' },
                  { label: 'Delivery Success Rate', value: stats ? `${stats.success_rate}%` : '—', desc: 'Orders reaching DELIVERED' },
                  { label: 'Total Revenue', value: stats ? `₹${(stats.total_revenue/100).toLocaleString()}` : '—', desc: `Last ${stats?.period_days||7} days` },
                  { label: 'Avg Orders/Day', value: stats ? Math.round(stats.total_orders/(stats.period_days||7)) : '—', desc: `${stats?.total_orders||0} total orders` },
                ].map(s => (
                  <div key={s.label} className="card">
                    <p className="text-xs text-[#A8A3AD] font-medium uppercase tracking-wide mb-1">{s.label}</p>
                    <p className="text-3xl font-black text-primary">{s.value}</p>
                    <p className="text-xs text-[#A8A3AD] mt-1">{s.desc}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* ── Settings ── */}
          {!loading && tab === 'settings' && (
            <div className="max-w-lg space-y-4">
              <h2 className="font-bold">System Settings</h2>
              <SettingsForm />
            </div>
          )}
        </main>
      </div>
    </div>
  )
}

function SettingsForm() {
  const [radius, setRadius] = useState('5')
  const [timeout, setTimeout_] = useState('30')
  const [saved, setSaved] = useState(false)

  const save = async () => {
    try {
      await api.put('/admin/settings', {
        dispatch_radius_km: parseFloat(radius),
        offer_timeout_seconds: parseInt(timeout),
      })
      setSaved(true)
      setTimeout(() => setSaved(false), 2000)
    } catch {}
  }

  return (
    <div className="card space-y-4">
      <div>
        <label className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-2 block">Dispatch Radius (km)</label>
        <input className="input" value={radius} onChange={e => setRadius(e.target.value)} type="number" step="0.5" />
        <p className="text-xs text-[#A8A3AD] mt-1">Maximum distance to search for available riders.</p>
      </div>
      <div>
        <label className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-2 block">Offer Timeout (seconds)</label>
        <input className="input" value={timeout} onChange={e => setTimeout_(e.target.value)} type="number" step="5" />
        <p className="text-xs text-[#A8A3AD] mt-1">Time a rider has to accept before the offer moves on.</p>
      </div>
      <button onClick={save} className={`btn-primary w-full ${saved ? 'bg-success hover:bg-success' : ''}`}>
        {saved ? '✓ Saved' : 'Save Settings'}
      </button>
    </div>
  )
}
