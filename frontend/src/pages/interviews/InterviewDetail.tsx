import { useParams, useNavigate } from 'react-router-dom'
import { useState, useEffect } from 'react'
import { ChevronLeft, Play, Pause, FastForward, User, Bot, Star, Loader2 } from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'
import { api } from '../../lib/api.ts'

export default function InterviewDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [interview, setInterview] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function fetchInterview() {
      try {
        const response = await api.get(`/interviews/${id}`)
        setInterview(response.data)
      } catch (error) {
        console.error('Failed to fetch interview details:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchInterview()
  }, [id])

  if (loading) {
    return (
      <AppLayout>
        <div className="min-h-screen bg-[#07070e] flex items-center justify-center text-white">
          <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
        </div>
      </AppLayout>
    )
  }

  if (!interview) {
    return (
      <AppLayout>
        <div className="min-h-screen bg-[#07070e] p-8 text-white flex flex-col items-center justify-center">
          <p className="text-xl text-slate-400 mb-4">Interview not found.</p>
          <button onClick={() => navigate(-1)} className="text-blue-400 hover:text-blue-300">Go Back</button>
        </div>
      </AppLayout>
    )
  }

  return (
    <AppLayout>
      <div className="min-h-screen bg-[#07070e] p-8 text-white font-sans h-screen flex flex-col">
        <div className="flex items-center justify-between mb-6 shrink-0">
          <button
            onClick={() => navigate(-1)}
            className="flex items-center gap-2 text-slate-400 hover:text-white transition-colors text-sm font-medium"
          >
            <ChevronLeft className="w-4 h-4" /> Back to Interviews
          </button>
          <div className="flex gap-2 text-sm font-medium">
            <span className="text-slate-400">Candidate ID:</span>
            <span className="text-white">{interview.candidate_id || 'Unknown'}</span>
          </div>
        </div>

        <div className="flex-1 flex gap-6 overflow-hidden pb-4">
          {/* Transcript Area */}
          <div className="flex-1 bg-white/5 border border-white/10 rounded-xl flex flex-col overflow-hidden backdrop-blur-md">
            <div className="p-4 border-b border-white/10 flex justify-between items-center bg-black/20 shrink-0">
              <h3 className="font-bold flex items-center gap-2">
                <Play className="w-4 h-4 text-indigo-400" /> Interview Transcript
              </h3>
              <div className="flex gap-2">
                <button className="p-2 hover:bg-white/10 rounded text-slate-400"><Play className="w-4 h-4" /></button>
                <button className="p-2 hover:bg-white/10 rounded text-slate-400"><FastForward className="w-4 h-4" /></button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-6 space-y-6">
              <div className="flex gap-4">
                <div className="w-8 h-8 rounded-full bg-indigo-500/20 flex items-center justify-center shrink-0 border border-indigo-500/30">
                  <Bot className="w-4 h-4 text-indigo-400" />
                </div>
                <div className="bg-white/5 border border-white/10 rounded-2xl rounded-tl-none p-4 text-sm leading-relaxed text-slate-200">
                  Welcome Alice. Could you describe a time when you had to optimize the performance of a React application? What specific metrics did you look at?
                </div>
              </div>

              <div className="flex gap-4 flex-row-reverse">
                <div className="w-8 h-8 rounded-full bg-emerald-500/20 flex items-center justify-center shrink-0 border border-emerald-500/30">
                  <User className="w-4 h-4 text-emerald-400" />
                </div>
                <div className="bg-indigo-600/20 border border-indigo-500/20 rounded-2xl rounded-tr-none p-4 text-sm leading-relaxed text-slate-200">
                  Yes, in my previous role we had a massive data grid that was causing lag during re-renders. I implemented virtualization using react-window to only render the visible rows, and used useMemo for expensive data transformations. I primarily tracked First Input Delay and general FPS using Chrome DevTools.
                </div>
              </div>

              <div className="flex gap-4">
                <div className="w-8 h-8 rounded-full bg-indigo-500/20 flex items-center justify-center shrink-0 border border-indigo-500/30">
                  <Bot className="w-4 h-4 text-indigo-400" />
                </div>
                <div className="bg-white/5 border border-white/10 rounded-2xl rounded-tl-none p-4 text-sm leading-relaxed text-slate-200">
                  That's a solid approach. How do you handle state management for complex applications where multiple components need access to the same deeply nested data?
                </div>
              </div>
            </div>
          </div>

          {/* AI Scorecard */}
          <div className="w-96 space-y-6 overflow-y-auto shrink-0 pr-2">
            <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md text-center">
              <div className="text-slate-400 text-sm font-medium mb-2">Overall Assessment</div>
              <div className="text-5xl font-bold bg-gradient-to-r from-indigo-400 to-purple-400 bg-clip-text text-transparent mb-2">
                {interview.evaluation?.overall_score || '-'}
              </div>
              <div className="flex justify-center gap-1 mb-4">
                <Star className="w-5 h-5 text-amber-400 fill-amber-400" />
                <Star className="w-5 h-5 text-amber-400 fill-amber-400" />
                <Star className="w-5 h-5 text-amber-400 fill-amber-400" />
                <Star className="w-5 h-5 text-amber-400 fill-amber-400" />
                <Star className="w-5 h-5 text-slate-600" />
              </div>
              <div className="px-3 py-1.5 bg-emerald-500/10 text-emerald-400 rounded-lg text-sm font-bold border border-emerald-500/20">
                {interview.status}
              </div>
            </div>

            <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md">
              <h3 className="font-bold mb-4">Skill Dimensions</h3>
              <div className="space-y-4">
                {[
                  { label: 'Technical Knowledge', score: interview.evaluation?.technical_score || 0, color: 'bg-indigo-500' },
                  { label: 'Problem Solving', score: interview.evaluation?.problem_solving_score || 0, color: 'bg-purple-500' },
                  { label: 'Communication', score: interview.evaluation?.communication_score || 0, color: 'bg-teal-500' },
                  { label: 'Behavioral', score: interview.evaluation?.behavioral_score || 0, color: 'bg-pink-500' }
                ].map(stat => (
                  <div key={stat.label}>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-slate-300">{stat.label}</span>
                      <span className="font-medium">{stat.score}/10</span>
                    </div>
                    <div className="h-1.5 w-full bg-white/10 rounded-full overflow-hidden">
                      <div className={`h-full ${stat.color} rounded-full`} style={{ width: `${stat.score * 10}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md">
              <h3 className="font-bold mb-3 text-sm text-emerald-400">Key Strengths</h3>
              <ul className="list-disc list-inside text-sm text-slate-300 space-y-2 mb-6">
                {interview.evaluation?.strengths?.map((s: string, i: number) => <li key={i}>{s}</li>) || <li>No strengths recorded.</li>}
              </ul>

              <h3 className="font-bold mb-3 text-sm text-amber-400">Areas for Growth</h3>
              <ul className="list-disc list-inside text-sm text-slate-300 space-y-2">
                {interview.evaluation?.weaknesses?.map((w: string, i: number) => <li key={i}>{w}</li>) || <li>No weaknesses recorded.</li>}
              </ul>
            </div>
          </div>
        </div>
      </div>
    </AppLayout>
  )
}
