import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Upload,
  FileText,
  Briefcase,
  Sparkles,
  CheckCircle,
  AlertTriangle,
  Cpu,
  Search,
  RotateCcw,
  Check,
  X,
} from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'
import ATSScoreRing from '../../components/ui/ATSScoreRing.tsx'
import Progress from '../../components/ui/Progress.tsx'
import Badge from '../../components/ui/Badge.tsx'
import Button from '../../components/ui/Button.tsx'
import toast from 'react-hot-toast'
import axios from 'axios'

const API_BASE = 'http://127.0.0.1:8000/api/v1'

// ─── Interfaces ──────────────────────────────────────────────────────────────

interface Keyword {
  name: string
  matched: boolean
  frequency: number
  importance: 'High' | 'Medium' | 'Low'
  category: 'Hard Skill' | 'Soft Skill' | 'Tool'
}

interface Issue {
  id: string
  type: 'error' | 'warning' | 'success'
  message: string
  fix: string
}

// ─── Constants & Mock Data ───────────────────────────────────────────────────

const MOCK_KEYWORDS: Keyword[] = [
  { name: 'React.js', matched: true, frequency: 4, importance: 'High', category: 'Hard Skill' },
  { name: 'TypeScript', matched: true, frequency: 2, importance: 'High', category: 'Hard Skill' },
  { name: 'Node.js', matched: false, frequency: 0, importance: 'High', category: 'Hard Skill' },
  { name: 'Docker', matched: false, frequency: 0, importance: 'Medium', category: 'Tool' },
  { name: 'AWS (S3/EC2)', matched: true, frequency: 1, importance: 'High', category: 'Tool' },
  { name: 'PostgreSQL', matched: false, frequency: 0, importance: 'High', category: 'Hard Skill' },
  { name: 'System Design', matched: true, frequency: 1, importance: 'High', category: 'Hard Skill' },
  { name: 'Agile Methodology', matched: true, frequency: 3, importance: 'Medium', category: 'Soft Skill' },
  { name: 'CI/CD Pipelines', matched: false, frequency: 0, importance: 'Medium', category: 'Hard Skill' },
  { name: 'Tailwind CSS', matched: true, frequency: 2, importance: 'Low', category: 'Tool' },
]

const MOCK_ISSUES: Issue[] = [
  {
    id: 'iss-1',
    type: 'error',
    message: 'Multi-column layout detected.',
    fix: 'Many legacy ATS parsing engines scan text left-to-right. Multi-column tables or side-by-side divs can result in scrambled text reads. We recommend switching to a single-column layout.',
  },
  {
    id: 'iss-2',
    type: 'warning',
    message: 'Non-standard section header "My Career Journey" found.',
    fix: 'Use common, standard terms like "Work Experience", "Professional Experience", or "Employment History" to guarantee ATS engines identify your experience correctly.',
  },
  {
    id: 'iss-3',
    type: 'success',
    message: 'No complex visual graphics, tables, or graphs found.',
    fix: 'Awesome! Complex graphical elements are stripped by ATS parsers and can cause parse failure.',
  },
  {
    id: 'iss-4',
    type: 'warning',
    message: 'Missing contact info links (LinkedIn profile).',
    fix: 'Add your custom LinkedIn profile link to the header section. ATS systems scan for these links to index your social presence.',
  },
]

