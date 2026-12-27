import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../utils/api'
import Navbar from '../components/Navbar'

const FOOD_ICONS = ['🍔', '🍕', '🌮', '🍜', '🍱', '🥗', '🍗', '🌯']

export default function Restaurants() {
  const [restaurants, setRestaurants] = useState<any[]>([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const t = setTimeout(load, 300)
    return () => clearTimeout(t)
  }, [search])

  const load = async () => {
    setLoading(true)
    try {
      const res = await api.get('/restaurants', { params: search ? { search } : {} })
      setRestaurants(res.data.restaurants || [])
    } catch {}
    setLoading(false)
  }

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-5xl mx-auto px-4 pt-20 pb-10">

        <div className="mb-7">
          <h1 className="font-black text-3xl mb-1">Restaurants</h1>
          <p className="text-[#A8A3AD] text-sm">Order from the best restaurants near you</p>
        </div>

        <div className="relative mb-6">
          <span className="absolute left-3.5 top-1/2 -translate-y-1/2 text-[#A8A3AD] text-sm">🔍</span>
          <input
            className="input pl-9"
            placeholder="Search restaurants…"
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>

        {loading && (
          <div className="text-center py-16 text-[#A8A3AD]">Loading…</div>
        )}

        {!loading && restaurants.length === 0 && (
          <div className="text-center py-16">
            <div className="text-5xl mb-4">🍽</div>
            <p className="font-bold text-lg">No restaurants found</p>
            <p className="text-[#A8A3AD] text-sm mt-2">Try a different search term</p>
          </div>
        )}

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {restaurants.map((r, i) => (
            <Link key={r.id} to={`/checkout/${r.id}`}
              className="card hover:border-primary/40 hover:shadow-red-glow-sm transition-all duration-200 group block">
              <div className="flex items-center gap-3 mb-3">
                <div className="w-12 h-12 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-2xl group-hover:scale-105 transition-transform">
                  {FOOD_ICONS[i % FOOD_ICONS.length]}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-bold text-sm truncate">{r.name}</p>
                  {r.address && <p className="text-xs text-[#A8A3AD] truncate mt-0.5">{r.address}</p>}
                </div>
              </div>
              <div className="flex items-center justify-between text-xs text-[#A8A3AD]">
                <span className="flex items-center gap-1">
                  <span className="w-1.5 h-1.5 bg-success rounded-full pulse-dot" />
                  Open
                </span>
                <span className="text-primary font-semibold group-hover:underline">Order Now →</span>
              </div>
            </Link>
          ))}
        </div>
      </div>
    </div>
  )
}
