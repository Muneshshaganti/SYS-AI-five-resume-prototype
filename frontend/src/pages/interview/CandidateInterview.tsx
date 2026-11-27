import { useState, useEffect, useRef, useCallback } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import Webcam from 'react-webcam'
import { Mic, MicOff, PhoneOff, Bot, Activity } from 'lucide-react'

export default function CandidateInterview() {
  const { token } = useParams()
  const navigate = useNavigate()
  const [isMuted, setIsMuted] = useState(false)
  const [timeLeft, setTimeLeft] = useState(1800) // 30 mins
  const [isSpeaking, setIsSpeaking] = useState(false)

  const [messages, setMessages] = useState<{sender: string, text: string}[]>([])
  const [currentText, setCurrentText] = useState("Connecting to AI...")
  const wsRef = useRef<WebSocket | null>(null)
  const currentTextRef = useRef(currentText)

  useEffect(() => {
    currentTextRef.current = currentText
  }, [currentText])

  const handleEnd = useCallback(() => {
    navigate('/')
  }, [navigate])

  // Timer
  useEffect(() => {
    const timerId = setInterval(() => {
      setTimeLeft(prev => {
        if (prev <= 1) {
          clearInterval(timerId)
          handleEnd()
          return 0
        }
        return prev - 1
      })
    }, 1000)
    return () => clearInterval(timerId)
  }, [handleEnd])

  // WebSocket Connection
  useEffect(() => {
    if (!token) return

    const ws = new WebSocket(`ws://localhost:8000/api/v1/interviews/${token}/ws`)
    wsRef.current = ws

    ws.onopen = () => {
      console.log('Connected to WS')
    }

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data)
      if (data.type === 'status') {
        setCurrentText(data.message)
      } else if (data.type === 'message_chunk') {
        setIsSpeaking(true)
        setCurrentText(prev => (prev === 'Connecting to AI...' || prev === 'AI is thinking...') ? data.text : prev + data.text)
      } else if (data.type === 'message_end') {
        setIsSpeaking(false)
        setMessages(prev => [...prev, { sender: 'AI', text: currentTextRef.current }])
      }
    }

    return () => {
      ws.close()
    }
  }, [token])

  // Mock speech recognition trigger
  useEffect(() => {
    if (isMuted) return
    const interval = setInterval(() => {
      if (!isSpeaking && wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        const mockAnswer = "I've used server-side rendering for SEO and dynamic data."
        setMessages(prev => [...prev, { sender: 'You', text: mockAnswer }])
        wsRef.current.send(JSON.stringify({ type: 'candidate_answer', text: mockAnswer }))
      }
    }, 15000) // Every 15 seconds simulate an answer
    return () => clearInterval(interval)
  }, [isMuted, isSpeaking])

  const formatTime = (seconds: number) => {
    const m = Math.floor(seconds / 60).toString().padStart(2, '0')
    const s = (seconds % 60).toString().padStart(2, '0')
    return `${m}:${s}`
  }


  return (
    <div className="h-screen flex flex-col bg-[#07070e] text-white overflow-hidden font-sans">
      {/* Header */}
      <header className="h-16 border-b border-white/10 bg-white/5 flex items-center justify-between px-6 shrink-0">
        <div className="flex items-center gap-4">
          <span className="font-bold text-lg bg-gradient-to-r from-indigo-400 to-purple-400 bg-clip-text text-transparent">SYS AI</span>
          <span className="text-slate-400 font-medium">Autonomous Interview</span>
        </div>

        <div className="flex items-center gap-6">
          <div className={`flex items-center gap-2 font-mono text-lg ${timeLeft < 300 ? 'text-red-400' : 'text-slate-200'}`}>
            {formatTime(timeLeft)}
          </div>
          <button
            onClick={handleEnd}
            className="flex items-center gap-2 px-4 py-2 bg-red-600 hover:bg-red-700 rounded-lg text-sm font-medium transition-colors"
          >
            End Interview
            <PhoneOff className="w-4 h-4" />
          </button>
        </div>
      </header>

      <div className="flex-1 flex overflow-hidden">
        {/* Left Column: AI & Transcript */}
        <div className="flex-1 border-r border-white/10 flex flex-col relative bg-black/40">
          <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none opacity-20">
             <div className="w-64 h-64 rounded-full bg-indigo-500/30 blur-3xl animate-pulse"></div>
          </div>

          <div className="flex-1 flex flex-col items-center justify-center p-8 z-10">
            <div className={`relative mb-8 transition-all duration-500 ${isSpeaking ? 'scale-110' : 'scale-100'}`}>
              <div className="absolute inset-0 bg-indigo-500/20 rounded-full blur-xl animate-pulse"></div>
              <div className="w-32 h-32 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center border-4 border-indigo-500/30 shadow-2xl relative z-10">
                <Bot className="w-16 h-16 text-white" />
              </div>
              {isSpeaking && (
                <div className="absolute -bottom-4 left-1/2 -translate-x-1/2 bg-indigo-500/20 text-indigo-300 px-3 py-1 rounded-full text-xs font-bold flex items-center gap-2 border border-indigo-500/30 backdrop-blur-md">
                  <Activity className="w-3 h-3 animate-pulse" /> Speaking...
                </div>
              )}
            </div>

            <div className="max-w-2xl text-center space-y-4 bg-white/5 border border-white/10 p-6 rounded-2xl backdrop-blur-md min-h-[120px] flex items-center justify-center">
              <h2 className="text-2xl font-medium text-slate-200 leading-relaxed transition-all duration-300">
                "{currentText}"
              </h2>
            </div>
          </div>

          {/* Scrolling Transcript */}
          <div className="h-48 border-t border-white/10 bg-black/60 p-6 overflow-y-auto z-10 flex flex-col gap-3">
            {messages.map((msg, i) => (
              <div key={i} className={`text-sm ${msg.sender === 'You' ? 'text-slate-300' : 'text-white'}`}>
                <span className={`font-bold mr-2 ${msg.sender === 'You' ? 'text-emerald-400' : 'text-indigo-400'}`}>
                  {msg.sender}:
                </span>
                {msg.text}
              </div>
            ))}
          </div>
        </div>

        {/* Right Column: Candidate Webcam */}
        <div className="w-96 flex flex-col bg-[#07070e]">
          <div className="p-4 flex-1">
            <div className="w-full h-full rounded-2xl overflow-hidden border border-white/10 relative bg-black flex flex-col">
              <Webcam
                audio={false}
                className="w-full h-full object-cover transform scale-x-[-1]"
              />
              <div className="absolute bottom-4 left-0 right-0 flex justify-center">
                <button
                  onClick={() => setIsMuted(!isMuted)}
                  className={`w-12 h-12 rounded-full flex items-center justify-center backdrop-blur-md border transition-colors ${
                    isMuted
                    ? 'bg-red-500/80 border-red-500 text-white'
                    : 'bg-black/50 border-white/20 text-white hover:bg-black/70'
                  }`}
                >
                  {isMuted ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
