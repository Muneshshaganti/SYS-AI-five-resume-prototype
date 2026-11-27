import { useState, useEffect } from 'react'
import { Activity, Search, Filter, Loader2 } from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'
import { api } from '../../lib/api.ts'

export default function AuditLog() {
  const [logs, setLogs] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function fetchLogs() {
      try {
        const response = await api.post('/audit/logs', { limit: 100 })
        setLogs(response.data || [])
      } catch (error) {
        console.error('Failed to fetch audit logs:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchLogs()
  }, [])

  return (
    <AppLayout>
      <div className="min-h-screen bg-[#07070e] p-8 text-white font-sans">
        <div className="max-w-7xl mx-auto space-y-6">
          <div className="flex justify-between items-center">
            <div>
              <h1 className="text-3xl font-bold bg-gradient-to-r from-white to-slate-400 bg-clip-text text-transparent flex items-center gap-3">
                <Activity className="w-8 h-8 text-slate-400" /> System Audit Log
              </h1>
              <p className="text-slate-400 text-sm mt-1">Immutable record of all system events and AI decisions.</p>
            </div>
          </div>

          <div className="flex gap-4 items-center bg-white/5 border border-white/10 p-4 rounded-xl backdrop-blur-md">
             <div className="relative flex-1">
               <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
               <input
                 type="text"
                 placeholder="Search logs by action, user, or entity..."
                 className="w-full bg-black/20 border border-white/10 rounded-lg pl-10 pr-4 py-2 text-sm focus:outline-none focus:border-indigo-500 transition-colors"
               />
             </div>
             <button className="flex items-center gap-2 px-4 py-2 bg-white/5 hover:bg-white/10 border border-white/10 rounded-lg text-sm transition-colors">
               <Filter className="w-4 h-4" /> Filters
             </button>
           </div>

          <div className="bg-white/5 border border-white/10 rounded-xl overflow-hidden backdrop-blur-md">
            <table className="w-full text-left text-sm font-mono">
              <thead className="bg-white/5 border-b border-white/10 text-slate-400 text-xs uppercase tracking-wider">
                <tr>
                  <th className="p-4 font-medium">Timestamp</th>
                  <th className="p-4 font-medium">Actor</th>
                  <th className="p-4 font-medium">Action</th>
                  <th className="p-4 font-medium">Entity</th>
                  <th className="p-4 font-medium">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={5} className="p-8 text-center text-slate-400">
                      <Loader2 className="w-6 h-6 animate-spin mx-auto text-slate-400" />
                    </td>
                  </tr>
                ) : logs.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="p-8 text-center text-slate-400">No logs found.</td>
                  </tr>
                ) : logs.map(log => (
                  <tr key={log.id} className="hover:bg-white/5 transition-colors">
                    <td className="p-4 text-slate-400">{new Date(log.timestamp).toLocaleString()}</td>
                    <td className="p-4 text-indigo-300">{log.user_id}</td>
                    <td className="p-4">
                      <span className="px-2 py-1 bg-white/5 rounded text-slate-300 font-bold">{log.action}</span>
                    </td>
                    <td className="p-4 text-slate-300">{log.entity_type} ({log.entity_id})</td>
                    <td className="p-4 text-slate-500 truncate max-w-xs">{JSON.stringify(log.details)}</td>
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
