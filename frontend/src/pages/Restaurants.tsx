import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../utils/api'
import Navbar from '../components/Navbar'

export default function Restaurants() {
  const [restaurants, setRestaurants] = useState<any[]>([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchRestaurants()
  }, [search])

  const fetchRestaurants = async () => {
    setLoading(true)
    try {
      const res = await api.get('/restaurants', { params: search ? { search } : {} })
      setRestaurants(res.data.restaurants || [])
    } catch {} finally { setLoading(false) }
  }

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-5xl mx-auto px-4 pt-24 pb-8">
        <h1 className="text-2xl font-black mb-4">Restaurants</h1>
        <input className="input max-w-sm mb-6" placeholder="🔍 Search restaurants..." value={search} onChange={e => setSearch(e.target.value)} />

        {loading ? <p className="text-muted">Loading...</p> : (
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {restaurants.map(r => (
              <Link key={r.id} to={`/checkout/${r.id}`} className="card hover:border-primary/40 transition-colors block">
                <div className="text-3xl mb-3">🍔</div>
                <h3 className="font-bold">{r.name}</h3>
                {r.address && <p className="text-muted text-sm mt-1">{r.address}</p>}
                <p className="text-primary text-sm mt-2">Order Now →</p>
              </Link>
            ))}
            {restaurants.length === 0 && <p className="text-muted col-span-3 text-center py-12">No restaurants found</p>}
          </div>
        )}
      </div>
    </div>
  )
}
