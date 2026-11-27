import { useState, useCallback } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Sparkles,
  ChevronLeft,
  Save,
  Download,
  Plus,
  Trash2,
  GraduationCap,
  Briefcase,
  Wrench,
  FileText,
  Award,
  Code,
  User,
  X,
  ChevronDown,
  Eye,
  SlidersHorizontal,
  Zap,
  RotateCcw,
  Target,
  Linkedin,
  Upload,
} from 'lucide-react'
import ATSScoreRing from '../../components/ui/ATSScoreRing.tsx'
import Progress from '../../components/ui/Progress.tsx'
import ResumePreview from '../../components/resume/ResumePreview.tsx'
import AISuggestionPanel from '../../components/ai/AISuggestionPanel.tsx'
import toast from 'react-hot-toast'
import axios from 'axios'
import { downloadBase64File } from '../../lib/utils.ts'

const API_BASE = 'http://127.0.0.1:8000/api/v1'

// ─── Types ────────────────────────────────────────────────────────────────────

type TabId = 'personal' | 'experience' | 'education' | 'skills' | 'certifications' | 'projects'

interface Experience {
  id: string
  company: string
  role: string
  startDate: string
  endDate: string
  bullets: string[]
}

interface Education {
  id: string
  school: string
  degree: string
  field: string
  startYear: string
  endYear: string
  gpa: string
}

interface Certification {
  id: string
  name: string
  issuer: string
  year: string
}

interface Project {
  id: string
  name: string
  description: string
  technologies: string
  url: string
}

// ─── Section tab config ───────────────────────────────────────────────────────

const TABS: { id: TabId; label: string; icon: React.ElementType }[] = [
  { id: 'personal', label: 'Personal', icon: User },
  { id: 'experience', label: 'Experience', icon: Briefcase },
  { id: 'education', label: 'Education', icon: GraduationCap },
  { id: 'skills', label: 'Skills', icon: Wrench },
  { id: 'certifications', label: 'Certifications', icon: Award },
  { id: 'projects', label: 'Projects', icon: Code },
]

// ─── ATS metrics ─────────────────────────────────────────────────────────────

const ATS_METRICS: Array<{ label: string; value: number; color: "indigo" | "teal" | "emerald" | "amber" | "red" | "purple" }> = [
  { label: 'Keywords', value: 82, color: 'indigo' },
  { label: 'Format', value: 91, color: 'teal' },
  { label: 'Content', value: 78, color: 'purple' },
  { label: 'Length', value: 85, color: 'emerald' },
  { label: 'Sections', value: 95, color: 'amber' },
]

const ATS_TIPS = [
  { icon: Target, text: 'Add more industry-specific keywords from the job description' },
  { icon: FileText, text: 'Quantify at least 2 more achievements with metrics' },
  { icon: Sparkles, text: 'Strengthen your summary with role-specific value proposition' },
]

// ─── Component ────────────────────────────────────────────────────────────────

