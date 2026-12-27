import { useEffect, useState } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import api from '../utils/api'
import Navbar from '../components/Navbar'

export default function Checkout() {
  const { restaurantId } = useParams()
  const navigate = useNavigate()
  const [restaurant, setRestaurant] = useState<any>(null)
  const [menu, setMenu] = useState<any[]>([])
  const [cart, setCart] = useState<Record<string, number>>({})
  const [delivery, setDelivery] = useState({ lat: '12.9716', lng: '77.5946' })
  const [loading, setLoading] = useState(false)
  const [step, setStep] = useState<'menu'|'checkout'|'done'>('menu')

  useEffect(() => {
    if (!restaurantId) return
    api.get(`/restaurants/${restaurantId}`).then(r => setRestaurant(r.data)).catch(() => {})
    api.get(`/restaurants/${restaurantId}/menu`).then(r => setMenu(r.data.items || [])).catch(() => {})
  }, [restaurantId])

  const add = (id: string) => setCart(c => ({ ...c, [id]: (c[id] || 0) + 1 }))
  const remove = (id: string) => setCart(c => { const n = { ...c }; if (n[id] > 1) n[id]--; else delete n[id]; return n })

  const cartItems = menu.filter(m => cart[m.id])
  const total = cartItems.reduce((s, m) => s + m.price * cart[m.id], 0)
  const count = Object.values(cart).reduce((s, v) => s + v, 0)

  const placeOrder = async () => {
    if (!cartItems.length) return
    setLoading(true)
    try {
      const orderRes = await api.post('/orders', {
        restaurant_id: restaurantId,
        items: cartItems.map(i => ({ name: i.name, qty: cart[i.id], price: i.price })),
        delivery: { lat: parseFloat(delivery.lat), lng: parseFloat(delivery.lng) },
      }, { headers: { 'Idempotency-Key': `checkout-${restaurantId}-${Date.now()}` } })
      const order = orderRes.data
      // Mock payment
      await api.post('/payments/mock-pay', { order_id: order.id, amount: order.total })
      navigate(`/track/${order.id}`)
    } catch (e: any) {
      alert(e.response?.data?.error?.message || 'Order failed. Please try again.')
    }
    setLoading(false)
  }

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-4xl mx-auto px-4 pt-20 pb-10">

        {/* Header */}
        <div className="flex items-center gap-3 mb-6">
          <Link to="/restaurants" className="text-[#A8A3AD] hover:text-white transition-colors text-sm">← Back</Link>
          <div className="w-10 h-10 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-xl">🍽</div>
          <div>
            <h1 className="font-black text-xl">{restaurant?.name || 'Restaurant'}</h1>
            {restaurant?.address && <p className="text-xs text-[#A8A3AD]">{restaurant.address}</p>}
          </div>
        </div>

        <div className="grid lg:grid-cols-3 gap-5">
          {/* Menu */}
          <div className="lg:col-span-2 space-y-3">
            {menu.length === 0 && (
              <div className="card text-center py-10">
                <p className="text-[#A8A3AD]">No menu items available yet</p>
              </div>
            )}
            {menu.map(item => (
              <div key={item.id} className="card flex items-center gap-4 hover:border-primary/20 transition-colors">
                <div className="w-14 h-14 rounded-xl bg-gradient-to-br from-primary/10 to-warning/5 border border-[#2A252E] flex items-center justify-center text-2xl flex-shrink-0">
                  🍔
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-semibold text-sm">{item.name}</p>
                  {item.description && <p className="text-xs text-[#A8A3AD] mt-0.5 truncate">{item.description}</p>}
                  <p className="text-primary font-bold mt-1 text-sm">₹{(item.price/100).toFixed(2)}</p>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  {cart[item.id] ? (
                    <>
                      <button onClick={() => remove(item.id)}
                        className="w-7 h-7 rounded-full bg-[#2A252E] hover:bg-primary/20 flex items-center justify-center text-sm font-bold transition-colors">
                        −
                      </button>
                      <span className="font-black w-5 text-center text-sm">{cart[item.id]}</span>
                    </>
                  ) : null}
                  <button onClick={() => add(item.id)}
                    className="w-7 h-7 rounded-full bg-primary hover:bg-red-700 flex items-center justify-center text-sm font-bold transition-colors">
                    +
                  </button>
                </div>
              </div>
            ))}
          </div>

          {/* Cart */}
          <div className="card h-fit sticky top-20">
            <h2 className="font-bold mb-4 flex items-center justify-between">
              Your Order
              {count > 0 && <span className="badge bg-primary/20 text-primary">{count}</span>}
            </h2>

            {cartItems.length === 0 ? (
              <div className="text-center py-8">
                <p className="text-3xl mb-2">🛒</p>
                <p className="text-[#A8A3AD] text-xs">Add items from the menu</p>
              </div>
            ) : (
              <div className="space-y-2 mb-4">
                {cartItems.map(item => (
                  <div key={item.id} className="flex justify-between text-sm">
                    <span className="text-[#A8A3AD]">{item.name} × {cart[item.id]}</span>
                    <span className="font-semibold">₹{(item.price * cart[item.id] / 100).toFixed(2)}</span>
                  </div>
                ))}
                <div className="border-t border-[#2A252E] pt-2 flex justify-between font-black">
                  <span>Total</span>
                  <span className="text-primary">₹{(total/100).toFixed(2)}</span>
                </div>
              </div>
            )}

            <div className="space-y-3 mt-4">
              <div>
                <label className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-1 block">Delivery Lat</label>
                <input className="input text-xs py-2" value={delivery.lat} onChange={e => setDelivery(d => ({...d, lat: e.target.value}))} />
              </div>
              <div>
                <label className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-1 block">Delivery Lng</label>
                <input className="input text-xs py-2" value={delivery.lng} onChange={e => setDelivery(d => ({...d, lng: e.target.value}))} />
              </div>
            </div>

            <button
              onClick={placeOrder}
              disabled={loading || cartItems.length === 0}
              className="btn-primary w-full py-3 mt-4 disabled:opacity-50 shadow-red-glow-sm">
              {loading ? 'Placing Order…' : `Place Order · ₹${(total/100).toFixed(2)}`}
            </button>
            <p className="text-xs text-[#A8A3AD] text-center mt-2">Mock payment · No real charges</p>
          </div>
        </div>
      </div>
    </div>
  )
}
