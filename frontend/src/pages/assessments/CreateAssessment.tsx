import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ChevronLeft, Plus, Save, Sparkles, Trash2 } from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'

export default function CreateAssessment() {
  const navigate = useNavigate()
  const [sections, setSections] = useState([
    { id: 1, name: 'Technical MCQ', type: 'MCQ', count: 20, difficulty: 'Medium', marks: 1 }
  ])

  return (
    <AppLayout>
      <div className="min-h-screen bg-[#07070e] p-8 text-white font-sans">
        <div className="max-w-4xl mx-auto space-y-6">
          <div className="flex justify-between items-center">
            <button
              onClick={() => navigate(-1)}
              className="flex items-center gap-2 text-slate-400 hover:text-white transition-colors text-sm font-medium"
            >
              <ChevronLeft className="w-4 h-4" /> Back to Assessments
            </button>
            <div className="flex gap-3">
              <button className="px-4 py-2 bg-white/10 hover:bg-white/20 rounded-lg text-sm font-medium transition-colors">
                Save Draft
              </button>
              <button className="px-4 py-2 bg-purple-600 hover:bg-purple-700 rounded-lg text-sm font-medium transition-colors flex items-center gap-2">
                <Save className="w-4 h-4" /> Publish
              </button>
            </div>
          </div>

          <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md space-y-6">
            <h2 className="text-xl font-bold border-b border-white/10 pb-4">Assessment Details</h2>

            <div className="grid grid-cols-2 gap-6">
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">Assessment Name</label>
                <input type="text" className="w-full bg-black/20 border border-white/10 rounded-lg px-4 py-2 focus:outline-none focus:border-purple-500" placeholder="e.g. Frontend Senior Test" />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">Target Role</label>
                <select className="w-full bg-black/20 border border-white/10 rounded-lg px-4 py-2 focus:outline-none focus:border-purple-500 appearance-none">
                  <option>Frontend Developer</option>
                  <option>Backend Developer</option>
                  <option>Full Stack Developer</option>
                </select>
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">Experience Level</label>
                <select className="w-full bg-black/20 border border-white/10 rounded-lg px-4 py-2 focus:outline-none focus:border-purple-500 appearance-none">
                  <option>Fresher</option>
                  <option>Junior</option>
                  <option>Mid</option>
                  <option>Senior</option>
                  <option>Expert</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium text-slate-300">Duration (mins)</label>
                  <input type="number" defaultValue={60} className="w-full bg-black/20 border border-white/10 rounded-lg px-4 py-2 focus:outline-none focus:border-purple-500" />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium text-slate-300">Passing %</label>
                  <input type="number" defaultValue={70} className="w-full bg-black/20 border border-white/10 rounded-lg px-4 py-2 focus:outline-none focus:border-purple-500" />
                </div>
              </div>
            </div>
          </div>

          <div className="bg-white/5 border border-white/10 p-6 rounded-xl backdrop-blur-md space-y-6">
            <div className="flex justify-between items-center border-b border-white/10 pb-4">
              <h2 className="text-xl font-bold">Sections Configuration</h2>
              <button
                onClick={() => setSections([...sections, { id: Date.now(), name: 'New Section', type: 'Coding', count: 2, difficulty: 'Hard', marks: 10 }])}
                className="px-3 py-1.5 bg-white/10 hover:bg-white/20 rounded-lg text-sm font-medium transition-colors flex items-center gap-2"
              >
                <Plus className="w-4 h-4" /> Add Section
              </button>
            </div>

            <div className="space-y-4">
              {sections.map((section, idx) => (
                <div key={section.id} className="p-4 border border-white/10 rounded-lg bg-black/20 flex items-center gap-4">
                  <div className="flex-1 space-y-3">
                    <div className="flex gap-4">
                      <input type="text" defaultValue={section.name} className="flex-1 bg-transparent border-b border-white/10 pb-1 focus:outline-none focus:border-purple-500 font-medium" />
                      <select defaultValue={section.type} className="bg-white/5 border border-white/10 rounded-md px-2 py-1 text-sm outline-none">
                        <option>MCQ</option>
                        <option>Coding</option>
                        <option>Subjective</option>
                      </select>
                    </div>
                    <div className="flex gap-6 text-sm text-slate-400">
                      <label className="flex items-center gap-2">Count: <input type="number" defaultValue={section.count} className="w-16 bg-white/5 rounded px-2 py-1 outline-none text-white" /></label>
                      <label className="flex items-center gap-2">Marks each: <input type="number" defaultValue={section.marks} className="w-16 bg-white/5 rounded px-2 py-1 outline-none text-white" /></label>
                      <label className="flex items-center gap-2">Difficulty:
                        <select defaultValue={section.difficulty} className="bg-white/5 rounded px-2 py-1 outline-none text-white">
                          <option>Easy</option>
                          <option>Medium</option>
                          <option>Hard</option>
                        </select>
                      </label>
                    </div>
                  </div>
                  <button className="p-2 text-red-400 hover:bg-red-500/10 rounded-lg transition-colors">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>

            <div className="pt-4 border-t border-white/10">
              <button className="w-full py-3 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 rounded-lg text-sm font-bold transition-all flex items-center justify-center gap-2 shadow-lg shadow-purple-500/25">
                <Sparkles className="w-5 h-5" /> Generate Questions with AI
              </button>
            </div>
          </div>
        </div>
      </div>
    </AppLayout>
  )
}
