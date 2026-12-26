import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import api from '../utils/api'
import Navbar from '../components/Navbar'

export default function Checkout() {
  const { restaurantId } = useParams()
  const navigate = useNavigate()
  const [menu, setMenu] = useState<any[]>([])
  const [cart, setCart] = useState<Record<string, number>>({})
  const [delivery, setDelivery] = useState({ lat: '12.9716', lng: '77.5946' })
  const [loading, setLoading] = useState(false)
  const [restaurant, setRestaurant] = useState<any>(null)

  useEffect(() => {
    if (!restaurantId) return
    api.get(`/restaurants/${restaurantId}`).then(r => setRestaurant(r.data)).catch(() => {})
    api.get(`/restaurants/${restaurantId}/menu`).then(r => setMenu(r.data.items || [])).catch(() => {})
  }, [restaurantId])

  const addItem = (id: string) => setCart(c => ({ ...c, [id]: (c[id] || 0) + 1 }))
  const removeItem = (id: string) => setCart(c => { const n = { ...c }; if (n[id] > 1) n[id]--; else delete n[id]; return n })

  const cartItems = menu.filter(m => cart[m.id])
  const total = cartItems.reduce((sum, item) => sum + item.price * cart[item.id], 0)

  const placeOrder = async () => {
    if (cartItems.length === 0) return alert('Add items to cart')
    setLoading(true)
    try {
      const orderRes = await api.post('/orders', {
        restaurant_id: restaurantId,
        items: cartItems.map(i => ({ name: i.name, qty: cart[i.id], price: i.price })),
        delivery: { lat: parseFloat(delivery.lat), lng: parseFloat(delivery.lng) },
      }, { headers: { 'Idempotency-Key': `checkout-${Date.now()}` } })

      const order = orderRes.data

      // Mock payment
      await api.post('/payments/mock-pay', { order_id: order.id, amount: order.total })

      navigate(`/track/${order.id}`)
    } catch (err: any) {
      alert(err.response?.data?.error?.message || 'Order failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-4xl mx-auto px-4 pt-24 pb-8">
        <h1 className="text-2xl font-black mb-2">{restaurant?.name || 'Restaurant'}</h1>
        <p className="text-muted text-sm mb-6">Select items and place your order</p>

        <div className="grid lg:grid-cols-3 gap-6">
          {/* Menu */}
          <div className="lg:col-span-2 space-y-3">
            {menu.length === 0 && <p className="text-muted">No menu items available</p>}
            {menu.map(item => (
              <div key={item.id} className="card flex items-center gap-4">
                <div className="text-3xl">🍔</div>
                <div className="flex-1">
                  <p className="font-medium">{item.name}</p>
                  {item.description && <p className="text-xs text-muted">{item.description}</p>}
                  <p className="text-primary font-bold mt-1">₹{(item.price / 100).toFixed(2)}</p>
                </div>
                <div className="flex items-center gap-2">
                  {cart[item.id] ? (
                    <>
                      <button onClick={() => removeItem(item.id)} className="w-7 h-7 bg-border rounded-full flex items-center justify-center text-sm">-</button>
                      <span className="font-bold w-4 text-center">{cart[item.id]}</span>
                    </>
                  ) : null}
                  <button onClick={() => addItem(item.id)} className="w-7 h-7 bg-primary rounded-full flex items-center justify-center text-sm">+</button>
                </div>
              </div>
            ))}
          </div>

          {/* Cart */}
          <div className="card h-fit sticky top-24">
            <h3 className="font-bold mb-4">Your Order</h3>
            {cartItems.length === 0 ? (
              <p className="text-muted text-sm text-center py-4">No items added</p>
            ) : (
              <div className="space-y-2 mb-4">
                {cartItems.map(item => (
                  <div key={item.id} className="flex justify-between text-sm">
                    <span>{item.name} × {cart[item.id]}</span>
                    <span className="text-muted">₹{(item.price * cart[item.id] / 100).toFixed(2)}</span>
                  </div>
                ))}
                <div className="border-t border-border pt-2 flex justify-between font-bold">
                  <span>Total</span><span>₹{(total / 100).toFixed(2)}</span>
                </div>
              </div>
            )}
            <div className="mb-4">
              <label className="text-xs text-muted block mb-1">Delivery Latitude</label>
              <input className="input text-sm py-2" value={delivery.lat} onChange={e => setDelivery(d => ({ ...d, lat: e.target.value }))} />
              <label className="text-xs text-muted block mb-1 mt-2">Delivery Longitude</label>
              <input className="input text-sm py-2" value={delivery.lng} onChange={e => setDelivery(d => ({ ...d, lng: e.target.value }))} />
            </div>
            <button onClick={placeOrder} disabled={loading || cartItems.length === 0} className="btn-primary w-full py-3">
              {loading ? 'Placing Order...' : `Place Order · ₹${(total / 100).toFixed(2)}`}
            </button>
            <p className="text-xs text-muted text-center mt-2">Mock payment · No real charges</p>
          </div>
        </div>
      </div>
    </div>
  )
}
