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
    setLoading(true)
    setError('')
    try {
      const res = await api.post('/auth/login', { email, password })
      setAuth(res.data.user, res.data.access_token)
      const role = res.data.user.role
      if (role === 'admin') navigate('/admin')
      else if (role === 'rider') navigate('/rider')
      else if (role === 'restaurant') navigate('/restaurant')
      else navigate('/orders')
    } catch (err: any) {
      setError(err.response?.data?.error?.message || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-bg px-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <Link to="/" className="text-3xl font-black">🍅 Tomato <span className="text-primary">Live</span></Link>
          <p className="text-muted mt-2">Sign in to continue</p>
        </div>
        <form onSubmit={handleSubmit} className="card space-y-4">
          {error && <p className="text-primary text-sm bg-primary/10 p-3 rounded-lg">{error}</p>}
          <div>
            <label className="text-sm font-medium text-muted mb-1 block">Email</label>
            <input className="input" type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" required />
          </div>
          <div>
            <label className="text-sm font-medium text-muted mb-1 block">Password</label>
            <input className="input" type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="••••••" required />
          </div>
          <button type="submit" disabled={loading} className="btn-primary w-full py-3">
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
          <p className="text-center text-muted text-sm">
            No account? <Link to="/register" className="text-primary hover:underline">Register</Link>
          </p>
          <div className="border-t border-border pt-3">
            <p className="text-xs text-muted text-center">Demo: admin@tomato.live / Admin@123</p>
          </div>
        </form>
      </div>
    </div>
  )
}
