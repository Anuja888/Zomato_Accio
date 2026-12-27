import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar'

export default function NotFound() {
  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="flex flex-col items-center justify-center min-h-screen text-center px-4 pb-20">
        <div className="text-7xl mb-6" style={{ filter: 'drop-shadow(0 0 30px rgba(225,29,46,0.4))' }}>🍅</div>
        <h1 className="text-8xl font-black text-primary mb-4" style={{ textShadow: '0 0 40px rgba(225,29,46,0.3)' }}>404</h1>
        <p className="text-xl font-bold mb-2">Page Not Found</p>
        <p className="text-[#A8A3AD] mb-8 max-w-xs">This page doesn't exist or was moved. Let's get you back on track.</p>
        <Link to="/" className="btn-primary px-8 py-3 shadow-red-glow-sm">← Back to Home</Link>
      </div>
    </div>
  )
}
