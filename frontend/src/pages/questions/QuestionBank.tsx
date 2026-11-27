import { useState, useEffect } from 'react'
import { Plus, Edit2, Check, X, RefreshCw, FileQuestion, Loader2 } from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'
import { api } from '../../lib/api.ts'

export default function QuestionBank() {
  const [questions, setQuestions] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function fetchQuestions() {
      try {
        const response = await api.get('/questions')
        setQuestions(response.data || [])
      } catch (error) {
        console.error('Failed to fetch questions:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchQuestions()
  }, [])
  return (
    <AppLayout>
      <div className="min-h-screen bg-[#07070e] p-8 text-white font-sans">
        <div className="max-w-6xl mx-auto space-y-6">
          <div className="flex justify-between items-center">
            <div>
              <h1 className="text-3xl font-bold bg-gradient-to-r from-white to-indigo-400 bg-clip-text text-transparent">Question Bank</h1>
              <p className="text-slate-400 text-sm mt-1">Review AI-generated questions for assessments.</p>
            </div>
            <div className="flex gap-3">
              <button className="px-4 py-2 bg-white/10 hover:bg-white/20 rounded-lg text-sm font-medium transition-colors flex items-center gap-2">
                <Check className="w-4 h-4" /> Bulk Approve
              </button>
              <button className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 rounded-lg text-sm font-medium transition-colors flex items-center gap-2">
                <Plus className="w-4 h-4" /> Add Custom
              </button>
            </div>
          </div>

          <div className="space-y-4">
            {loading ? (
              <div className="flex justify-center p-8">
                <Loader2 className="w-8 h-8 animate-spin text-indigo-500" />
              </div>
            ) : questions.length === 0 ? (
              <div className="p-8 text-center text-slate-400 bg-white/5 border border-white/10 rounded-xl">
                No questions generated yet.
              </div>
            ) : questions.map(q => (
              <div key={q.id} className="bg-white/5 border border-white/10 p-5 rounded-xl backdrop-blur-md flex gap-4">
                <div className="mt-1">
                  <div className="w-10 h-10 rounded-lg bg-indigo-500/20 flex items-center justify-center text-indigo-400">
                    <FileQuestion className="w-5 h-5" />
                  </div>
                </div>
                <div className="flex-1 space-y-2">
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-white/10 text-slate-300">{q.question_type}</span>
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">{q.skill || 'General'}</span>
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-amber-500/10 text-amber-400 border border-amber-500/20">{q.difficulty}</span>
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${q.status === 'APPROVED' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-slate-500/10 text-slate-400 border border-slate-500/20'}`}>{q.status}</span>
                    <span className="text-sm text-slate-400 ml-auto">{q.marks} Marks</span>
                  </div>
                  <p className="text-lg font-medium">{q.question_text}</p>

                  <div className="flex gap-2 pt-2">
                    {q.status !== 'APPROVED' && (
                      <button className="px-3 py-1.5 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 rounded-lg text-xs font-medium transition-colors flex items-center gap-1.5">
                        <Check className="w-3.5 h-3.5" /> Approve
                      </button>
                    )}
                    {q.status !== 'REJECTED' && (
                      <button className="px-3 py-1.5 bg-red-500/10 hover:bg-red-500/20 text-red-400 rounded-lg text-xs font-medium transition-colors flex items-center gap-1.5">
                        <X className="w-3.5 h-3.5" /> Reject
                      </button>
                    )}
                    <button className="px-3 py-1.5 bg-white/5 hover:bg-white/10 text-slate-300 rounded-lg text-xs font-medium transition-colors flex items-center gap-1.5 ml-auto">
                      <RefreshCw className="w-3.5 h-3.5" /> Regenerate
                    </button>
                    <button className="px-3 py-1.5 bg-white/5 hover:bg-white/10 text-slate-300 rounded-lg text-xs font-medium transition-colors flex items-center gap-1.5">
                      <Edit2 className="w-3.5 h-3.5" /> Edit
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppLayout>
  )
}
