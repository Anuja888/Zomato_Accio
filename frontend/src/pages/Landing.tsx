import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar'

export default function Landing() {
  return (
    <div className="min-h-screen bg-bg overflow-x-hidden">
      <Navbar />

      {/* ── Hero ── */}
      <section className="relative pt-20 min-h-screen flex items-center bg-hero-gradient">
        {/* subtle grid texture */}
        <div className="absolute inset-0 opacity-[0.03]"
          style={{ backgroundImage: 'linear-gradient(#fff 1px,transparent 1px),linear-gradient(90deg,#fff 1px,transparent 1px)', backgroundSize: '40px 40px' }} />

        <div className="relative max-w-7xl mx-auto px-6 w-full">
          <div className="grid lg:grid-cols-2 gap-10 items-center">

            {/* Left copy */}
            <div>
              {/* chip */}
              <div className="inline-flex items-center gap-2 bg-[#17141A] border border-[#2A252E] rounded-full px-4 py-1.5 text-sm font-medium mb-7">
                <span className="w-2 h-2 bg-success rounded-full pulse-dot" />
                Your order is on the way!
              </div>

              <h1 className="text-[64px] lg:text-[80px] font-black leading-[1.0] tracking-tight mb-6">
                Food.{' '}<span className="text-primary">Faster.</span>
                <br />
                <span className="text-primary" style={{ textShadow: '0 0 40px rgba(225,29,46,0.5)' }}>Live.</span>
              </h1>

              <p className="text-[#A8A3AD] text-lg mb-8 max-w-[420px] leading-relaxed">
                Real-time order tracking, smart dispatch<br className="hidden sm:block" /> and lightning-fast delivery.
              </p>

              <div className="flex flex-wrap gap-3">
                <Link to="/orders" className="btn-primary text-base px-7 py-3 shadow-red-glow-sm">
                  Track Your Order <span className="text-lg">→</span>
                </Link>
                <Link to="/restaurants" className="btn-secondary text-base px-7 py-3">
                  Order Now
                </Link>
              </div>

              {/* feature pills */}
              <div className="flex flex-wrap gap-4 mt-10">
                {[
                  { icon: '⚡', title: 'Instant Dispatch', sub: 'Nearest Rider' },
                  { icon: '📍', title: 'Live Tracking', sub: 'Real-Time ETA' },
                  { icon: '🔒', title: 'Secure Payments', sub: 'Trusted & Reliable' },
                ].map(f => (
                  <div key={f.title} className="flex items-center gap-2.5 bg-[#17141A] border border-[#2A252E] rounded-xl px-4 py-2.5">
                    <span className="text-xl">{f.icon}</span>
                    <div>
                      <p className="text-xs font-semibold text-white">{f.title}</p>
                      <p className="text-[11px] text-[#A8A3AD]">{f.sub}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Right — rider card */}
            <div className="relative flex items-center justify-center">
              {/* glow behind */}
              <div className="absolute w-80 h-80 rounded-full bg-primary/15 blur-[80px]" />

              <div className="relative w-full max-w-[420px]">
                {/* main card */}
                <div className="relative bg-card border border-border rounded-3xl p-8 shadow-red-glow rounded-2xl overflow-hidden">
                  {/* Illustration label */}
                  <div className="absolute top-3 left-3 bg-[#0D0A0E]/80 border border-[#2A252E] rounded-lg px-2 py-0.5">
                    <p className="text-[9px] text-[#A8A3AD] uppercase tracking-wide">Illustration</p>
                  </div>
                  {/* dark hero area with rider emoji */}
                  <div className="relative bg-gradient-to-br from-[#1f0a0d] to-[#17141A] rounded-xl p-8 mb-4 flex items-center justify-center min-h-[220px]">
                    {/* road lines */}
                    <div className="absolute bottom-6 left-0 right-0 flex flex-col gap-2 opacity-20">
                      {[1,2,3].map(i=>(
                        <div key={i} className="h-0.5 bg-gradient-to-r from-transparent via-primary to-transparent mx-8" />
                      ))}
                    </div>
                    <span className="text-9xl select-none" style={{ filter: 'drop-shadow(0 0 20px rgba(225,29,46,0.4))' }}>🛵</span>
                    {/* ETA badge */}
                    <div className="absolute top-4 right-4 bg-[#0D0A0E]/90 border border-[#2A252E] rounded-xl px-3 py-2 text-center backdrop-blur-sm">
                      <p className="text-[10px] text-[#A8A3AD] font-medium">ETA</p>
                      <p className="text-2xl font-black text-primary leading-none">5</p>
                      <p className="text-[10px] text-[#A8A3AD]">min</p>
                    </div>
                  </div>

                  {/* rider info row */}
                  <div className="flex items-center gap-3 p-3 bg-[#0D0A0E] rounded-xl">
                    <div className="w-10 h-10 rounded-full bg-gradient-to-br from-primary/30 to-primary/10 border border-primary/20 flex items-center justify-center text-xl flex-shrink-0">
                      🧑
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-semibold truncate">Arjun Kumar</p>
                      <p className="text-xs text-[#A8A3AD]">⭐ 4.9 · 2.3k trips</p>
                    </div>
                    <div className="flex gap-2">
                      <a href="tel:+91" className="w-8 h-8 bg-success/15 hover:bg-success/25 border border-success/30 rounded-full flex items-center justify-center text-sm transition-colors">📞</a>
                      <Link to="/support" className="w-8 h-8 bg-primary/15 hover:bg-primary/25 border border-primary/30 rounded-full flex items-center justify-center text-sm transition-colors">💬</Link>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── 3 feature cards ── */}
      <section className="py-20 px-6 max-w-7xl mx-auto">
        <div className="grid md:grid-cols-3 gap-5">
          {[
            {
              icon: '⚡',
              title: 'Instant Dispatch',
              desc: 'Nearest rider assigned in seconds using real-time geo-matching and smart capacity management.',
              color: 'from-yellow-500/10 to-transparent',
            },
            {
              icon: '📍',
              title: 'Live Tracking',
              desc: 'Real-time GPS updates every 5 seconds. Watch your rider move on the map with an accurate ETA.',
              color: 'from-primary/10 to-transparent',
            },
            {
              icon: '🔒',
              title: 'Secure Payments',
              desc: 'HMAC-SHA256 verified webhooks. Idempotent processing. Trusted and reliable every time.',
              color: 'from-success/10 to-transparent',
            },
          ].map(f => (
            <div key={f.title} className={`card bg-gradient-to-br ${f.color} hover:border-primary/30 transition-all duration-300 hover:shadow-red-glow-sm`}>
              <div className="text-3xl mb-4">{f.icon}</div>
              <h3 className="font-bold text-lg mb-2">{f.title}</h3>
              <p className="text-[#A8A3AD] text-sm leading-relaxed">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
