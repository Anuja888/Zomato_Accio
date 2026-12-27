import { useState } from 'react'
import { Link, useNavigate, useLocation } from 'react-router-dom'
import { useAuth } from '../store/auth'

export default function Navbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [mobileOpen, setMobileOpen] = useState(false)

  const handleLogout = () => { logout(); navigate('/') }

  const getDashLink = () => {
    if (!user) return '/login'
    return user.role === 'admin' ? '/admin' : user.role === 'rider' ? '/rider' : user.role === 'restaurant' ? '/restaurant' : '/orders'
  }

  const navLinks = [
    { label: 'Track Order', to: '/orders' },
    { label: 'Become a Rider', to: '/become-a-rider' },
    { label: 'For Restaurants', to: '/for-restaurants' },
    { label: 'Support', to: '/support' },
  ]

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 border-b border-[#2A252E] bg-[#0D0A0E]/95 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-5 h-16 flex items-center justify-between">
        {/* Logo */}
        <Link to="/" className="flex items-center gap-2 flex-shrink-0">
          <span className="text-2xl">🍅</span>
          <span className="font-black text-[18px] tracking-tight">
            Tomato <span className="text-primary">Live</span>
          </span>
        </Link>

        {/* Desktop nav */}
        <div className="hidden md:flex items-center gap-7">
          {navLinks.map(l => (
            <Link key={l.to} to={l.to}
              className={`text-sm font-medium transition-colors ${location.pathname === l.to ? 'text-white' : 'text-[#A8A3AD] hover:text-white'}`}>
              {l.label}
            </Link>
          ))}
        </div>

        {/* Right */}
        <div className="flex items-center gap-3">
          {user ? (
            <>
              <Link to={getDashLink()}
                className="hidden sm:flex items-center gap-2 text-sm font-medium text-[#A8A3AD] hover:text-white transition-colors">
                <span className="w-7 h-7 rounded-full bg-primary/20 border border-primary/30 flex items-center justify-center text-xs">
                  {user.full_name[0].toUpperCase()}
                </span>
                <span className="max-w-[120px] truncate">{user.full_name}</span>
              </Link>
              <button onClick={handleLogout}
                className="text-sm font-medium text-[#A8A3AD] hover:text-primary transition-colors px-3 py-1.5 rounded-lg border border-[#2A252E] hover:border-primary/40">
                Logout
              </button>
            </>
          ) : (
            <Link to="/login" className="btn-primary text-sm py-2 px-5">
              Login
            </Link>
          )}
          {/* Hamburger */}
          <button className="md:hidden p-1.5 rounded-lg border border-[#2A252E]" onClick={() => setMobileOpen(o => !o)}>
            <div className="space-y-1">
              <div className="w-5 h-0.5 bg-white" /><div className="w-5 h-0.5 bg-white" /><div className="w-5 h-0.5 bg-white" />
            </div>
          </button>
        </div>
      </div>

      {/* Mobile menu */}
      {mobileOpen && (
        <div className="md:hidden border-t border-[#2A252E] bg-[#17141A] px-5 py-4 space-y-2">
          {navLinks.map(l => (
            <Link key={l.to} to={l.to} onClick={() => setMobileOpen(false)}
              className="block py-2 text-sm text-[#A8A3AD] hover:text-white">
              {l.label}
            </Link>
          ))}
        </div>
      )}
    </nav>
  )
}
