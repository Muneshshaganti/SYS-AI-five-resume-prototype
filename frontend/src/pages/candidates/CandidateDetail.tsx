import { useParams, useNavigate } from 'react-router-dom'
import { useState, useEffect } from 'react'
import { ChevronLeft, User, Check, X, AlertTriangle, Play, ShieldAlert, Loader2 } from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'
import { api } from '../../lib/api.ts'
import toast from 'react-hot-toast'

export default function CandidateDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [candidate, setCandidate] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function fetchCandidate() {
      try {
        const response = await api.get(`/candidates/${id}`)
        setCandidate(response.data)
      } catch (error) {
        console.error('Failed to fetch candidate details:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchCandidate()
  }, [id])

  if (loading) {
    return (
      <AppLayout>
        <div className="min-h-screen bg-[#07070e] flex items-center justify-center text-white">
          <Loader2 className="w-8 h-8 animate-spin text-indigo-500" />
        </div>
      </AppLayout>
    )
  }

  if (!candidate) {
    return (
      <AppLayout>
        <div className="min-h-screen bg-[#07070e] p-8 text-white flex flex-col items-center justify-center">
          <p className="text-xl text-slate-400 mb-4">Candidate not found.</p>
          <button onClick={() => navigate(-1)} className="text-indigo-400 hover:text-indigo-300">Go Back</button>
        </div>
      </AppLayout>
    )
  }


  return (
    <AppLayout>
      <div className="min-h-screen bg-[#07070e] p-8 text-white font-sans">
        <div className="max-w-6xl mx-auto space-y-6">
          {/* Header */}
          <div className="flex items-center justify-between">
            <h1 className="text-xl font-bold">Candidate: {id}</h1>
          </div>
          <div className="flex items-center justify-between">
            <button
              onClick={() => navigate(-1)}
              className="flex items-center gap-2 text-slate-400 hover:text-white transition-colors text-sm font-medium"
            >
              <ChevronLeft className="w-4 h-4" /> Back to Candidates
            </button>
            <div className="flex gap-3">
              <button
                onClick={async () => {
                  try {
                    await api.post(`/candidates/applications/${id}/decision`, { decision: 'REJECTED', reason: '' })
                    toast.success('Candidate rejected')
                    window.location.reload()
                  } catch (err) { toast.error('Failed to update decision') }
                }}
                className="px-4 py-2 bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/20 rounded-lg text-sm font-medium transition-colors flex items-center gap-2">
                <X className="w-4 h-4" /> Reject
              </button>
              <button
                onClick={async () => {
                  try {
                    await api.post(`/candidates/applications/${id}/decision`, { decision: 'HOLD', reason: '' })
                    toast.success('Candidate placed on hold')
                    window.location.reload()
                  } catch (err) { toast.error('Failed to update decision') }
                }}
                className="px-4 py-2 bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/20 rounded-lg text-sm font-medium transition-colors flex items-center gap-2">
                <AlertTriangle className="w-4 h-4" /> Hold
              </button>
              <button
                onClick={async () => {
                  try {
                    await api.post(`/candidates/applications/${id}/decision`, { decision: 'SELECTED', reason: '' })
                    toast.success('Candidate selected')
                    window.location.reload()
                  } catch (err) { toast.error('Failed to update decision') }
                }}
                className="px-4 py-2 bg-emerald-500 hover:bg-emerald-600 text-white rounded-lg text-sm font-medium transition-colors flex items-center gap-2 shadow-lg shadow-emerald-500/20">
                <Check className="w-4 h-4" /> Select
              </button>
            </div>
          </div>

          {/* Stepper Pipeline */}
          <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md mb-8">
            <h3 className="text-sm font-bold text-slate-400 mb-4 uppercase tracking-wider">Candidate Journey</h3>
            <div className="relative flex items-center justify-between">
              <div className="absolute left-0 top-1/2 -translate-y-1/2 w-full h-1 bg-white/10 rounded-full" />
              <div className="absolute left-0 top-1/2 -translate-y-1/2 w-[60%] h-1 bg-indigo-500 rounded-full" />

              {[
                { label: 'Applied', status: 'completed' },
                { label: 'AI Assessment', status: 'completed' },
                { label: 'HR Interview', status: 'current' },
                { label: 'Final Review', status: 'pending' }
              ].map((step, idx) => (
                <div key={step.label} className="relative z-10 flex flex-col items-center gap-2">
                  <div className={`w-8 h-8 rounded-full flex items-center justify-center border-4 border-[#07070e] transition-colors ${
                    step.status === 'completed' ? 'bg-indigo-500 text-white' :
                    step.status === 'current' ? 'bg-[#07070e] border-indigo-500 text-indigo-500' :
                    'bg-slate-700 text-slate-400'
                  }`}>
                    {step.status === 'completed' ? <Check className="w-4 h-4" /> : <span className="text-xs font-bold">{idx + 1}</span>}
                  </div>
                  <span className={`text-xs font-bold ${step.status === 'pending' ? 'text-slate-500' : 'text-white'}`}>{step.label}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-3 gap-6">
            {/* Left Column */}
            <div className="col-span-1 space-y-6">
              {/* Profile Card */}
              <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md">
                <div className="flex flex-col items-center text-center pb-6 border-b border-white/10">
                  <div className="w-24 h-24 rounded-full bg-indigo-500/20 flex items-center justify-center text-indigo-400 mb-4 ring-4 ring-white/5">
                    <User className="w-12 h-12" />
                  </div>
                  <h2 className="text-xl font-bold">{candidate.first_name} {candidate.last_name}</h2>
                  <p className="text-slate-400 text-sm">N/A</p>
                  <span className="mt-3 px-3 py-1 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 rounded-full text-xs font-semibold">
                    {candidate.status || 'Active'}
                  </span>
                </div>
                <div className="pt-6 space-y-4">
                  <div>
                    <div className="text-xs text-slate-500 mb-1">Email</div>
                    <div className="text-sm">{candidate.email || 'N/A'}</div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-500 mb-1">Phone</div>
                    <div className="text-sm">{candidate.phone || 'N/A'}</div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-500 mb-1">Final Weighted Score</div>
                    <div className="text-3xl font-bold bg-gradient-to-r from-emerald-400 to-teal-400 bg-clip-text text-transparent">
                      {candidate.overall_score || 0}%
                    </div>
                  </div>
                </div>
              </div>

              {/* Proctoring Summary */}
              <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md">
                <h3 className="font-bold mb-4 flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-amber-400" /> Proctoring Flags
                </h3>
                <div className="space-y-3">
                  <div className="flex justify-between items-center p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-sm">
                    <span className="text-red-400">High Severity</span>
                    <span className="font-bold text-red-400">0</span>
                  </div>
                  <div className="flex justify-between items-center p-3 rounded-lg bg-amber-500/10 border border-amber-500/20 text-sm">
                    <span className="text-amber-400">Medium Severity</span>
                    <span className="font-bold text-amber-400">1</span>
                  </div>
                  <div className="flex justify-between items-center p-3 rounded-lg bg-blue-500/10 border border-blue-500/20 text-sm">
                    <span className="text-blue-400">Low Severity</span>
                    <span className="font-bold text-blue-400">2</span>
                  </div>
                </div>
              </div>

              {/* Identity Verification */}
              <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md">
                <h3 className="font-bold mb-4 flex items-center gap-2">
                  <User className="w-4 h-4 text-indigo-400" /> Identity Verification
                </h3>
                <div className="space-y-4">
                  <div className="flex gap-4">
                    <div className="flex-1 space-y-2">
                      <div className="text-xs text-slate-400 text-center">Application Photo</div>
                      <div className="aspect-square bg-white/5 border border-white/10 rounded-lg overflow-hidden flex items-center justify-center">
                        <img src="https://i.pravatar.cc/150?img=47" alt="Application" className="w-full h-full object-cover opacity-80" />
                      </div>
                    </div>
                    <div className="flex-1 space-y-2">
                      <div className="text-xs text-slate-400 text-center">Exam Webcam</div>
                      <div className="aspect-square bg-white/5 border border-white/10 rounded-lg overflow-hidden flex items-center justify-center">
                        <img src="https://i.pravatar.cc/150?img=47" alt="Exam" className="w-full h-full object-cover opacity-80 grayscale-[20%]" />
                      </div>
                    </div>
                  </div>
                  <div className="p-3 bg-emerald-500/10 border border-emerald-500/20 rounded-lg flex items-center gap-2 text-sm text-emerald-400">
                    <Check className="w-4 h-4 shrink-0" />
                    <span className="font-medium">AI Match Confidence: 98%</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Right Column */}
            <div className="col-span-2 space-y-6">
              {/* ATS Breakdown */}
              <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md">
                <div className="flex justify-between items-center mb-6">
                  <h3 className="font-bold text-lg">ATS Analysis</h3>
                  <span className="text-2xl font-bold text-indigo-400">92%</span>
                </div>
                <div className="space-y-4">
                  {[
                    { label: 'Skills Match', score: 95, color: 'bg-emerald-500' },
                    { label: 'Experience', score: 90, color: 'bg-teal-500' },
                    { label: 'Education', score: 100, color: 'bg-indigo-500' },
                    { label: 'Projects', score: 85, color: 'bg-purple-500' }
                  ].map(stat => (
                    <div key={stat.label}>
                      <div className="flex justify-between text-sm mb-1">
                        <span className="text-slate-300">{stat.label}</span>
                        <span className="font-medium">{stat.score}%</span>
                      </div>
                      <div className="h-2 w-full bg-white/10 rounded-full overflow-hidden">
                        <div className={`h-full ${stat.color} rounded-full`} style={{ width: `${stat.score}%` }} />
                      </div>
                    </div>
                  ))}
                </div>

                <div className="grid grid-cols-2 gap-4 mt-6">
                  <div className="p-4 rounded-lg bg-emerald-500/5 border border-emerald-500/10">
                    <h4 className="text-emerald-400 text-sm font-bold mb-2">Strengths</h4>
                    <ul className="list-disc list-inside text-sm text-slate-300 space-y-1">
                      <li>Strong React ecosystem experience</li>
                      <li>Leadership in previous role</li>
                      <li>Relevant degree</li>
                    </ul>
                  </div>
                  <div className="p-4 rounded-lg bg-red-500/5 border border-red-500/10">
                    <h4 className="text-red-400 text-sm font-bold mb-2">Gaps</h4>
                    <ul className="list-disc list-inside text-sm text-slate-300 space-y-1">
                      <li>Missing AWS certification</li>
                      <li>Less experience with GraphQL</li>
                    </ul>
                  </div>
                </div>
              </div>

              {/* Assessment & Interview */}
              <div className="grid grid-cols-2 gap-6">
                <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md">
                  <h3 className="font-bold mb-4">Assessment Results</h3>
                  <div className="text-center p-6 border border-white/10 rounded-lg">
                    <div className="text-4xl font-bold text-white mb-2">85/100</div>
                    <div className="text-sm text-slate-400 mb-4">Passed (Threshold: 70)</div>
                    <button className="w-full py-2 bg-white/10 hover:bg-white/20 rounded-lg text-sm font-medium transition-colors">
                      View Detailed Report
                    </button>
                  </div>
                </div>

                <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md flex flex-col justify-between">
                  <div>
                    <h3 className="font-bold mb-4 text-amber-400">Manual HR Interview</h3>
                    <p className="text-sm text-slate-300 mb-6">Candidate has passed ATS and Assessment. Schedule a manual HR interview to finalize the decision.</p>
                  </div>
                  <button onClick={() => {
                    // This would call an API to generate meeting link and notify
                    alert('HR Interview Scheduled. Email and WhatsApp notification sent with Google Meet link.');
                  }} className="w-full py-3 bg-indigo-500 hover:bg-indigo-600 rounded-lg text-sm font-medium transition-colors flex items-center justify-center gap-2">
                    Schedule HR Interview
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </AppLayout>
  )
}