export default function ResumeBuilder() {
  const [searchParams] = useSearchParams()

  // ── UI state ──
  const [activeTab, setActiveTab] = useState<TabId>('personal')
  const [showAIPanel, setShowAIPanel] = useState(false)
  const [showATSPanel, setShowATSPanel] = useState(true)
  const [selectedTemplate, setSelectedTemplate] = useState(searchParams.get('template') || 'modern')
  const [atsScore] = useState(78)
  const [resumeTitle, setResumeTitle] = useState('My Resume – Google SWE 2024')
  const [expandedExp, setExpandedExp] = useState<string | null>('exp-1')
  const [rewritingBullet, setRewritingBullet] = useState<string | null>(null)
  const [generatingSummary, setGeneratingSummary] = useState(false)

  // ── Personal info ──
  const [fullName, setFullName] = useState('John Anderson')
  const [title, setTitle] = useState('Senior Software Engineer')
  const [email, setEmail] = useState('john.anderson@gmail.com')
  const [phone, setPhone] = useState('+1 (555) 234-5678')
  const [location, setLocation] = useState('San Francisco, CA')
  const [linkedin, setLinkedin] = useState('linkedin.com/in/johnanderson')
  const [github, setGithub] = useState('github.com/johnanderson')
  const [website, setWebsite] = useState('')
  const [summary, setSummary] = useState(
    'Experienced software engineer with 7+ years building scalable web applications and distributed systems. Proven track record of leading cross-functional teams and delivering high-impact products at scale.'
  )

  // ── Experience ──
  const [experiences, setExperiences] = useState<Experience[]>([
    {
      id: 'exp-1',
      company: 'Google',
      role: 'Senior Software Engineer',
      startDate: 'Jan 2022',
      endDate: 'Present',
      bullets: [
        'Architected distributed microservices handling 2M+ daily requests with 99.9% uptime',
        'Led a team of 6 engineers to rebuild the core search indexing pipeline, reducing latency by 40%',
        'Implemented ML-driven caching strategies that saved $200K annually in infrastructure costs',
      ],
    },
    {
      id: 'exp-2',
      company: 'Stripe',
      role: 'Software Engineer II',
      startDate: 'Jun 2020',
      endDate: 'Dec 2021',
      bullets: [
        'Built and maintained payment processing APIs serving 50K+ merchants globally',
        'Reduced fraud detection false positives by 25% using ML anomaly detection',
      ],
    },
  ])

  // ── Education ──
  const [education, setEducation] = useState<Education[]>([
    {
      id: 'edu-1',
      school: 'Stanford University',
      degree: 'B.S.',
      field: 'Computer Science',
      startYear: '2016',
      endYear: '2020',
      gpa: '3.8',
    },
  ])

  // ── Skills ──
  const [skills, setSkills] = useState<string[]>([
    'React', 'TypeScript', 'Python', 'Go', 'Node.js',
    'PostgreSQL', 'Redis', 'Docker', 'Kubernetes', 'AWS',
    'System Design', 'REST APIs',
  ])
  const [skillInput, setSkillInput] = useState('')

  // ── Certifications ──
  const [certifications, setCertifications] = useState<Certification[]>([
    {
      id: 'cert-1',
      name: 'AWS Solutions Architect Associate',
      issuer: 'Amazon Web Services',
      year: '2023',
    },
  ])

  // ── Projects ──
  const [projects, setProjects] = useState<Project[]>([
    {
      id: 'proj-1',
      name: 'ResumeAI Platform',
      description: 'Built an AI-powered resume builder SaaS serving 10K+ users',
      technologies: 'React, FastAPI, PostgreSQL, OpenAI',
      url: 'github.com/johnanderson/resumeai',
    },
  ])

  // ─── Handlers ─────────────────────────────────────────────────────────────

  const handleSave = useCallback(() => {
    toast.success('Resume saved!')
  }, [])

  const handleLinkedInImport = useCallback(async () => {
    const url = prompt("Enter your LinkedIn Profile URL:")
    if (!url) return
    try {
      toast.loading("Importing from LinkedIn...", { id: 'linkedin-import' })
      const res = await axios.post(`${API_BASE}/workflow/import-linkedin`, { url })
      const data = res.data.data

      if (data.personal_information) {
        setFullName(data.personal_information.full_name || "")
        setTitle(data.personal_information.professional_title || "")
        setEmail(data.personal_information.email || "")
        setPhone(data.personal_information.phone || "")
        setLocation(data.personal_information.location || "")
        setSummary(data.personal_information.summary || "")
      }
      if (data.experience) {
        setExperiences(data.experience.map((e: any, i: number) => ({
          id: `exp-li-${i}`,
          company: e.company_name,
          role: e.job_title,
          startDate: e.start_date,
          endDate: e.end_date || (e.is_current ? 'Present' : ''),
          bullets: e.bullet_points || []
        })))
      }
      toast.success("Imported successfully!", { id: 'linkedin-import' })
    } catch (e) {
      toast.error("Failed to import LinkedIn profile.", { id: 'linkedin-import' })
    }
  }, [])

  const handleExport = useCallback(async () => {
    const payload = {
      personal_information: {
        full_name: fullName,
        professional_title: title,
        email: email,
        phone: phone,
        location: location,
        linkedin: linkedin,
        github: github,
        website: website,
        summary: summary,
      },
      experience: experiences.map(e => ({
        company_name: e.company,
        job_title: e.role,
        start_date: e.startDate,
        end_date: e.endDate,
        is_current: e.endDate.toLowerCase() === 'present',
        bullet_points: e.bullets
      })),
      education: education.map(edu => ({
        institution_name: edu.school,
        degree: edu.degree,
        field_of_study: edu.field,
        start_date: edu.startYear,
        end_date: edu.endYear,
        gpa: edu.gpa
      })),
      skills: skills.map(s => ({ skill_name: s }))
    };

    try {
      toast.loading('Exporting to PDF...', { id: 'pdf-export' })
      const res = await axios.post(`${API_BASE}/export/preview/pdf?template=${selectedTemplate}`, payload)
      downloadBase64File(res.data.data.content_base64, res.data.data.filename, 'application/pdf')
      toast.success('PDF Exported!', { id: 'pdf-export' })
    } catch (e) {
      toast.error('Failed to export PDF', { id: 'pdf-export' })
    }
  }, [selectedTemplate, fullName, title, email, phone, location, linkedin, github, website, summary, experiences, education, skills])

  const handleFileUpload = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const formData = new FormData()
    formData.append('file', file)

    try {
      toast.loading("Parsing resume...", { id: 'pdf-import' })
      // Use mock UUID for current_user if required, or let auth handle it.
      const res = await axios.post(`${API_BASE}/workflow/upload-resume`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
      const data = res.data.data

      if (data.personal_information) {
        setFullName(data.personal_information.full_name || "")
        setTitle(data.personal_information.professional_title || "")
        setEmail(data.personal_information.email || "")
        setPhone(data.personal_information.phone || "")
        setLocation(data.personal_information.location || "")
        setLinkedin(data.personal_information.linkedin || "")
        setGithub(data.personal_information.github || "")
        setWebsite(data.personal_information.website || "")
        setSummary(data.personal_information.summary || "")
      }
      if (data.experience) {
        setExperiences(data.experience.map((e: any, i: number) => ({
          id: `exp-up-${i}`,
          company: e.company_name,
          role: e.job_title,
          startDate: e.start_date,
          endDate: e.end_date || (e.is_current ? 'Present' : ''),
          bullets: e.bullet_points || []
        })))
      }
      if (data.education) {
        setEducation(data.education.map((edu: any, i: number) => ({
          id: `edu-up-${i}`,
          school: edu.institution_name,
          degree: edu.degree,
          field: edu.field_of_study,
          startYear: edu.start_date,
          endYear: edu.end_date || (edu.is_current ? 'Present' : ''),
          gpa: edu.gpa || ''
        })))
      }
      if (data.skills) {
        setSkills(data.skills)
      }
      toast.success("Resume parsed successfully!", { id: 'pdf-import' })
    } catch (e) {
      toast.error("Failed to parse resume.", { id: 'pdf-import' })
    }
    // reset input
    e.target.value = ''
  }, [])

  const handleExportDocx = useCallback(async () => {
    const payload = {
      personal_information: {
        full_name: fullName,
        professional_title: title,
        email: email,
        phone: phone,
        location: location,
        linkedin: linkedin,
        github: github,
        website: website,
        summary: summary,
      },
      experience: experiences.map(e => ({
        company_name: e.company,
        job_title: e.role,
        start_date: e.startDate,
        end_date: e.endDate,
        is_current: e.endDate.toLowerCase() === 'present',
        bullet_points: e.bullets
      })),
      education: education.map(edu => ({
        institution_name: edu.school,
        degree: edu.degree,
        field_of_study: edu.field,
        start_date: edu.startYear,
        end_date: edu.endYear,
        gpa: edu.gpa
      })),
      skills: skills.map(s => ({ skill_name: s }))
    };

    try {
      toast.loading('Exporting to DOCX...', { id: 'docx-export' })
      const res = await axios.post(`${API_BASE}/export/preview/docx`, payload)
      downloadBase64File(res.data.data.content_base64, res.data.data.filename, 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
      toast.success('DOCX Exported!', { id: 'docx-export' })
    } catch (e) {
      toast.error('Failed to export DOCX', { id: 'docx-export' })
    }
  }, [fullName, title, email, phone, location, linkedin, github, website, summary, experiences, education, skills])

  // Experience
  const handleAddExperience = useCallback(() => {
    const newExp: Experience = {
      id: `exp-${Date.now()}`,
      company: '',
      role: '',
      startDate: '',
      endDate: '',
      bullets: [''],
    }
    setExperiences(prev => [...prev, newExp])
    setExpandedExp(newExp.id)
  }, [])

  const handleDeleteExperience = useCallback((id: string) => {
    setExperiences(prev => prev.filter(e => e.id !== id))
  }, [])

  const handleExpChange = useCallback(
    (id: string, field: keyof Omit<Experience, 'id' | 'bullets'>, value: string) => {
      setExperiences(prev =>
        prev.map(e => (e.id === id ? { ...e, [field]: value } : e))
      )
    },
    []
  )

  const handleBulletChange = useCallback((expId: string, bulletIdx: number, value: string) => {
    setExperiences(prev =>
      prev.map(e =>
        e.id === expId
          ? { ...e, bullets: e.bullets.map((b, i) => (i === bulletIdx ? value : b)) }
          : e
      )
    )
  }, [])

  const handleAddBullet = useCallback((expId: string) => {
    setExperiences(prev =>
      prev.map(e =>
        e.id === expId ? { ...e, bullets: [...e.bullets, ''] } : e
      )
    )
  }, [])

  const handleDeleteBullet = useCallback((expId: string, idx: number) => {
    setExperiences(prev =>
      prev.map(e =>
        e.id === expId
          ? { ...e, bullets: e.bullets.filter((_, i) => i !== idx) }
          : e
      )
    )
  }, [])

  const handleAIRewriteBullet = useCallback(async (expId: string, bulletIdx: number) => {
    const key = `${expId}-${bulletIdx}`
    setRewritingBullet(key)
    const exp = experiences.find(e => e.id === expId)
    const original = exp?.bullets[bulletIdx] ?? ''
    try {
      const res = await axios.post(`${API_BASE}/workflow/rewrite-bullet`, {
        bullet_point: original,
        target_role: title,
      })
      handleBulletChange(expId, bulletIdx, res.data.data.rewritten_bullet || res.data.data)
      toast.success('Bullet rewritten with AI!')
    } catch (e) {
      toast.error('Failed to rewrite bullet')
    } finally {
      setRewritingBullet(null)
    }
  }, [experiences, handleBulletChange, title])

  // Education
  const handleAddEducation = useCallback(() => {
    setEducation(prev => [
      ...prev,
      {
        id: `edu-${Date.now()}`,
        school: '',
        degree: '',
        field: '',
        startYear: '',
        endYear: '',
        gpa: '',
      },
    ])
  }, [])

  const handleDeleteEducation = useCallback((id: string) => {
    setEducation(prev => prev.filter(e => e.id !== id))
  }, [])

  const handleEduChange = useCallback(
    (id: string, field: keyof Omit<Education, 'id'>, value: string) => {
      setEducation(prev =>
        prev.map(e => (e.id === id ? { ...e, [field]: value } : e))
      )
    },
    []
  )

  // Skills
  const handleAddSkill = useCallback(() => {
    const trimmed = skillInput.trim()
    if (!trimmed) return
    if (skills.includes(trimmed)) {
      toast.error('Skill already added')
      return
    }
    setSkills(prev => [...prev, trimmed])
    setSkillInput('')
    toast.success(`Added "${trimmed}"`)
  }, [skillInput, skills])

  const handleRemoveSkill = useCallback((skill: string) => {
    setSkills(prev => prev.filter(s => s !== skill))
  }, [])

  // Certifications
  const handleAddCertification = useCallback(() => {
    setCertifications(prev => [
      ...prev,
      { id: `cert-${Date.now()}`, name: '', issuer: '', year: '' },
    ])
  }, [])

  const handleDeleteCertification = useCallback((id: string) => {
    setCertifications(prev => prev.filter(c => c.id !== id))
  }, [])

  const handleCertChange = useCallback(
    (id: string, field: keyof Omit<Certification, 'id'>, value: string) => {
      setCertifications(prev =>
        prev.map(c => (c.id === id ? { ...c, [field]: value } : c))
      )
    },
    []
  )

  // Projects
  const handleAddProject = useCallback(() => {
    setProjects(prev => [
      ...prev,
      {
        id: `proj-${Date.now()}`,
        name: '',
        description: '',
        technologies: '',
        url: '',
      },
    ])
  }, [])

  const handleDeleteProject = useCallback((id: string) => {
    setProjects(prev => prev.filter(p => p.id !== id))
  }, [])

  const handleProjectChange = useCallback(
    (id: string, field: keyof Omit<Project, 'id'>, value: string) => {
      setProjects(prev =>
        prev.map(p => (p.id === id ? { ...p, [field]: value } : p))
      )
    },
    []
  )

  // AI Summary
  const handleSummaryAI = useCallback(() => {
    setGeneratingSummary(true)
    setTimeout(() => {
      setSummary(
        `Results-driven Senior Software Engineer with 7+ years of experience designing and scaling distributed systems at top-tier companies including Google and Stripe. Expert in full-stack development (React, TypeScript, Go, Python) with a strong track record of leading high-impact engineering teams, reducing latency by 40%, and delivering $200K+ in cost savings through innovative ML-driven optimizations. Passionate about building resilient, high-throughput systems at internet scale.`
      )
      setGeneratingSummary(false)
      toast.success('AI summary generated!')
    }, 1200)
  }, [])

  // ─── Resume data for preview ───────────────────────────────────────────────

  const resumeData = {
    fullName, title, email, phone, location, linkedin, github, website,
    summary, experiences, education, skills, certifications, projects,
    template: selectedTemplate,
  }

  // ─── Render helpers ───────────────────────────────────────────────────────

  const labelCls = 'text-xs font-medium text-slate-400 mb-1 block'
  const inputCls = 'input-premium w-full'

  const SectionHeader = ({
    icon: Icon,
    title,
    action,
  }: {
    icon: React.ElementType
    title: string
    action?: React.ReactNode
  }) => (
    <div className="flex items-center justify-between mb-6">
      <div className="flex items-center gap-3">
        <div className="w-8 h-8 rounded-lg bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center">
          <Icon className="w-4 h-4 text-indigo-400" />
        </div>
        <h2 className="text-base font-semibold text-white">{title}</h2>
      </div>
      {action}
    </div>
  )

  // ─── Tab content renderers ────────────────────────────────────────────────

  const renderPersonal = () => (
    <div>
      <SectionHeader icon={User} title="Personal Information" />
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className={labelCls}>Full Name</label>
            <input className={inputCls} value={fullName} onChange={e => setFullName(e.target.value)} placeholder="John Anderson" />
          </div>
          <div>
            <label className={labelCls}>Professional Title</label>
            <input className={inputCls} value={title} onChange={e => setTitle(e.target.value)} placeholder="Senior Software Engineer" />
          </div>
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className={labelCls}>Email</label>
            <input className={inputCls} type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@email.com" />
          </div>
          <div>
            <label className={labelCls}>Phone</label>
            <input className={inputCls} type="tel" value={phone} onChange={e => setPhone(e.target.value)} placeholder="+1 (555) 000-0000" />
          </div>
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className={labelCls}>Location</label>
            <input className={inputCls} value={location} onChange={e => setLocation(e.target.value)} placeholder="San Francisco, CA" />
          </div>
          <div>
            <label className={labelCls}>LinkedIn</label>
            <input className={inputCls} value={linkedin} onChange={e => setLinkedin(e.target.value)} placeholder="linkedin.com/in/you" />
          </div>
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className={labelCls}>GitHub</label>
            <input className={inputCls} value={github} onChange={e => setGithub(e.target.value)} placeholder="github.com/you" />
          </div>
          <div>
            <label className={labelCls}>Website</label>
            <input className={inputCls} value={website} onChange={e => setWebsite(e.target.value)} placeholder="yoursite.com" />
          </div>
        </div>
        {/* Summary */}
        <div>
          <div className="flex items-center justify-between mb-1">
            <label className={labelCls}>Professional Summary</label>
            <button
              onClick={handleSummaryAI}
              disabled={generatingSummary}
              className="flex items-center gap-1.5 text-xs text-indigo-400 hover:text-indigo-300 transition-colors disabled:opacity-50"
            >
              {generatingSummary ? (
                <>
                  <RotateCcw className="w-3 h-3 animate-spin" />
                  Generating…
                </>
              ) : (
                <>
                  <Sparkles className="w-3 h-3" />
                  AI Generate
                </>
              )}
            </button>
          </div>
          <textarea
            className={`${inputCls} min-h-[100px] resize-none`}
            value={summary}
            onChange={e => setSummary(e.target.value)}
            placeholder="Write a compelling professional summary..."
          />
        </div>
      </div>
    </div>
  )

  const renderExperience = () => (
    <div>
      <SectionHeader
        icon={Briefcase}
        title="Work Experience"
        action={
          <button
            onClick={handleAddExperience}
            className="flex items-center gap-1.5 text-xs font-medium text-indigo-400 hover:text-indigo-300 border border-indigo-500/30 hover:border-indigo-400/50 px-3 py-1.5 rounded-lg transition-all"
          >
            <Plus className="w-3 h-3" />
            Add Experience
          </button>
        }
      />
      <div className="space-y-3">
        {experiences.map(exp => (
          <div key={exp.id} className="glass-card rounded-xl border border-white/5 overflow-hidden">
            {/* Card header */}
            <button
              className="w-full flex items-center justify-between px-4 py-3 hover:bg-white/2 transition-colors"
              onClick={() => setExpandedExp(expandedExp === exp.id ? null : exp.id)}
            >
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-indigo-500/10 flex items-center justify-center text-xs font-bold text-indigo-400">
                  {(exp.company || '?').charAt(0)}
                </div>
                <div className="text-left">
                  <p className="text-sm font-semibold text-white">{exp.company || 'New Company'}</p>
                  <p className="text-xs text-slate-400">{exp.role || 'Role'} · {exp.startDate} – {exp.endDate}</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={e => { e.stopPropagation(); handleDeleteExperience(exp.id) }}
                  className="p-1.5 text-slate-500 hover:text-red-400 transition-colors"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
                <ChevronDown
                  className={`w-4 h-4 text-slate-400 transition-transform duration-200 ${expandedExp === exp.id ? 'rotate-180' : ''}`}
                />
              </div>
            </button>

            {/* Expanded form */}
            <AnimatePresence>
              {expandedExp === exp.id && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.2 }}
                  className="overflow-hidden"
                >
                  <div className="px-4 pb-4 border-t border-white/5 pt-4 space-y-4">
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className={labelCls}>Company</label>
                        <input className={inputCls} value={exp.company} onChange={e => handleExpChange(exp.id, 'company', e.target.value)} placeholder="Google" />
                      </div>
                      <div>
                        <label className={labelCls}>Role / Title</label>
                        <input className={inputCls} value={exp.role} onChange={e => handleExpChange(exp.id, 'role', e.target.value)} placeholder="Software Engineer" />
                      </div>
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className={labelCls}>Start Date</label>
                        <input className={inputCls} value={exp.startDate} onChange={e => handleExpChange(exp.id, 'startDate', e.target.value)} placeholder="Jan 2022" />
                      </div>
                      <div>
                        <label className={labelCls}>End Date</label>
                        <input className={inputCls} value={exp.endDate} onChange={e => handleExpChange(exp.id, 'endDate', e.target.value)} placeholder="Present" />
                      </div>
                    </div>

                    {/* Bullets */}
                    <div>
                      <label className={labelCls}>Key Achievements / Responsibilities</label>
                      <div className="space-y-2">
                        {exp.bullets.map((bullet, idx) => {
                          const bulletKey = `${exp.id}-${idx}`
                          const isRewriting = rewritingBullet === bulletKey
                          return (
                            <div key={idx} className="flex gap-2 items-start">
                              <div className="flex-1 relative">
                                <textarea
                                  className={`${inputCls} min-h-[60px] resize-none pr-10`}
                                  value={bullet}
                                  onChange={e => handleBulletChange(exp.id, idx, e.target.value)}
                                  placeholder="Describe your achievement with metrics..."
                                  disabled={isRewriting}
                                />
                                {isRewriting && (
                                  <div className="absolute inset-0 rounded-lg bg-indigo-500/10 flex items-center justify-center">
                                    <div className="flex items-center gap-2 text-xs text-indigo-400">
                                      <RotateCcw className="w-3.5 h-3.5 animate-spin" />
                                      AI rewriting…
                                    </div>
                                  </div>
                                )}
                              </div>
                              <div className="flex flex-col gap-1.5 mt-1">
                                <button
                                  onClick={() => handleAIRewriteBullet(exp.id, idx)}
                                  disabled={isRewriting}
                                  title="AI Rewrite (STAR method)"
                                  className="p-1.5 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 hover:bg-indigo-500/20 transition-all disabled:opacity-40"
                                >
                                  <Sparkles className="w-3.5 h-3.5" />
                                </button>
                                <button
                                  onClick={() => handleDeleteBullet(exp.id, idx)}
                                  title="Remove bullet"
                                  className="p-1.5 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400 hover:bg-red-500/20 transition-all"
                                >
                                  <X className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            </div>
                          )
                        })}
                      </div>
                      <button
                        onClick={() => handleAddBullet(exp.id)}
                        className="mt-2 flex items-center gap-1.5 text-xs text-slate-400 hover:text-slate-200 transition-colors"
                      >
                        <Plus className="w-3 h-3" />
                        Add Bullet
                      </button>
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        ))}
      </div>
    </div>
  )

  const renderEducation = () => (
    <div>
      <SectionHeader
        icon={GraduationCap}
        title="Education"
        action={
          <button
            onClick={handleAddEducation}
            className="flex items-center gap-1.5 text-xs font-medium text-indigo-400 hover:text-indigo-300 border border-indigo-500/30 hover:border-indigo-400/50 px-3 py-1.5 rounded-lg transition-all"
          >
            <Plus className="w-3 h-3" />
            Add Education
          </button>
        }
      />
      <div className="space-y-4">
        {education.map(edu => (
          <div key={edu.id} className="glass-card p-4 rounded-xl border border-white/5 space-y-4">
            <div className="flex justify-between items-center">
              <p className="text-sm font-semibold text-white">{edu.school || 'New School'}</p>
              <button onClick={() => handleDeleteEducation(edu.id)} className="p-1.5 text-slate-500 hover:text-red-400 transition-colors">
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={labelCls}>School / University</label>
                <input className={inputCls} value={edu.school} onChange={e => handleEduChange(edu.id, 'school', e.target.value)} placeholder="Stanford University" />
              </div>
              <div>
                <label className={labelCls}>Degree</label>
                <input className={inputCls} value={edu.degree} onChange={e => handleEduChange(edu.id, 'degree', e.target.value)} placeholder="B.S." />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={labelCls}>Field of Study</label>
                <input className={inputCls} value={edu.field} onChange={e => handleEduChange(edu.id, 'field', e.target.value)} placeholder="Computer Science" />
              </div>
              <div>
                <label className={labelCls}>GPA (optional)</label>
                <input className={inputCls} value={edu.gpa} onChange={e => handleEduChange(edu.id, 'gpa', e.target.value)} placeholder="3.8" />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={labelCls}>Start Year</label>
                <input className={inputCls} value={edu.startYear} onChange={e => handleEduChange(edu.id, 'startYear', e.target.value)} placeholder="2016" />
              </div>
              <div>
                <label className={labelCls}>End Year</label>
                <input className={inputCls} value={edu.endYear} onChange={e => handleEduChange(edu.id, 'endYear', e.target.value)} placeholder="2020" />
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )

  const SKILL_CATEGORIES: Record<string, string[]> = {
    Frontend: ['React', 'TypeScript', 'Vue', 'Angular', 'Next.js', 'CSS', 'HTML'],
    Backend: ['Node.js', 'Python', 'Go', 'Java', 'REST APIs', 'GraphQL', 'FastAPI'],
    DevOps: ['Docker', 'Kubernetes', 'AWS', 'GCP', 'Terraform', 'CI/CD'],
    Database: ['PostgreSQL', 'Redis', 'MongoDB', 'MySQL', 'Elasticsearch'],
    Other: ['System Design', 'Agile', 'ML', 'LLMs'],
  }

  const renderSkills = () => {
    const grouped: Record<string, string[]> = {}
    skills.forEach(skill => {
      let found = false
      for (const [cat, list] of Object.entries(SKILL_CATEGORIES)) {
        if (list.includes(skill)) {
          grouped[cat] = [...(grouped[cat] || []), skill]
          found = true
          break
        }
      }
      if (!found) {
        grouped['Other'] = [...(grouped['Other'] || []), skill]
      }
    })

    return (
      <div>
        <SectionHeader icon={Wrench} title="Skills & Technologies" />

        {/* Add skill input */}
        <div className="flex gap-2 mb-6">
          <input
            className={`${inputCls} flex-1`}
            value={skillInput}
            onChange={e => setSkillInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleAddSkill()}
            placeholder="Add a skill (press Enter or click Add)"
          />
          <button
            onClick={handleAddSkill}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium rounded-lg transition-colors flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" />
            Add
          </button>
        </div>

        {/* All skills chips */}
        <div className="flex flex-wrap gap-2 mb-6">
          {skills.map(skill => (
            <span
              key={skill}
              className="skill-tag flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-indigo-500/10 border border-indigo-500/20 text-indigo-300 rounded-full hover:bg-indigo-500/20 transition-all group"
            >
              {skill}
              <button
                onClick={() => handleRemoveSkill(skill)}
                className="text-indigo-400/50 hover:text-red-400 transition-colors"
              >
                <X className="w-3 h-3" />
              </button>
            </span>
          ))}
        </div>

        {/* Grouped by category */}
        <div className="space-y-4">
          {Object.entries(grouped).map(([cat, catSkills]) => (
            catSkills.length > 0 && (
              <div key={cat}>
                <p className="text-xs font-medium text-slate-500 uppercase tracking-wider mb-2">{cat}</p>
                <div className="flex flex-wrap gap-2">
                  {catSkills.map(skill => (
                    <span
                      key={skill}
                      className="px-2.5 py-1 text-xs rounded-full border"
                      style={{
                        background:
                          cat === 'Frontend' ? 'rgba(99,102,241,0.08)' :
                          cat === 'Backend' ? 'rgba(34,211,238,0.08)' :
                          cat === 'DevOps' ? 'rgba(251,146,60,0.08)' :
                          cat === 'Database' ? 'rgba(52,211,153,0.08)' :
                          'rgba(167,139,250,0.08)',
                        borderColor:
                          cat === 'Frontend' ? 'rgba(99,102,241,0.3)' :
                          cat === 'Backend' ? 'rgba(34,211,238,0.3)' :
                          cat === 'DevOps' ? 'rgba(251,146,60,0.3)' :
                          cat === 'Database' ? 'rgba(52,211,153,0.3)' :
                          'rgba(167,139,250,0.3)',
                        color:
                          cat === 'Frontend' ? '#818cf8' :
                          cat === 'Backend' ? '#22d3ee' :
                          cat === 'DevOps' ? '#fb923c' :
                          cat === 'Database' ? '#34d399' :
                          '#a78bfa',
                      }}
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              </div>
            )
          ))}
        </div>
      </div>
    )
  }

  const renderCertifications = () => (
    <div>
      <SectionHeader
        icon={Award}
        title="Certifications"
        action={
          <button
            onClick={handleAddCertification}
            className="flex items-center gap-1.5 text-xs font-medium text-indigo-400 hover:text-indigo-300 border border-indigo-500/30 hover:border-indigo-400/50 px-3 py-1.5 rounded-lg transition-all"
          >
            <Plus className="w-3 h-3" />
            Add Certification
          </button>
        }
      />
      <div className="space-y-4">
        {certifications.map(cert => (
          <div key={cert.id} className="glass-card p-4 rounded-xl border border-white/5 space-y-4">
            <div className="flex justify-between items-center">
              <p className="text-sm font-semibold text-white">{cert.name || 'New Certification'}</p>
              <button onClick={() => handleDeleteCertification(cert.id)} className="p-1.5 text-slate-500 hover:text-red-400 transition-colors">
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={labelCls}>Certification Name</label>
                <input className={inputCls} value={cert.name} onChange={e => handleCertChange(cert.id, 'name', e.target.value)} placeholder="AWS Solutions Architect" />
              </div>
              <div>
                <label className={labelCls}>Issuing Organization</label>
                <input className={inputCls} value={cert.issuer} onChange={e => handleCertChange(cert.id, 'issuer', e.target.value)} placeholder="Amazon Web Services" />
              </div>
            </div>
            <div>
              <label className={labelCls}>Year</label>
              <input className={inputCls} value={cert.year} onChange={e => handleCertChange(cert.id, 'year', e.target.value)} placeholder="2023" style={{ maxWidth: 120 }} />
            </div>
          </div>
        ))}
        {certifications.length === 0 && (
          <div className="text-center py-10 text-slate-500 text-sm">
            No certifications yet. Click 'Add Certification' to get started.
          </div>
        )}
      </div>
    </div>
  )

  const renderProjects = () => (
    <div>
      <SectionHeader
        icon={Code}
        title="Projects"
        action={
          <button
            onClick={handleAddProject}
            className="flex items-center gap-1.5 text-xs font-medium text-indigo-400 hover:text-indigo-300 border border-indigo-500/30 hover:border-indigo-400/50 px-3 py-1.5 rounded-lg transition-all"
          >
            <Plus className="w-3 h-3" />
            Add Project
          </button>
        }
      />
      <div className="space-y-4">
        {projects.map(proj => (
          <div key={proj.id} className="glass-card p-4 rounded-xl border border-white/5 space-y-4">
            <div className="flex justify-between items-center">
              <p className="text-sm font-semibold text-white">{proj.name || 'New Project'}</p>
              <button onClick={() => handleDeleteProject(proj.id)} className="p-1.5 text-slate-500 hover:text-red-400 transition-colors">
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={labelCls}>Project Name</label>
                <input className={inputCls} value={proj.name} onChange={e => handleProjectChange(proj.id, 'name', e.target.value)} placeholder="ResumeAI Platform" />
              </div>
              <div>
                <label className={labelCls}>Technologies</label>
                <input className={inputCls} value={proj.technologies} onChange={e => handleProjectChange(proj.id, 'technologies', e.target.value)} placeholder="React, Node.js, PostgreSQL" />
              </div>
            </div>
            <div>
              <label className={labelCls}>Project URL (optional)</label>
              <input className={inputCls} value={proj.url} onChange={e => handleProjectChange(proj.id, 'url', e.target.value)} placeholder="github.com/you/project" />
            </div>
            <div>
              <label className={labelCls}>Description</label>
              <textarea
                className={`${inputCls} min-h-[72px] resize-none`}
                value={proj.description}
                onChange={e => handleProjectChange(proj.id, 'description', e.target.value)}
                placeholder="Describe what you built, the problem it solved, and the impact..."
              />
            </div>
          </div>
        ))}
        {projects.length === 0 && (
          <div className="text-center py-10 text-slate-500 text-sm">
            No projects yet. Click 'Add Project' to get started.
          </div>
        )}
      </div>
    </div>
  )

  const renderTabContent = () => {
    switch (activeTab) {
      case 'personal': return renderPersonal()
      case 'experience': return renderExperience()
      case 'education': return renderEducation()
      case 'skills': return renderSkills()
      case 'certifications': return renderCertifications()
      case 'projects': return renderProjects()
      default: return null
    }
  }

  // ─── JSX ──────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col h-screen bg-[#07070e] overflow-hidden">

      {/* ── HEADER BAR ──────────────────────────────────────────────────── */}
      <header className="h-14 flex-shrink-0 glass-nav border-b border-white/5 flex items-center justify-between px-4 gap-4 z-30">
        {/* Left */}
        <div className="flex items-center gap-3 min-w-0">
          <Link
            to="/dashboard"
            className="flex items-center gap-1.5 text-slate-400 hover:text-white transition-colors text-sm"
          >
            <ChevronLeft className="w-4 h-4" />
            <span className="hidden sm:inline">Back</span>
          </Link>
          <div className="h-4 w-px bg-white/10" />
          <span className="text-sm font-medium text-white hidden md:inline whitespace-nowrap">Resume Editor</span>
          <div className="h-4 w-px bg-white/10 hidden md:block" />
          {/* Template selector */}
          <div className="relative hidden sm:block">
            <select
              value={selectedTemplate}
              onChange={e => setSelectedTemplate(e.target.value)}
              className="appearance-none bg-white/5 border border-white/10 text-slate-300 text-xs rounded-lg pl-3 pr-7 py-1.5 focus:outline-none focus:border-indigo-500/50 cursor-pointer hover:bg-white/8 transition-colors"
            >
              <option value="modern">Modern</option>
              <option value="classic">Classic</option>
              <option value="ats-friendly">ATS-Friendly</option>
              <option value="creative">Creative</option>
              <option value="professional">Professional</option>
              <option value="tech">Tech</option>
              <option value="academic">Academic</option>
              <option value="startup">Startup</option>
              <option value="elegant">Elegant</option>
              <option value="bold">Bold</option>
            </select>
            <ChevronDown className="w-3 h-3 text-slate-400 absolute right-2 top-1/2 -translate-y-1/2 pointer-events-none" />
          </div>
        </div>

        {/* Center – resume title */}
        <div className="flex-1 flex justify-center max-w-xs">
          <input
            value={resumeTitle}
            onChange={e => setResumeTitle(e.target.value)}
            className="bg-transparent border-b border-white/10 focus:border-indigo-400 text-sm text-center text-white placeholder-slate-500 outline-none transition-colors w-full py-0.5"
            placeholder="Resume Title"
          />
        </div>

        {/* Right */}
        <div className="flex items-center gap-2">
          {/* AI Panel toggle */}
          <button
            onClick={() => setShowAIPanel(v => !v)}
            className={`flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg border transition-all ${
              showAIPanel
                ? 'bg-indigo-600 border-indigo-500 text-white'
                : 'bg-white/5 border-white/10 text-slate-300 hover:bg-white/8'
            }`}
          >
            <Zap className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">AI Assistant</span>
          </button>

          {/* ATS Score badge */}
          <div className="flex items-center gap-1.5 px-3 py-1.5 bg-white/5 border border-white/10 rounded-lg">
            <div
              className="w-2 h-2 rounded-full"
              style={{ background: atsScore >= 80 ? '#34d399' : atsScore >= 60 ? '#fbbf24' : '#f87171' }}
            />
            <span className="text-xs font-semibold text-white">{atsScore}%</span>
            <span className="text-xs text-slate-400 hidden sm:inline">ATS</span>
          </div>

          {/* Import from LinkedIn */}
          <button
            onClick={handleLinkedInImport}
            className="flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 bg-[#0077b5]/20 hover:bg-[#0077b5]/30 border border-[#0077b5]/50 text-white rounded-lg transition-all"
          >
            <Linkedin className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Import LinkedIn</span>
          </button>

          {/* Upload Old Resume */}
          <label className="flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 bg-white/5 border border-white/10 text-slate-300 hover:bg-white/8 rounded-lg transition-all cursor-pointer">
            <Upload className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Upload PDF</span>
            <input type="file" accept="application/pdf" className="hidden" onChange={handleFileUpload} />
          </label>

          {/* Save */}
          <button
            onClick={handleSave}
            className="flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 bg-white/5 border border-white/10 text-slate-300 hover:bg-white/8 rounded-lg transition-all"
          >
            <Save className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Save</span>
          </button>

          {/* Export DOCX */}
          <button
            onClick={handleExportDocx}
            className="flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg transition-all shadow-lg shadow-blue-500/20"
          >
            <FileText className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Export DOCX</span>
          </button>

          {/* Export */}
          <button
            onClick={handleExport}
            className="flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition-all shadow-lg shadow-indigo-500/20"
          >
            <Download className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Export PDF</span>
          </button>
        </div>
      </header>

      {/* ── MAIN 3-COLUMN LAYOUT ─────────────────────────────────────────── */}
      <div className="flex flex-1 overflow-hidden">

        {/* ── COLUMN 1: SECTION ICON TABS ─────────────────────────────── */}
        <aside className="w-14 flex-shrink-0 bg-[#0b0b14] border-r border-white/5 flex flex-col items-center py-3 gap-1 z-10">
          {TABS.map(tab => {
            const Icon = tab.icon
            const isActive = activeTab === tab.id
            return (
              <div key={tab.id} className="relative group">
                <button
                  onClick={() => setActiveTab(tab.id)}
                  className={`w-10 h-10 rounded-xl flex items-center justify-center transition-all ${
                    isActive
                      ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-500/30'
                      : 'text-slate-500 hover:text-slate-300 hover:bg-white/5'
                  }`}
                >
                  <Icon className="w-4.5 h-4.5" style={{ width: 18, height: 18 }} />
                </button>
                {/* Tooltip */}
                <div className="absolute left-12 top-1/2 -translate-y-1/2 pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity z-50">
                  <div className="bg-slate-800 border border-white/10 text-white text-xs font-medium px-2.5 py-1.5 rounded-lg whitespace-nowrap shadow-xl">
                    {tab.label}
                    <div className="absolute right-full top-1/2 -translate-y-1/2 border-4 border-transparent border-r-slate-800" />
                  </div>
                </div>
              </div>
            )
          })}
        </aside>

        {/* ── COLUMN 2: FORM PANEL ─────────────────────────────────────── */}
        <main className="flex-1 overflow-y-auto border-r border-white/5">
          <div className="max-w-2xl mx-auto p-6">
            <AnimatePresence mode="wait">
              <motion.div
                key={activeTab}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.18 }}
              >
                {renderTabContent()}
              </motion.div>
            </AnimatePresence>
          </div>
        </main>

        {/* ── COLUMN 3: PREVIEW + ATS PANEL ───────────────────────────── */}
        <aside className="w-[440px] flex-shrink-0 flex flex-col bg-slate-900/30 overflow-hidden">

          {/* Live Preview */}
          <div className="flex-1 overflow-y-auto">
            <div className="flex items-center justify-between px-4 py-3 border-b border-white/5">
              <div className="flex items-center gap-2">
                <Eye className="w-4 h-4 text-slate-400" />
                <span className="text-sm font-medium text-white">Live Preview</span>
              </div>
              <span className="text-xs px-2 py-0.5 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 capitalize">
                {selectedTemplate}
              </span>
            </div>

            {/* Scale-down preview container */}
            <div className="p-4">
              <div
                className="relative overflow-hidden rounded-xl border border-white/8 shadow-2xl bg-white"
                style={{ aspectRatio: '8.5/11' }}
              >
                <div
                  className="absolute inset-0 origin-top-left"
                  style={{ transform: 'scale(0.45)', width: '222%', height: '222%' }}
                >
                  <ResumePreview resumeData={resumeData} />
                </div>
              </div>
            </div>
          </div>

          {/* ATS Score Panel */}
          <div className="border-t border-white/5 flex-shrink-0">
            {/* Toggle */}
            <button
              onClick={() => setShowATSPanel(v => !v)}
              className="w-full flex items-center justify-between px-4 py-3 hover:bg-white/3 transition-colors"
            >
              <div className="flex items-center gap-2">
                <SlidersHorizontal className="w-4 h-4 text-indigo-400" />
                <span className="text-sm font-semibold text-white">ATS Score</span>
                <span
                  className="text-xs font-bold px-2 py-0.5 rounded-full"
                  style={{
                    background: atsScore >= 80 ? 'rgba(52,211,153,0.1)' : atsScore >= 60 ? 'rgba(251,191,36,0.1)' : 'rgba(248,113,113,0.1)',
                    color: atsScore >= 80 ? '#34d399' : atsScore >= 60 ? '#fbbf24' : '#f87171',
                    border: `1px solid ${atsScore >= 80 ? 'rgba(52,211,153,0.3)' : atsScore >= 60 ? 'rgba(251,191,36,0.3)' : 'rgba(248,113,113,0.3)'}`,
                  }}
                >
                  {atsScore}%
                </span>
              </div>
              <ChevronDown
                className={`w-4 h-4 text-slate-400 transition-transform duration-200 ${showATSPanel ? 'rotate-180' : ''}`}
              />
            </button>

            <AnimatePresence>
              {showATSPanel && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.2 }}
                  className="overflow-hidden"
                >
                  <div className="px-4 pb-4 space-y-4">
                    {/* Score ring + metrics */}
                    <div className="flex gap-4 items-center">
                      <ATSScoreRing score={atsScore} size={100} />
                      <div className="flex-1 space-y-2">
                        {ATS_METRICS.map(m => (
                          <div key={m.label}>
                            <div className="flex justify-between mb-0.5">
                              <span className="text-xs text-slate-400">{m.label}</span>
                              <span className="text-xs font-semibold text-white">{m.value}%</span>
                            </div>
                            <Progress value={m.value} color={m.color} />
                          </div>
                        ))}
                      </div>
                    </div>

                    {/* Tips */}
                    <div className="space-y-2">
                      <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">Quick Tips</p>
                      {ATS_TIPS.map((tip, i) => {
                        const TipIcon = tip.icon
                        return (
                          <div key={i} className="flex items-start gap-2.5 p-2.5 rounded-lg bg-white/3 border border-white/5">
                            <TipIcon className="w-3.5 h-3.5 text-indigo-400 mt-0.5 flex-shrink-0" />
                            <p className="text-xs text-slate-300 leading-relaxed">{tip.text}</p>
                          </div>
                        )
                      })}
                    </div>

                    {/* Full analysis CTA */}
                    <Link
                      to="/ats"
                      className="w-full flex items-center justify-center gap-2 py-2 px-4 bg-indigo-600/20 hover:bg-indigo-600/30 border border-indigo-500/30 hover:border-indigo-400/50 text-indigo-300 text-sm font-medium rounded-lg transition-all"
                    >
                      <Target className="w-4 h-4" />
                      Full ATS Analysis
                    </Link>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </aside>
      </div>

      {/* ── AI SUGGESTION PANEL (Drawer) ────────────────────────────────── */}
      <AISuggestionPanel
        isOpen={showAIPanel}
        onClose={() => setShowAIPanel(false)}
      />
    </div>
  )
}
