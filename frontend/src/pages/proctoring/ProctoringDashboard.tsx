import { useState, useEffect } from 'react'
import { ShieldAlert, Video, Filter, ChevronDown, CheckCircle, Loader2 } from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'
import { api } from '../../lib/api.ts'

export default function ProctoringDashboard() {
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const [events, setEvents] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function fetchEvents() {
      try {
        const response = await api.get('/proctoring/events')
        setEvents(response.data || [])
      } catch (error) {
        console.error('Failed to fetch proctoring events:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchEvents()
  }, [])

  const getSeverityStyle = (severity: string) => {
    if (severity === 'High') return 'text-red-400 bg-red-500/10 border-red-500/20'
    if (severity === 'Medium') return 'text-amber-400 bg-amber-500/10 border-amber-500/20'
    return 'text-blue-400 bg-blue-500/10 border-blue-500/20'
  }

  return (
    <AppLayout>
      <div className="min-h-screen bg-[#07070e] p-8 text-white font-sans">
        <div className="max-w-7xl mx-auto space-y-6">
          <div className="flex justify-between items-center">
            <div>
              <h1 className="text-3xl font-bold bg-gradient-to-r from-white to-red-400 bg-clip-text text-transparent flex items-center gap-3">
                <ShieldAlert className="w-8 h-8 text-red-500" /> Proctoring Events
              </h1>
              <p className="text-slate-400 text-sm mt-1">Review AI-flagged suspicious activities during assessments.</p>
            </div>
            <button className="px-4 py-2 bg-white/5 hover:bg-white/10 border border-white/10 rounded-lg text-sm transition-colors flex items-center gap-2">
              <Filter className="w-4 h-4" /> Filter Events
            </button>
          </div>

          <div className="bg-white/5 border border-white/10 rounded-xl overflow-hidden backdrop-blur-md">
            <table className="w-full text-left text-sm">
              <thead className="bg-white/5 border-b border-white/10 text-slate-400">
                <tr>
                  <th className="p-4 font-medium">Candidate</th>
                  <th className="p-4 font-medium">Event Type</th>
                  <th className="p-4 font-medium">Severity</th>
                  <th className="p-4 font-medium">Time / Duration</th>
                  <th className="p-4 font-medium">Status</th>
                  <th className="p-4 font-medium"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-slate-400">
                      <Loader2 className="w-6 h-6 animate-spin mx-auto text-red-500" />
                    </td>
                  </tr>
                ) : events.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-slate-400">No events found.</td>
                  </tr>
                ) : events.map(event => (
                  <tr key={event.id} className="hover:bg-white/5 transition-colors cursor-pointer" onClick={() => setExpandedId(expandedId === event.id ? null : event.id)}>
                    <td className="p-4 font-medium">N/A</td>
                    <td className="p-4 text-slate-300">{event.event_type}</td>
                    <td className="p-4">
                      <span className={`px-2.5 py-1 rounded-full text-xs font-semibold border ${getSeverityStyle(event.severity.charAt(0).toUpperCase() + event.severity.slice(1))}`}>
                        {event.severity}
                      </span>
                    </td>
                    <td className="p-4 text-slate-400">{new Date(event.timestamp).toLocaleString()}</td>
                    <td className="p-4">
                      {event.reviewed ? (
                        <span className="flex items-center gap-1.5 text-emerald-400 text-xs font-medium"><CheckCircle className="w-3.5 h-3.5" /> Reviewed</span>
                      ) : (
                        <span className="flex items-center gap-1.5 text-amber-400 text-xs font-medium"><span className="w-2 h-2 rounded-full bg-amber-400" /> Pending Review</span>
                      )}
                    </td>
                    <td className="p-4 text-right">
                      <ChevronDown className={`w-4 h-4 text-slate-400 transition-transform ${expandedId === event.id ? 'rotate-180' : ''}`} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {expandedId && (
            <div className="bg-black/40 border border-white/10 p-6 rounded-xl backdrop-blur-md mt-4 animate-slide-up flex gap-6">
               <div className="w-1/3 aspect-video bg-black rounded-lg border border-white/10 flex items-center justify-center relative overflow-hidden group">
                 <Video className="w-8 h-8 text-white/20 group-hover:scale-110 transition-transform" />
                 <div className="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent flex items-end p-3">
                   <span className="text-xs font-mono text-red-400">10:45:12 AM</span>
                 </div>
               </div>
               <div className="flex-1 space-y-4">
                 <h3 className="font-bold text-lg border-b border-white/10 pb-2">Review Notes</h3>
                 <textarea className="w-full bg-white/5 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:border-red-500 h-24" placeholder="Add proctoring notes here..."></textarea>
                 <div className="flex gap-3 justify-end">
                   <button className="px-4 py-2 bg-red-500 hover:bg-red-600 rounded-lg text-sm font-medium transition-colors">Invalidate Exam</button>
                   <button className="px-4 py-2 bg-emerald-500 hover:bg-emerald-600 rounded-lg text-sm font-medium transition-colors">Mark as Resolved</button>
                 </div>
               </div>
            </div>
          )}

        </div>
      </div>
    </AppLayout>
  )
}
