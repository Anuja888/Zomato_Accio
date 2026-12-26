import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar'

export default function BecomeRider() {
  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-4xl mx-auto px-6 pt-24 pb-16">
        <div className="text-center mb-12">
          <div className="text-6xl mb-4">🛵</div>
          <h1 className="text-4xl font-black mb-4">Become a <span className="text-primary">Rider</span></h1>
          <p className="text-muted text-xl max-w-md mx-auto">Earn on your schedule. Deliver food across the city with Tomato Live.</p>
          <Link to="/register?role=rider" className="inline-block mt-6 btn-primary text-base px-8 py-3">Start Earning Today →</Link>
        </div>
        <div className="grid md:grid-cols-3 gap-6">
          {[
            { icon: '💰', title: 'Great Earnings', desc: 'Earn per delivery with bonuses for peak hours and high ratings.' },
            { icon: '🕐', title: 'Flexible Hours', desc: 'Go online when you want. No fixed shifts, full control.' },
            { icon: '📍', title: 'Smart Dispatch', desc: 'Our AI assigns nearest orders so you spend less time waiting.' },
          ].map(b => (
            <div key={b.title} className="card text-center">
              <div className="text-3xl mb-3">{b.icon}</div>
              <h3 className="font-bold mb-2">{b.title}</h3>
              <p className="text-muted text-sm">{b.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
