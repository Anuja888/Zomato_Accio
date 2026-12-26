import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import api from '../utils/api'
import { useAuth } from '../store/auth'

export default function Register() {
  const [form, setForm] = useState({ email: '', password: '', full_name: '', role: 'customer', phone: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { setAuth } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const res = await api.post('/auth/register', form)
      setAuth(res.data.user, res.data.access_token)
      const role = res.data.user.role
      if (role === 'rider') navigate('/rider')
      else if (role === 'restaurant') navigate('/restaurant')
      else navigate('/orders')
    } catch (err: any) {
      setError(err.response?.data?.error?.message || 'Registration failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-bg px-4 py-12">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <Link to="/" className="text-3xl font-black">🍅 Tomato <span className="text-primary">Live</span></Link>
          <p className="text-muted mt-2">Create your account</p>
        </div>
        <form onSubmit={handleSubmit} className="card space-y-4">
          {error && <p className="text-primary text-sm bg-primary/10 p-3 rounded-lg">{error}</p>}
          <div>
            <label className="text-sm font-medium text-muted mb-1 block">I am a</label>
            <div className="grid grid-cols-3 gap-2">
              {(['customer', 'rider', 'restaurant'] as const).map(r => (
                <button key={r} type="button"
                  className={`py-2 rounded-lg text-sm font-medium border transition-colors ${form.role === r ? 'bg-primary border-primary text-white' : 'border-border text-muted hover:border-primary/50'}`}
                  onClick={() => setForm(f => ({ ...f, role: r }))}>
                  {r === 'customer' ? '🧑 Customer' : r === 'rider' ? '🛵 Rider' : '🍽 Restaurant'}
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="text-sm font-medium text-muted mb-1 block">Full Name</label>
            <input className="input" value={form.full_name} onChange={e => setForm(f => ({ ...f, full_name: e.target.value }))} placeholder="Your name" required />
          </div>
          <div>
            <label className="text-sm font-medium text-muted mb-1 block">Email</label>
            <input className="input" type="email" value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} placeholder="you@example.com" required />
          </div>
          <div>
            <label className="text-sm font-medium text-muted mb-1 block">Password</label>
            <input className="input" type="password" value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} placeholder="Min 6 characters" required minLength={6} />
          </div>
          <button type="submit" disabled={loading} className="btn-primary w-full py-3">
            {loading ? 'Creating account...' : 'Create Account'}
          </button>
          <p className="text-center text-muted text-sm">
            Have an account? <Link to="/login" className="text-primary hover:underline">Sign in</Link>
          </p>
        </form>
      </div>
    </div>
  )
}
