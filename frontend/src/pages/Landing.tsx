import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar'
import { Zap, MapPin, Shield } from 'lucide-react'

export default function Landing() {
  return (
    <div className="min-h-screen bg-bg">
      <Navbar />

      {/* Hero */}
      <section className="pt-24 pb-16 px-6 max-w-7xl mx-auto">
        <div className="grid lg:grid-cols-2 gap-12 items-center min-h-[80vh]">
          <div>
            <div className="inline-flex items-center gap-2 bg-primary/10 border border-primary/30 rounded-full px-4 py-1.5 text-sm text-primary mb-6">
              <span className="w-2 h-2 bg-primary rounded-full animate-pulse" />
              Your order is on the way!
            </div>
            <h1 className="text-6xl lg:text-7xl font-black leading-tight mb-6">
              Food.{' '}
              <span className="text-primary">Faster.</span>
              <br />
              <span className="text-primary drop-shadow-[0_0_30px_rgba(225,29,46,0.6)]">Live.</span>
            </h1>
            <p className="text-muted text-xl mb-8 max-w-md">
              Real-time order tracking, smart dispatch and lightning-fast delivery.
            </p>
            <div className="flex flex-wrap gap-4">
              <Link to="/orders" className="btn-primary flex items-center gap-2 text-base px-7 py-3">
                Track Your Order →
              </Link>
              <Link to="/restaurants" className="btn-secondary text-base px-7 py-3">
                Order Now
              </Link>
            </div>
          </div>

          {/* Rider art */}
          <div className="relative flex items-center justify-center">
            <div className="absolute inset-0 bg-primary/10 rounded-3xl blur-3xl" />
            <div className="relative bg-card border border-border rounded-3xl p-8 shadow-red-glow">
              <div className="text-8xl text-center mb-4">🛵</div>
              <div className="text-center">
                <p className="text-sm text-muted">Live tracking</p>
                <p className="font-bold text-lg">ETA: 5 min</p>
              </div>
              <div className="mt-4 flex items-center gap-3 p-3 bg-bg rounded-xl">
                <div className="w-8 h-8 bg-primary/20 rounded-full flex items-center justify-center text-xs">🧑</div>
                <div>
                  <p className="text-sm font-medium">Arjun Kumar</p>
                  <p className="text-xs text-muted">⭐ 4.9 · 2.3k trips</p>
                </div>
                <div className="ml-auto flex gap-2">
                  <a href="tel:+91" className="w-7 h-7 bg-success/20 rounded-full flex items-center justify-center text-xs">📞</a>
                  <Link to="/support" className="w-7 h-7 bg-primary/20 rounded-full flex items-center justify-center text-xs">💬</Link>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Feature cards */}
      <section className="py-16 px-6 max-w-7xl mx-auto">
        <div className="grid md:grid-cols-3 gap-6">
          {[
            { icon: <Zap className="text-primary" size={24} />, title: 'Instant Dispatch', desc: 'Nearest rider assigned in seconds with smart geo-matching.' },
            { icon: <MapPin className="text-primary" size={24} />, title: 'Live Tracking', desc: 'Real-time GPS updates every 5 seconds with accurate ETA.' },
            { icon: <Shield className="text-primary" size={24} />, title: 'Secure Payments', desc: 'HMAC-verified webhooks. Trusted & reliable.' },
          ].map((f) => (
            <div key={f.title} className="card hover:border-primary/40 transition-colors">
              <div className="mb-3">{f.icon}</div>
              <h3 className="font-bold text-lg mb-2">{f.title}</h3>
              <p className="text-muted text-sm">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
