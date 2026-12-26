import { useState, useRef, useEffect } from 'react'
import { Link } from 'react-router-dom'
import api from '../utils/api'
import Navbar from '../components/Navbar'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  orderId?: string
}

export default function AiSupport() {
  const [messages, setMessages] = useState<Message[]>([
    { id: '0', role: 'assistant', content: 'Hi! I\'m your Tomato Live support assistant. Ask me about your order status, delivery ETA, or why your order might be delayed.' }
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [orderId, setOrderId] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const send = async () => {
    if (!input.trim()) return
    const userMsg: Message = { id: Date.now().toString(), role: 'user', content: input }
    setMessages(m => [...m, userMsg])
    const q = input
    setInput('')
    setLoading(true)

    try {
      const res = await api.post('/support/ask', {
        question: q,
        order_id: orderId || undefined,
      })
      const data = res.data
      setMessages(m => [...m, {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: data.answer,
        orderId: data.order_id,
      }])
      if (data.order_id) setOrderId(data.order_id)
    } catch (err: any) {
      setMessages(m => [...m, {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: err.response?.data?.error?.message || 'Sorry, I ran into an issue. Please try again.',
      }])
    } finally {
      setLoading(false)
    }
  }

  const handleKey = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() }
  }

  const quickQuestions = [
    'Where is my order?',
    'Why is my order late?',
    'What is the ETA?',
  ]

  return (
    <div className="min-h-screen bg-bg">
      <Navbar />
      <div className="max-w-2xl mx-auto px-4 pt-24 pb-6 flex flex-col h-screen">
        <div className="flex items-center gap-3 mb-4">
          <div className="w-10 h-10 bg-primary/20 rounded-full flex items-center justify-center">🤖</div>
          <div>
            <h1 className="font-bold">AI Support</h1>
            <p className="text-xs text-success">● Online</p>
          </div>
        </div>

        {/* Chat */}
        <div className="flex-1 overflow-auto space-y-4 mb-4">
          {messages.map(msg => (
            <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-xs lg:max-w-md px-4 py-3 rounded-2xl text-sm leading-relaxed ${
                msg.role === 'user'
                  ? 'bg-primary text-white rounded-br-sm'
                  : 'bg-card border border-border rounded-bl-sm'
              }`}>
                {msg.content}
                {msg.orderId && msg.role === 'assistant' && (
                  <Link to={`/track/${msg.orderId}`} className="block mt-2 text-xs text-primary hover:underline">
                    View Order →
                  </Link>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex justify-start">
              <div className="bg-card border border-border rounded-2xl rounded-bl-sm px-4 py-3">
                <div className="flex gap-1">
                  {[0, 1, 2].map(i => (
                    <div key={i} className="w-2 h-2 bg-muted rounded-full animate-bounce" style={{ animationDelay: `${i * 0.15}s` }} />
                  ))}
                </div>
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Quick questions */}
        <div className="flex gap-2 mb-3 overflow-x-auto pb-1">
          {quickQuestions.map(q => (
            <button key={q} onClick={() => { setInput(q) }}
              className="whitespace-nowrap text-xs px-3 py-1.5 rounded-full border border-border hover:border-primary/50 text-muted hover:text-white transition-colors flex-shrink-0">
              {q}
            </button>
          ))}
        </div>

        {/* Order ID */}
        <div className="mb-2">
          <input
            className="input text-xs py-2"
            placeholder="Order ID (optional — auto-detected if you have active orders)"
            value={orderId}
            onChange={e => setOrderId(e.target.value)}
          />
        </div>

        {/* Input */}
        <div className="flex gap-2">
          <input
            className="input flex-1"
            placeholder="Ask anything..."
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKey}
          />
          <button onClick={send} disabled={loading || !input.trim()} className="btn-primary px-4">
            ➤
          </button>
        </div>
      </div>
    </div>
  )
}