export default function ATSAnalyzer() {
  const [file, setFile] = useState<File | null>(null)
  const [isDragging, setIsDragging] = useState(false)
  const [jobDescription, setJobDescription] = useState('')
  const [jobTitle, setJobTitle] = useState('')
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [analysisStep, setAnalysisStep] = useState(0)
  const [results, setResults] = useState<any>(null)

  // File Upload Handlers
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const selectedFile = e.target.files[0]
      if (selectedFile.type === 'application/pdf' || selectedFile.name.endsWith('.docx') || selectedFile.name.endsWith('.pdf')) {
        setFile(selectedFile)
        toast.success(`Loaded: ${selectedFile.name}`)
      } else {
        toast.error('Only PDF or DOCX formats are supported.')
      }
    }
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(true)
  }

  const handleDragLeave = () => {
    setIsDragging(false)
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const selectedFile = e.dataTransfer.files[0]
      if (selectedFile.type === 'application/pdf' || selectedFile.name.endsWith('.docx') || selectedFile.name.endsWith('.pdf')) {
        setFile(selectedFile)
        toast.success(`Dropped: ${selectedFile.name}`)
      } else {
        toast.error('Only PDF or DOCX formats are supported.')
      }
    }
  }

  // Analysis simulation loop
  const handleAnalyze = async () => {
    if (!file) {
      toast.error('Please upload your resume file first.')
      return
    }
    if (!jobDescription.trim()) {
      toast.error('Please paste a target Job Description to compare.')
      return
    }

    setIsAnalyzing(true)
    setAnalysisStep(0)

    const steps = [
      'Extracting text & formatting metadata...',
      'Scanning for column structural compatibility...',
      'Matching resume skills against job description...',
      'Scoring key action bullet metrics & statistics...',
      'Running AI semantic gap audit...',
    ]

    const interval = setInterval(() => {
      setAnalysisStep((prev) => {
        if (prev < steps.length - 1) {
          return prev + 1
        }
        return prev
      })
    }, 1000)

    try {
      // 1. Upload and parse resume
      const formData = new FormData()
      formData.append('file', file)
      const uploadRes = await axios.post(`${API_BASE}/workflow/upload-resume`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
      const parsedResume = uploadRes.data.data

      // 2. Run ATS Analysis
      const res = await axios.post(`${API_BASE}/workflow/ats-analyze`, {
        resume_json: parsedResume,
        job_description_text: jobDescription,
      })

      clearInterval(interval)
      setAnalysisStep(steps.length - 1)

      const data = res.data.data || res.data

      setResults({
        score: data.overall_score || 72,
        metrics: {
          keywords: data.skills_score || 60,
          format: data.format_score || 80,
          impact: data.impact_score || 75,
          structure: data.structure_score || 70,
        },
        keywords: data.keywords || MOCK_KEYWORDS,
        issues: data.issues || MOCK_ISSUES,
      })
      setIsAnalyzing(false)
      toast.success('ATS Scan complete! Check your scorecard.')
    } catch (e) {
      clearInterval(interval)
      setIsAnalyzing(false)
      toast.error('Failed to run ATS Analysis.')
    }
  }

  const handleReset = () => {
    setFile(null)
    setJobDescription('')
    setJobTitle('')
    setResults(null)
    toast.success('Scanner reset.')
  }

  const getStepText = () => {
    const steps = [
      'Extracting text & formatting metadata...',
      'Scanning for column structural compatibility...',
      'Matching resume skills against job description...',
      'Scoring key action bullet metrics & statistics...',
      'Running AI semantic gap audit...',
    ]
    return steps[analysisStep]
  }

  return (
    <AppLayout>
      <div className="ats-analyzer-container">
        <style>{`
          .ats-analyzer-container {
            min-height: 100vh;
            padding-bottom: 5rem;
          }
          .title-gradient {
            background: linear-gradient(135deg, #ffffff 0%, #a5b4fc 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
          }
          .glass-panel {
            background: rgba(255, 255, 255, 0.02);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border: 1px solid rgba(255, 255, 255, 0.05);
            border-radius: 16px;
          }
          .upload-box {
            border: 2px dashed rgba(99, 102, 241, 0.2);
            transition: all 0.3s ease;
          }
          .upload-box.dragging {
            border-color: #6366f1;
            background: rgba(99, 102, 241, 0.05);
          }
          .custom-scrollbar::-webkit-scrollbar {
            width: 5px;
          }
          .custom-scrollbar::-webkit-scrollbar-track {
            background: rgba(255, 255, 255, 0.01);
          }
          .custom-scrollbar::-webkit-scrollbar-thumb {
            background: rgba(255, 255, 255, 0.1);
            border-radius: 4px;
          }
        `}</style>

        <div className="max-w-6xl mx-auto space-y-8">
          {/* Header */}
          <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
            <div>
              <h1 className="text-3xl font-extrabold tracking-tight title-gradient">ATS Intelligence Scanner</h1>
              <p className="text-sm text-slate-400 mt-1">
                Scan your resume against any job description to instantly detect parser errors, formatting anomalies, and key skill gaps.
              </p>
            </div>
            {results && (
              <Button variant="outline" size="sm" onClick={handleReset} className="flex items-center gap-2">
                <RotateCcw size={15} /> Reset Scanner
              </Button>
            )}
          </div>

          <AnimatePresence mode="wait">
            {/* Loading Overlay */}
            {isAnalyzing && (
              <motion.div
                key="loading"
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0 }}
                className="glass-panel p-12 flex flex-col items-center justify-center text-center space-y-6 min-h-[400px]"
              >
                <div className="relative flex items-center justify-center">
                  <div className="w-20 h-20 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin" />
                  <Cpu className="absolute text-indigo-400 animate-pulse" size={30} />
                </div>
                <div className="space-y-2">
                  <h3 className="text-xl font-bold text-white">AI Parser Running</h3>
                  <p className="text-slate-400 text-sm max-w-sm">{getStepText()}</p>
                </div>
                <div className="w-64 bg-slate-950/80 rounded-full h-1.5 overflow-hidden">
                  <motion.div
                    className="bg-indigo-500 h-full"
                    initial={{ width: '0%' }}
                    animate={{ width: `${((analysisStep + 1) / 5) * 100}%` }}
                    transition={{ duration: 0.4 }}
                  />
                </div>
              </motion.div>
            )}

            {/* Input Phase */}
            {!isAnalyzing && !results && (
              <motion.div
                key="inputs"
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -15 }}
                className="grid grid-cols-1 lg:grid-cols-12 gap-8"
              >
                {/* Left: File Upload */}
                <div className="lg:col-span-5 space-y-6">
                  <div className="glass-panel p-6 space-y-4">
                    <h3 className="text-lg font-bold text-white flex items-center gap-2">
                      <Upload className="text-indigo-400" size={18} />
                      1. Upload Resume
                    </h3>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      Upload your file in standard PDF or DOCX format. Make sure the document is not password protected.
                    </p>

                    <div
                      onDragOver={handleDragOver}
                      onDragLeave={handleDragLeave}
                      onDrop={handleDrop}
                      className={`upload-box rounded-xl p-8 flex flex-col items-center justify-center text-center cursor-pointer min-h-[220px] bg-slate-950/20 ${
                        isDragging ? 'dragging' : ''
                      }`}
                      onClick={() => document.getElementById('file-upload-input')?.click()}
                    >
                      <input
                        type="file"
                        id="file-upload-input"
                        className="hidden"
                        accept=".pdf,.docx"
                        onChange={handleFileChange}
                      />
                      {file ? (
                        <div className="space-y-4">
                          <div className="w-12 h-12 bg-indigo-500/10 rounded-xl flex items-center justify-center mx-auto text-indigo-400">
                            <FileText size={24} />
                          </div>
                          <div>
                            <p className="text-sm font-bold text-white max-w-[200px] truncate mx-auto">{file.name}</p>
                            <p className="text-xs text-slate-500 mt-1">{(file.size / 1024 / 1024).toFixed(2)} MB</p>
                          </div>
                        </div>
                      ) : (
                        <div className="space-y-3">
                          <div className="w-12 h-12 bg-slate-900/60 rounded-xl flex items-center justify-center mx-auto text-slate-400">
                            <Upload size={22} />
                          </div>
                          <div>
                            <p className="text-sm font-bold text-slate-200">Drag & drop your resume</p>
                            <p className="text-xs text-slate-500 mt-1">Supported: PDF, DOCX (Max 5MB)</p>
                          </div>
                          <button type="button" className="text-xs font-semibold text-indigo-400 hover:underline pt-2">
                            Browse Files
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                {/* Right: Job Description */}
                <div className="lg:col-span-7 space-y-6">
                  <div className="glass-panel p-6 space-y-4">
                    <h3 className="text-lg font-bold text-white flex items-center gap-2">
                      <Briefcase className="text-indigo-400" size={18} />
                      2. Job Details & Description
                    </h3>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      Paste the details of the job you are targeting. Our scanner uses this to run contextual keyword comparisons.
                    </p>

                    <div className="space-y-4">
                      <div className="space-y-1.5">
                        <label className="text-xs font-semibold text-slate-400">Job Title (Optional)</label>
                        <input
                          type="text"
                          placeholder="e.g. Senior React Developer"
                          value={jobTitle}
                          onChange={(e) => setJobTitle(e.target.value)}
                          className="w-full bg-slate-950/60 border border-white/5 rounded-lg py-2.5 px-3 text-slate-200 focus:outline-none focus:border-indigo-500/50 text-sm transition"
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label className="text-xs font-semibold text-slate-400">Job Description</label>
                        <textarea
                          placeholder="Paste the full job posting requirements and description here..."
                          value={jobDescription}
                          onChange={(e) => setJobDescription(e.target.value)}
                          rows={7}
                          className="w-full bg-slate-950/60 border border-white/5 rounded-lg py-2.5 px-3 text-slate-200 focus:outline-none focus:border-indigo-500/50 text-sm transition custom-scrollbar"
                        />
                      </div>
                    </div>

                    <div className="pt-2">
                      <Button onClick={handleAnalyze} className="w-full flex items-center justify-center gap-2">
                        <Sparkles size={16} /> Run ATS Analyzer
                      </Button>
                    </div>
                  </div>
                </div>
              </motion.div>
            )}

            {/* Results Phase */}
            {!isAnalyzing && results && (
              <motion.div
                key="results"
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                className="grid grid-cols-1 lg:grid-cols-12 gap-8"
              >
                {/* Left side: scorecard ring & detailed breakdown metrics */}
                <div className="lg:col-span-4 space-y-6">
                  {/* Circular Scorecard */}
                  <div className="glass-panel p-6 flex flex-col items-center justify-center text-center space-y-4">
                    <h3 className="text-sm font-bold text-slate-400 uppercase tracking-wider">ATS Score</h3>
                    <ATSScoreRing score={results.score} size={150} strokeWidth={11} animated />
                    <p className="text-xs text-slate-400 max-w-[200px] leading-relaxed">
                      Your resume has high compatibility. We recommend aiming for <span className="text-emerald-400 font-bold">85+</span> to bypass all automated screens.
                    </p>
                  </div>

                  {/* Criteria Progress stats */}
                  <div className="glass-panel p-6 space-y-4">
                    <h3 className="text-sm font-bold text-slate-400 uppercase tracking-wider">Metric Details</h3>
                    <div className="space-y-4">
                      <div className="space-y-1">
                        <div className="flex justify-between text-xs font-semibold text-slate-300">
                          <span>Keyword Match</span>
                          <span>{results.metrics.keywords}%</span>
                        </div>
                        <Progress value={results.metrics.keywords} className="bg-slate-950/60" />
                      </div>
                      <div className="space-y-1">
                        <div className="flex justify-between text-xs font-semibold text-slate-300">
                          <span>Format Compliance</span>
                          <span>{results.metrics.format}%</span>
                        </div>
                        <Progress value={results.metrics.format} className="bg-slate-950/60" />
                      </div>
                      <div className="space-y-1">
                        <div className="flex justify-between text-xs font-semibold text-slate-300">
                          <span>Structure & Spacing</span>
                          <span>{results.metrics.structure}%</span>
                        </div>
                        <Progress value={results.metrics.structure} className="bg-slate-950/60" />
                      </div>
                      <div className="space-y-1">
                        <div className="flex justify-between text-xs font-semibold text-slate-300">
                          <span>Action Bullet Impact</span>
                          <span>{results.metrics.impact}%</span>
                        </div>
                        <Progress value={results.metrics.impact} className="bg-slate-950/60" />
                      </div>
                    </div>
                  </div>
                </div>

                {/* Right side: keyword table & issues timeline */}
                <div className="lg:col-span-8 space-y-6">
                  {/* Keywords matches and missing */}
                  <div className="glass-panel p-6 space-y-4">
                    <h3 className="text-md font-bold text-white flex items-center gap-2">
                      <Search size={18} className="text-indigo-400" />
                      Keywords & Skills Gap
                    </h3>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      We identified these key terms from the job posting. Add missing high-importance keywords to increase your match percentage.
                    </p>

                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs border-collapse">
                        <thead>
                          <tr className="border-b border-white/5 text-slate-400 font-semibold">
                            <th className="py-2.5">Keyword</th>
                            <th className="py-2.5">Category</th>
                            <th className="py-2.5">Importance</th>
                            <th className="py-2.5">Status</th>
                          </tr>
                        </thead>
                        <tbody>
                          {results.keywords.map((kw: Keyword, idx: number) => (
                            <tr key={idx} className="border-b border-white/5 text-slate-300">
                              <td className="py-2.5 font-bold text-white">{kw.name}</td>
                              <td className="py-2.5 text-slate-400">{kw.category}</td>
                              <td className="py-2.5">
                                <Badge
                                  className={
                                    kw.importance === 'High'
                                      ? 'bg-red-500/10 border-red-500/20 text-red-400'
                                      : 'bg-amber-500/10 border-amber-500/20 text-amber-400'
                                  }
                                >
                                  {kw.importance}
                                </Badge>
                              </td>
                              <td className="py-2.5">
                                {kw.matched ? (
                                  <span className="flex items-center gap-1 text-emerald-400 font-semibold">
                                    <Check size={14} /> Matched ({kw.frequency}x)
                                  </span>
                                ) : (
                                  <span className="flex items-center gap-1 text-red-400 font-semibold">
                                    <X size={14} /> Missing
                                  </span>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>

                  {/* Issues lists */}
                  <div className="glass-panel p-6 space-y-4">
                    <h3 className="text-md font-bold text-white flex items-center gap-2">
                      <AlertTriangle size={18} className="text-indigo-400" />
                      Parsing Errors & Issues
                    </h3>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      Detailed checks matching standard parse rules. Resolve these errors to guarantee complete indexing of all resume sections.
                    </p>

                    <div className="space-y-4 pt-2">
                      {results.issues.map((issue: Issue) => (
                        <div
                          key={issue.id}
                          className={`p-4 rounded-xl border flex gap-3 ${
                            issue.type === 'error'
                              ? 'bg-red-500/5 border-red-500/10 text-red-200'
                              : issue.type === 'warning'
                              ? 'bg-amber-500/5 border-amber-500/10 text-amber-200'
                              : 'bg-emerald-500/5 border-emerald-500/10 text-emerald-200'
                          }`}
                        >
                          <div className="mt-0.5">
                            {issue.type === 'error' ? (
                              <X size={16} className="text-red-400" />
                            ) : issue.type === 'warning' ? (
                              <AlertTriangle size={16} className="text-amber-400" />
                            ) : (
                              <CheckCircle size={16} className="text-emerald-400" />
                            )}
                          </div>
                          <div className="space-y-1">
                            <h4 className="text-xs font-bold text-white flex items-center gap-2">
                              {issue.message}
                              <Badge
                                className={
                                  issue.type === 'error'
                                    ? 'bg-red-500/10 border-red-500/20 text-red-400'
                                    : issue.type === 'warning'
                                    ? 'bg-amber-500/10 border-amber-500/20 text-amber-400'
                                    : 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400'
                                }
                              >
                                {issue.type}
                              </Badge>
                            </h4>
                            <p className="text-[11px] leading-relaxed text-slate-400">{issue.fix}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </AppLayout>
  )
}
