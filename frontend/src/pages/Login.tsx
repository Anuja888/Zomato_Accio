import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import api from '../utils/api'
import { useAuth } from '../store/auth'

export default function Login() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { setAuth } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true); setError('')
    try {
      const res = await api.post('/auth/login', { email, password })
      setAuth(res.data.user, res.data.access_token)
      const role = res.data.user.role
      navigate(role === 'admin' ? '/admin' : role === 'rider' ? '/rider' : role === 'restaurant' ? '/restaurant' : '/orders')
    } catch (err: any) {
      setError(err.response?.data?.error?.message || 'Invalid email or password')
    }
    setLoading(false)
  }

  return (
    <div className="min-h-screen bg-bg flex items-center justify-center px-4 py-12">
      {/* BG glow */}
      <div className="fixed inset-0 pointer-events-none">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-96 h-96 bg-primary/5 rounded-full blur-[120px]" />
      </div>

      <div className="relative w-full max-w-sm">
        <div className="text-center mb-8">
          <Link to="/" className="inline-flex items-center gap-2 text-2xl font-black">
            <span>🍅</span> Tomato <span className="text-primary">Live</span>
          </Link>
          <p className="text-[#A8A3AD] text-sm mt-2">Sign in to your account</p>
        </div>

        <div className="card border border-[#2A252E] shadow-card">
          {error && (
            <div className="bg-primary/10 border border-primary/30 rounded-xl p-3 mb-4 text-sm text-primary">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-1.5 block">Email</label>
              <input className="input" type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" required autoFocus />
            </div>
            <div>
              <label className="text-xs font-semibold text-[#A8A3AD] uppercase tracking-wide mb-1.5 block">Password</label>
              <input className="input" type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="••••••••" required />
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full py-3 mt-2 disabled:opacity-60">
              {loading ? 'Signing in…' : 'Sign In'}
            </button>
          </form>

          <div className="mt-5 pt-4 border-t border-[#2A252E]">
            <p className="text-center text-sm text-[#A8A3AD]">
              No account? <Link to="/register" className="text-primary hover:underline font-medium">Register</Link>
            </p>
          </div>

          <div className="mt-3 bg-[#0D0A0E] border border-[#2A252E] rounded-xl p-3">
            <p className="text-xs text-[#A8A3AD] font-semibold mb-1">Demo credentials</p>
            <p className="text-xs text-[#A8A3AD]">Admin: <span className="text-white">admin@tomato.live</span> / <span className="text-white">Admin@123</span></p>
          </div>
        </div>
      </div>
    </div>
  )
}
