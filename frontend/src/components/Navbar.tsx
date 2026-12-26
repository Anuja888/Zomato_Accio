import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../store/auth'

export default function Navbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/')
  }

  const getDashboardLink = () => {
    if (!user) return '/login'
    switch (user.role) {
      case 'admin': return '/admin'
      case 'rider': return '/rider'
      case 'restaurant': return '/restaurant'
      default: return '/orders'
    }
  }

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 flex items-center justify-between px-6 py-4 border-b border-border bg-bg/90 backdrop-blur-md">
      <Link to="/" className="flex items-center gap-2">
        <span className="text-2xl">🍅</span>
        <span className="font-black text-xl tracking-tight">
          Tomato <span className="text-primary">Live</span>
        </span>
      </Link>

      <div className="hidden md:flex items-center gap-6 text-sm font-medium text-muted">
        <Link to="/orders" className="hover:text-white transition-colors">Track Order</Link>
        <Link to="/become-a-rider" className="hover:text-white transition-colors">Become a Rider</Link>
        <Link to="/for-restaurants" className="hover:text-white transition-colors">For Restaurants</Link>
        <Link to="/support" className="hover:text-white transition-colors">Support</Link>
      </div>

      <div className="flex items-center gap-3">
        {user ? (
          <>
            <Link to={getDashboardLink()} className="text-sm font-medium text-muted hover:text-white transition-colors">
              {user.full_name}
            </Link>
            <button onClick={handleLogout} className="btn-secondary text-sm py-2 px-4">
              Logout
            </button>
          </>
        ) : (
          <Link to="/login" className="btn-primary text-sm py-2 px-5">
            Login
          </Link>
        )}
      </div>
    </nav>
  )
}
