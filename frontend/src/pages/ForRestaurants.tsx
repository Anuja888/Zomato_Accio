import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar'

export default function ForRestaurants() {
  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-4xl mx-auto px-5 pt-24 pb-16">
        <div className="text-center mb-14">
          <div className="inline-flex w-20 h-20 rounded-2xl bg-warning/10 border border-warning/20 items-center justify-center text-5xl mb-5 mx-auto">🍽</div>
          <h1 className="text-4xl font-black mb-4">Grow with <span className="text-primary">Tomato Live</span></h1>
          <p className="text-[#A8A3AD] text-lg max-w-md mx-auto">Reach thousands of customers. We handle dispatch — you handle the food.</p>
          <Link to="/register" className="btn-primary text-base px-8 py-3 mt-6 shadow-red-glow-sm">
            Partner With Us →
          </Link>
        </div>
        <div className="grid md:grid-cols-3 gap-5">
          {[
            { icon: '📊', title: 'Real-time Dashboard', desc: 'See orders as they come in. Accept, prepare, and hand off in one clean view.' },
            { icon: '⚡', title: 'Instant Dispatch', desc: 'The nearest rider is assigned the moment you mark an order ready. Avg < 2 min.' },
            { icon: '💳', title: 'Secure Payments', desc: 'Every order is paid before you accept. No cash handling, no disputes.' },
          ].map(b => (
            <div key={b.title} className="card text-center hover:border-primary/30 transition-colors">
              <div className="w-14 h-14 rounded-2xl bg-primary/10 border border-primary/20 flex items-center justify-center text-3xl mx-auto mb-4">{b.icon}</div>
              <h3 className="font-bold text-base mb-2">{b.title}</h3>
              <p className="text-[#A8A3AD] text-sm leading-relaxed">{b.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
