import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar'

export default function NotFound() {
  return (
    <div className="min-h-screen bg-bg flex flex-col items-center justify-center text-center px-4">
      <Navbar />
      <div className="pt-20">
        <div className="text-8xl mb-6">🍅</div>
        <h1 className="text-6xl font-black text-primary mb-4">404</h1>
        <p className="text-xl font-bold mb-2">Page Not Found</p>
        <p className="text-muted mb-8">This page doesn't exist or was moved.</p>
        <Link to="/" className="btn-primary px-8 py-3">← Back to Home</Link>
      </div>
    </div>
  )
}
