import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Video, Calendar, Clock, Star, PlayCircle, Loader2 } from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'
import { api } from '../../lib/api.ts'

export default function InterviewsList() {
  const navigate = useNavigate()
  const [interviews, setInterviews] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function fetchInterviews() {
      try {
        const response = await api.get('/interviews')
        setInterviews(response.data || [])
      } catch (error) {
        console.error('Failed to fetch interviews:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchInterviews()
  }, [])

  return (
    <AppLayout>
      <div className="min-h-screen bg-[#07070e] p-8 text-white font-sans">
        <div className="max-w-7xl mx-auto space-y-6">
          <div className="flex justify-between items-center">
            <div>
              <h1 className="text-3xl font-bold bg-gradient-to-r from-white to-blue-400 bg-clip-text text-transparent flex items-center gap-3">
                <Video className="w-8 h-8 text-blue-500" /> AI Interviews
              </h1>
              <p className="text-slate-400 text-sm mt-1">Manage and review autonomous AI screening interviews.</p>
            </div>
          </div>

          <div className="bg-white/5 border border-white/10 rounded-xl overflow-hidden backdrop-blur-md">
            <table className="w-full text-left text-sm">
              <thead className="bg-white/5 border-b border-white/10 text-slate-400">
                <tr>
                  <th className="p-4 font-medium">Candidate</th>
                  <th className="p-4 font-medium">Job</th>
                  <th className="p-4 font-medium">Status</th>
                  <th className="p-4 font-medium">Date & Time</th>
                  <th className="p-4 font-medium">AI Score</th>
                  <th className="p-4 font-medium"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-slate-400">
                      <Loader2 className="w-6 h-6 animate-spin mx-auto text-blue-500" />
                    </td>
                  </tr>
                ) : interviews.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-slate-400">No interviews found.</td>
                  </tr>
                ) : interviews.map((item) => (
                  <tr key={item.id} className="hover:bg-white/5 transition-colors">
                    <td className="p-4 font-medium text-slate-200">N/A</td>
                    <td className="p-4 text-slate-300">N/A</td>
                    <td className="p-4">
                      <span className={`px-2.5 py-1 rounded-full text-xs font-semibold border ${
                        item.status === 'EVALUATED' || item.status === 'COMPLETED' ? 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20' : 'text-blue-400 bg-blue-500/10 border-blue-500/20'
                      }`}>
                        {item.status}
                      </span>
                    </td>
                    <td className="p-4 text-slate-400 flex items-center gap-4">
                      <span className="flex items-center gap-1.5"><Calendar className="w-3.5 h-3.5" /> {item.scheduled_at ? new Date(item.scheduled_at).toLocaleDateString() : 'N/A'}</span>
                      <span className="flex items-center gap-1.5"><Clock className="w-3.5 h-3.5" /> {item.duration || 45}m</span>
                    </td>
                    <td className="p-4">
                      {item.status === 'EVALUATED' ? (
                        <div className="flex items-center gap-1 font-bold text-lg text-white">
                          - <Star className="w-4 h-4 text-amber-400 fill-amber-400" />
                        </div>
                      ) : (
                        <span className="text-slate-500">-</span>
                      )}
                    </td>
                    <td className="p-4 text-right">
                      {(item.status === 'EVALUATED' || item.status === 'COMPLETED') && (
                        <button
                          onClick={() => navigate(`/dashboard/interviews/${item.id}`)}
                          className="px-3 py-1.5 bg-blue-500/10 hover:bg-blue-500/20 text-blue-400 rounded-lg text-xs font-medium transition-colors flex items-center gap-1.5 ml-auto border border-blue-500/20"
                        >
                          <PlayCircle className="w-4 h-4" /> Review
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </AppLayout>
  )
}
