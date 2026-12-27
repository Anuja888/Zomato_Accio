import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import api from '../utils/api'
import { useAuth } from '../store/auth'

const ROLES = [
  { key: 'customer',   emoji: '🧑', label: 'Customer' },
  { key: 'rider',      emoji: '🛵', label: 'Rider' },
  { key: 'restaurant', emoji: '🍽', label: 'Restaurant' },
]

export default function Register() {
  const [form, setForm] = useState({ email: '', password: '', full_name: '', role: 'customer' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { setAuth } = useAuth()
  const navigate = useNavigate()

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setLoading(true); setError('')
    try {
      const res = await api.post('/auth/register', form)
      setAuth(res.data.user, res.data.access_token)
      const role = res.data.user.role
      navigate(role === 'rider' ? '/rider' : role === 'restaurant' ? '/restaurant' : '/orders')
    } catch (err: any) {
      setError(err.response?.data?.error?.message || 'Registration failed')
    }
    setLoading(false)
  }

  return (
    <div className="min-h-screen bg-bg flex items-center justify-center px-4 py-12">
      <div className="fixed inset-0 pointer-events-none">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-96 h-96 bg-primary/5 rounded-full blur-[120px]" />
      </div>

      <div className="relative w-full max-w-sm">
        <div className="text-center mb-8">
          <Link to="/" className="inline-flex items-center gap-2 text-2xl font-black">
            <span>🍅</span> Tomato <span className="text-primary">Live</span>
          </Link>
          <p className="text-[#A8A3AD] text-sm mt-2">Create your account</p>
        </div>

        <div className="card border border-[#2A252E] shadow-card">
          {error && <div className="bg-primary/10 border border-primary/30 rounded-xl p-3 mb-4 text-sm text-primary">{error}</div>}

          <form onSubmit={submit} className="space-y-4">
            {/* Role selector */}
            <div>
              <label className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-2 block">I am a</label>
              <div className="grid grid-cols-3 gap-2">
                {ROLES.map(r => (
                  <button key={r.key} type="button"
                    onClick={() => setForm(f => ({ ...f, role: r.key }))}
                    className={`py-3 rounded-xl text-sm font-semibold flex flex-col items-center gap-1 border transition-all duration-150 ${
                      form.role === r.key
                        ? 'bg-primary/15 border-primary text-white'
                        : 'border-[#2A252E] text-[#A8A3AD] hover:border-primary/40 hover:text-white'
                    }`}>
                    <span className="text-xl">{r.emoji}</span>
                    <span className="text-xs">{r.label}</span>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-1.5 block">Full Name</label>
              <input className="input" value={form.full_name} onChange={e => setForm(f => ({ ...f, full_name: e.target.value }))} placeholder="Your full name" required />
            </div>
            <div>
              <label className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-1.5 block">Email</label>
              <input className="input" type="email" value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} placeholder="you@example.com" required />
            </div>
            <div>
              <label className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-1.5 block">Password</label>
              <input className="input" type="password" value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} placeholder="Min 6 characters" required minLength={6} />
            </div>

            <button type="submit" disabled={loading} className="btn-primary w-full py-3 mt-2 disabled:opacity-60">
              {loading ? 'Creating account…' : 'Create Account'}
            </button>
          </form>

          <p className="text-center text-sm text-[#A8A3AD] mt-4 pt-4 border-t border-[#2A252E]">
            Have an account? <Link to="/login" className="text-primary hover:underline font-medium">Sign in</Link>
          </p>
        </div>
      </div>
    </div>
  )
}
