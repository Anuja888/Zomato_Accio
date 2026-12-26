import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar'

export default function ForRestaurants() {
  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-4xl mx-auto px-6 pt-24 pb-16">
        <div className="text-center mb-12">
          <div className="text-6xl mb-4">🍽</div>
          <h1 className="text-4xl font-black mb-4">Grow with <span className="text-primary">Tomato Live</span></h1>
          <p className="text-muted text-xl max-w-md mx-auto">Reach thousands of customers. We handle dispatch, you handle the food.</p>
          <Link to="/register?role=restaurant" className="inline-block mt-6 btn-primary text-base px-8 py-3">Partner With Us →</Link>
        </div>
        <div className="grid md:grid-cols-3 gap-6">
          {[
            { icon: '📊', title: 'Real-time Dashboard', desc: 'See orders as they come in. Accept, prepare, and hand off in one view.' },
            { icon: '⚡', title: 'Instant Dispatch', desc: 'The nearest rider is assigned the moment you mark an order ready.' },
            { icon: '💳', title: 'Secure Payments', desc: 'Every order is paid before you accept. No cash handling needed.' },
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
