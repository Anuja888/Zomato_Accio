import { useState, useRef, useEffect } from 'react'
import { Link } from 'react-router-dom'
import api from '../utils/api'
import Navbar from '../components/Navbar'

interface Msg { id: string; role: 'user' | 'assistant'; text: string; orderId?: string }

const QUICK = ['Where is my order?', 'Why is it late?', 'What is the ETA?']

export default function AiSupport() {
  const [msgs, setMsgs] = useState<Msg[]>([
    { id: '0', role: 'assistant', text: "Hi! I'm Tomato Live support. Ask me about your order status, ETA, or why it might be delayed." }
  ])
  const [input, setInput] = useState('')
  const [orderId, setOrderId] = useState('')
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [msgs])

  const send = async (q?: string) => {
    const text = (q ?? input).trim()
    if (!text) return
    setInput('')
    setMsgs(m => [...m, { id: Date.now().toString(), role: 'user', text }])
    setLoading(true)
    try {
      const res = await api.post('/support/ask', { question: text, order_id: orderId || undefined })
      const d = res.data
      setMsgs(m => [...m, { id: (Date.now()+1).toString(), role: 'assistant', text: d.answer, orderId: d.order_id }])
      if (d.order_id) setOrderId(d.order_id)
    } catch (e: any) {
      setMsgs(m => [...m, { id: (Date.now()+1).toString(), role: 'assistant', text: e.response?.data?.error?.message || 'Something went wrong. Please try again.' }])
    }
    setLoading(false)
  }

  return (
    <div className="min-h-screen bg-bg flex flex-col">
      <Navbar />

      <div className="flex-1 flex flex-col max-w-2xl w-full mx-auto px-4 pt-20 pb-4">

        {/* Header */}
        <div className="flex items-center gap-3 mb-4">
          <div className="w-11 h-11 rounded-full bg-gradient-to-br from-primary/30 to-primary/5 border border-primary/30 flex items-center justify-center text-xl">🤖</div>
          <div>
            <p className="font-bold">AI Support</p>
            <p className="text-xs text-success flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 bg-success rounded-full pulse-dot" /> Online
            </p>
          </div>
        </div>

        {/* Chat area */}
        <div className="flex-1 overflow-y-auto space-y-3 mb-4 min-h-0">
          {msgs.map(m => (
            <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              {m.role === 'assistant' && (
                <div className="w-7 h-7 rounded-full bg-primary/20 border border-primary/30 flex items-center justify-center text-xs mr-2 mt-1 flex-shrink-0">🤖</div>
              )}
              <div className={`max-w-[78%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                m.role === 'user'
                  ? 'bg-primary text-white rounded-br-sm'
                  : 'bg-card border border-[#2A252E] text-white rounded-bl-sm'
              }`}>
                <p>{m.text}</p>
                {m.orderId && m.role === 'assistant' && (
                  <Link to={`/track/${m.orderId}`}
                    className="mt-2 text-primary text-xs font-semibold hover:underline flex items-center gap-1 border-t border-[#2A252E] pt-2">
                    View Order →
                  </Link>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex items-start gap-2">
              <div className="w-7 h-7 rounded-full bg-primary/20 border border-primary/30 flex items-center justify-center text-xs flex-shrink-0">🤖</div>
              <div className="bg-card border border-[#2A252E] rounded-2xl rounded-bl-sm px-4 py-3">
                <div className="flex gap-1.5">
                  {[0,1,2].map(i => (
                    <span key={i} className="w-2 h-2 bg-[#A8A3AD] rounded-full animate-bounce"
                      style={{ animationDelay: `${i*0.15}s` }} />
                  ))}
                </div>
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Quick suggestions */}
        <div className="flex gap-2 mb-3 overflow-x-auto pb-1 flex-shrink-0">
          {QUICK.map(q => (
            <button key={q} onClick={() => send(q)}
              className="whitespace-nowrap text-xs px-3 py-1.5 rounded-full border border-[#2A252E] text-[#A8A3AD] hover:border-primary/50 hover:text-white transition-colors flex-shrink-0">
              {q}
            </button>
          ))}
        </div>

        {/* Order ID */}
        <input
          className="input mb-2 text-xs py-2"
          placeholder="Order ID (optional — auto-detected from your orders)"
          value={orderId}
          onChange={e => setOrderId(e.target.value)}
        />

        {/* Input */}
        <div className="flex gap-2 flex-shrink-0">
          <input
            className="input flex-1"
            placeholder="Ask anything…"
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }}
          />
          <button onClick={() => send()} disabled={loading || !input.trim()}
            className="btn-primary w-11 h-11 p-0 rounded-xl disabled:opacity-40 flex-shrink-0">
            ➤
          </button>
        </div>
      </div>
    </div>
  )
}
