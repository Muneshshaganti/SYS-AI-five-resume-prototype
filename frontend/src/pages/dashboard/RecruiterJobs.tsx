import { useState, useEffect } from 'react'

import { Plus, Search, Filter, MoreHorizontal, Briefcase, Users } from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'
import { api } from '../../lib/api.ts'

interface Job {
  id: string
  title: string
  department: string
  location: string
  status: string
  applicant_count?: number
}

export default function RecruiterJobs() {
  const [search, setSearch] = useState('')
  const [jobs, setJobs] = useState<Job[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const fetchJobs = async () => {
      try {
        const response = await api.get('/jobs/')
        setJobs(response.data.jobs || [])
      } catch (error) {
        console.error('Failed to fetch jobs:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchJobs()
  }, [])

  return (
    <AppLayout>
      <div className="min-h-screen bg-[#07070e] p-8 text-white font-sans">
        <div className="max-w-7xl mx-auto space-y-6">
          <div className="flex justify-between items-center">
            <div>
              <h1 className="text-3xl font-bold bg-gradient-to-r from-white to-indigo-400 bg-clip-text text-transparent">Job Management</h1>
              <p className="text-slate-400 text-sm mt-1">Create and manage job postings and view applicant metrics.</p>
            </div>
            <button className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 rounded-lg text-sm font-medium transition-colors flex items-center gap-2">
              <Plus className="w-4 h-4" /> Create New Job
            </button>
          </div>

          {/* Filters */}
          <div className="flex gap-4 items-center bg-white/5 border border-white/10 p-4 rounded-xl backdrop-blur-md">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
              <input
                type="text"
                placeholder="Search jobs by title or department..."
                className="w-full bg-black/20 border border-white/10 rounded-lg pl-10 pr-4 py-2 text-sm focus:outline-none focus:border-indigo-500 transition-colors"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            <button className="flex items-center gap-2 px-4 py-2 bg-white/5 hover:bg-white/10 border border-white/10 rounded-lg text-sm transition-colors">
              <Filter className="w-4 h-4" /> Filters
            </button>
          </div>

          {/* Table */}
          <div className="bg-white/5 border border-white/10 rounded-xl overflow-hidden backdrop-blur-md">
            <table className="w-full text-left text-sm">
              <thead className="bg-white/5 border-b border-white/10 text-slate-400">
                <tr>
                  <th className="p-4 font-medium">Job Title</th>
                  <th className="p-4 font-medium">Department</th>
                  <th className="p-4 font-medium">Location</th>
                  <th className="p-4 font-medium">Applicants</th>
                  <th className="p-4 font-medium">Status</th>
                  <th className="p-4 font-medium"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-slate-400">Loading jobs...</td>
                  </tr>
                ) : jobs.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-slate-400">No jobs found.</td>
                  </tr>
                ) : jobs.filter(j => j.title.toLowerCase().includes(search.toLowerCase())).map((job) => (
                  <tr
                    key={job.id}
                    className="hover:bg-white/5 transition-colors"
                  >
                    <td className="p-4">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-indigo-500/20 flex items-center justify-center text-indigo-400">
                          <Briefcase className="w-4 h-4" />
                        </div>
                        <div className="font-medium text-slate-200">{job.title}</div>
                      </div>
                    </td>
                    <td className="p-4 text-slate-300">{job.department}</td>
                    <td className="p-4 text-slate-300">{job.location}</td>
                    <td className="p-4">
                      <div className="flex items-center gap-2 text-indigo-400">
                        <Users className="w-4 h-4" />
                        <span className="font-semibold">{job.applicant_count || 0}</span>
                      </div>
                    </td>
                    <td className="p-4">
                      <span className={`px-2.5 py-1 rounded-full text-xs font-semibold border ${
                        job.status === 'PUBLISHED' || job.status === 'Active'
                          ? 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20'
                          : 'text-slate-400 bg-slate-500/10 border-slate-500/20'
                      }`}>
                        {job.status}
                      </span>
                    </td>
                    <td className="p-4 text-right">
                      <button className="p-2 hover:bg-white/10 rounded-lg text-slate-400 transition-colors">
                        <MoreHorizontal className="w-4 h-4" />
                      </button>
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
