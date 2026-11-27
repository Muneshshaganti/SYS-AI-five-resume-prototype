import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useNavigate } from 'react-router-dom'
import {
  Eye,
  Star,
  Download,
  CheckCircle,
  Filter,
  Search,
  LayoutTemplate,
  Sparkles,
  ChevronRight,
} from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'
import Badge from '../../components/ui/Badge.tsx'
import Button from '../../components/ui/Button.tsx'
import Modal from '../../components/ui/Modal.tsx'
import toast from 'react-hot-toast'
import axios from 'axios'
import { downloadBase64File } from '../../lib/utils.ts'
import { FileText } from 'lucide-react'

const API_BASE = 'http://127.0.0.1:8000/api/v1'
// ─── Types ────────────────────────────────────────────────────────────────────

interface Template {
  id: number
  name: string
  category: string
  rating: number
  downloads: number
  isPro: boolean
  description: string
  colors: [string, string]
  backendName: string
}

// ─── Data ─────────────────────────────────────────────────────────────────────

const TEMPLATES: Template[] = [
  {
    id: 1,
    name: 'Modern',
    category: 'Modern',
    rating: 4.9,
    downloads: 2840,
    isPro: false,
    description: 'Clean, minimal design with subtle gradients',
    colors: ['#6366f1', '#a855f7'],
    backendName: 'modern'
  },
  {
    id: 2,
    name: 'Executive',
    category: 'Classic',
    rating: 4.8,
    downloads: 1920,
    isPro: true,
    description: 'Traditional layout trusted by Fortune 500 recruiters',
    colors: ['#1e293b', '#475569'],
    backendName: 'executive'
  },
  {
    id: 3,
    name: 'Minimal',
    category: 'ATS-Friendly',
    rating: 5.0,
    downloads: 3200,
    isPro: false,
    description: 'Optimized to pass every ATS parser',
    colors: ['#14b8a6', '#0ea5e9'],
    backendName: 'minimal'
  },
  {
    id: 4,
    name: 'Professional',
    category: 'Classic',
    rating: 4.6,
    downloads: 1350,
    isPro: false,
    description: 'Professional and understated for corporate roles',
    colors: ['#64748b', '#94a3b8'],
    backendName: 'professional'
  },
  {
    id: 5,
    name: 'Creative',
    category: 'Creative',
    rating: 4.7,
    downloads: 1540,
    isPro: true,
    description: 'Stand out with a striking visual design',
    colors: ['#ec4899', '#f59e0b'],
    backendName: 'creative'
  },
  {
    id: 6,
    name: 'Tech',
    category: 'Modern',
    rating: 4.8,
    downloads: 2100,
    isPro: true,
    description: 'Two-column layout emphasizing technical skills and projects',
    colors: ['#22c55e', '#3b82f6'],
    backendName: 'tech'
  },
  {
    id: 7,
    name: 'Academic',
    category: 'Classic',
    rating: 4.5,
    downloads: 850,
    isPro: false,
    description: 'Traditional layout prioritizing education and research',
    colors: ['#8b5cf6', '#10b981'],
    backendName: 'academic'
  },
  {
    id: 8,
    name: 'Startup',
    category: 'Creative',
    rating: 4.9,
    downloads: 3400,
    isPro: true,
    description: 'Modern, colorful layout for dynamic tech companies',
    colors: ['#f43f5e', '#facc15'],
    backendName: 'startup'
  },
  {
    id: 9,
    name: 'Elegant',
    category: 'Classic',
    rating: 4.7,
    downloads: 1200,
    isPro: true,
    description: 'Highly professional, serif fonts, minimalist spacing',
    colors: ['#0f172a', '#64748b'],
    backendName: 'elegant'
  },
  {
    id: 10,
    name: 'Bold',
    category: 'Creative',
    rating: 4.6,
    downloads: 1900,
    isPro: false,
    description: 'Strong typography and high contrast for creative roles',
    colors: ['#000000', '#ef4444'],
    backendName: 'bold'
  }
]

const CATEGORIES = ['All', 'Modern', 'Classic', 'ATS-Friendly', 'Creative', 'Executive']

// ─── Skeleton Resume SVG inside thumbnail ─────────────────────────────────────

const SkeletonResume: React.FC<{ colors: [string, string] }> = ({ colors }) => (
  <div
    style={{
      background: `linear-gradient(135deg, ${colors[0]}22 0%, ${colors[1]}22 100%)`,
      height: '100%',
      width: '100%',
      padding: '18px 16px',
      display: 'flex',
      flexDirection: 'column',
      gap: '10px',
      position: 'relative',
      overflow: 'hidden',
    }}
  >
    {/* Header band */}
    <div
      style={{
        height: '38px',
        borderRadius: '6px',
        background: `linear-gradient(90deg, ${colors[0]}, ${colors[1]})`,
        opacity: 0.9,
      }}
    />
    {/* Name skeleton */}
    <div style={{ display: 'flex', flexDirection: 'column', gap: '5px' }}>
      <div
        style={{
          height: '8px',
          width: '60%',
          borderRadius: '4px',
          background: `${colors[0]}88`,
        }}
      />
      <div
        style={{
          height: '6px',
          width: '40%',
          borderRadius: '4px',
          background: `${colors[1]}66`,
        }}
      />
    </div>
    {/* Section divider */}
    <div
      style={{
        height: '1px',
        background: `linear-gradient(90deg, ${colors[0]}44, transparent)`,
        marginTop: '2px',
      }}
    />
    {/* Content lines */}
    {[90, 75, 85, 60, 80, 55, 70].map((w, i) => (
      <div
        key={i}
        style={{
          height: '5px',
          width: `${w}%`,
          borderRadius: '4px',
          background: i % 3 === 0 ? `${colors[0]}55` : `${colors[1]}33`,
        }}
      />
    ))}
    {/* Decorative circle */}
    <div
      style={{
        position: 'absolute',
        bottom: '-20px',
        right: '-20px',
        width: '80px',
        height: '80px',
        borderRadius: '50%',
        background: `radial-gradient(circle, ${colors[1]}44, transparent)`,
      }}
    />
  </div>
)

// ─── Template Card ─────────────────────────────────────────────────────────────

interface TemplateCardProps {
  template: Template
  index: number
  onPreview: (t: Template) => void
  onUse: (t: Template) => void
}

const TemplateCard: React.FC<TemplateCardProps> = ({ template, index, onPreview, onUse }) => {
  const [hovered, setHovered] = useState(false)

  return (
    <motion.div
      className="template-card"
      initial={{ opacity: 0, y: 24 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.95 }}
      transition={{ duration: 0.35, delay: index * 0.06, ease: 'easeOut' }}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      {/* Thumbnail */}
      <div className="template-thumb">
        <SkeletonResume colors={template.colors} />

        {/* PRO badge */}
        {template.isPro && (
          <div className="template-pro-badge">
            <Sparkles size={10} />
            PRO
          </div>
        )}

        {/* Hover overlay */}
        <AnimatePresence>
          {hovered && (
            <motion.div
              className="template-card-overlay"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
            >
              <button
                className="overlay-btn overlay-btn-ghost"
                onClick={() => onPreview(template)}
              >
                <Eye size={16} />
                Preview
              </button>
              <button
                className="overlay-btn overlay-btn-primary"
                onClick={() => onUse(template)}
              >
                <CheckCircle size={16} />
                Use Template
              </button>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Info */}
      <div className="template-info">
        <div className="template-meta-row">
          <span className="template-name">{template.name}</span>
          <Badge variant="outline" size="sm">
            {template.category}
          </Badge>
        </div>
        <p className="template-desc">{template.description}</p>
        <div className="template-stats-row">
          <span className="template-rating">
            <Star size={13} fill="#f59e0b" stroke="#f59e0b" />
            {template.rating.toFixed(1)}
          </span>
          <span className="template-downloads">
            <Download size={13} />
            {template.downloads.toLocaleString()}
          </span>
        </div>
        <button
          className="template-use-btn"
          style={{ background: `linear-gradient(90deg, ${template.colors[0]}, ${template.colors[1]})` }}
          onClick={() => onUse(template)}
        >
          Use Template
          <ChevronRight size={15} />
        </button>
      </div>
    </motion.div>
  )
}

// ─── Preview Modal Content ─────────────────────────────────────────────────────

interface PreviewModalProps {
  template: Template
  onUse: (t: Template) => void
}

const PreviewModalContent: React.FC<PreviewModalProps> = ({ template, onUse }) => {
  const handleExportPDF = async () => {
    try {
      toast.loading('Exporting to PDF...', { id: 'pdf-export' })
      const res = await axios.get(`${API_BASE}/export/123e4567-e89b-12d3-a456-426614174000/pdf?template=${template.backendName}`)
      downloadBase64File(res.data.data.content_base64, res.data.data.filename, 'application/pdf')
      toast.success('PDF Exported!', { id: 'pdf-export' })
    } catch (e) {
      toast.error('Failed to export PDF', { id: 'pdf-export' })
    }
  }

  const handleExportDOCX = async () => {
    try {
      toast.loading('Exporting to DOCX...', { id: 'docx-export' })
      const res = await axios.get(`${API_BASE}/export/123e4567-e89b-12d3-a456-426614174000/docx?template=${template.backendName}`)
      downloadBase64File(res.data.data.content_base64, res.data.data.filename, 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
      toast.success('DOCX Exported!', { id: 'docx-export' })
    } catch (e) {
      toast.error('Failed to export DOCX', { id: 'docx-export' })
    }
  }

  return (
    <div className="preview-modal-body">
      <div className="preview-thumb-large">
        <SkeletonResume colors={template.colors} />
      </div>
      <div className="preview-details">
        <div className="preview-header">
          <div>
            <h2 className="preview-title">{template.name}</h2>
            <p className="preview-desc">{template.description}</p>
          </div>
          {template.isPro && (
            <div className="preview-pro-badge">
              <Sparkles size={13} />
              PRO
            </div>
          )}
        </div>
        <div className="preview-stats">
          <div className="preview-stat">
            <Star size={16} fill="#f59e0b" stroke="#f59e0b" />
            <span>{template.rating.toFixed(1)} Rating</span>
          </div>
          <div className="preview-stat">
            <Download size={16} />
            <span>{template.downloads.toLocaleString()} Downloads</span>
          </div>
          <div className="preview-stat">
            <Badge variant="outline">{template.category}</Badge>
          </div>
        </div>
        <div className="preview-color-dots">
          {template.colors.map((c, i) => (
            <span key={i} className="color-dot" style={{ background: c }} title={c} />
          ))}
          <span className="color-label">Color Palette</span>
        </div>
        <button
          className="preview-use-btn"
          style={{ background: `linear-gradient(90deg, ${template.colors[0]}, ${template.colors[1]})` }}
          onClick={() => onUse(template)}
        >
          <CheckCircle size={17} />
          Use This Template
        </button>
        <div style={{ display: 'flex', gap: '10px', marginTop: '10px' }}>
          <button
            className="preview-use-btn"
            style={{ flex: 1, background: '#1e293b', border: '1px solid #334155' }}
            onClick={handleExportPDF}
          >
            <Download size={17} />
            Download PDF
          </button>
          <button
            className="preview-use-btn"
            style={{ flex: 1, background: '#1e293b', border: '1px solid #334155' }}
            onClick={handleExportDOCX}
          >
            <FileText size={17} />
            Download DOCX
          </button>
        </div>
      </div>
    </div>
  )
}

// ─── Main Component ────────────────────────────────────────────────────────────

export default function Templates() {
  const navigate = useNavigate()
  const [searchQuery, setSearchQuery] = useState('')
  const [activeCategory, setActiveCategory] = useState('All')
  const [previewTemplate, setPreviewTemplate] = useState<Template | null>(null)

  const filtered = TEMPLATES.filter((t) => {
    const matchesCategory = activeCategory === 'All' || t.category === activeCategory
    const matchesSearch = t.name.toLowerCase().includes(searchQuery.toLowerCase())
    return matchesCategory && matchesSearch
  })

  const handleUse = (template: Template) => {
    toast.success(`"${template.name}" template applied!`, {
      icon: '🎨',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
    navigate(`/builder?template=${template.backendName}`)
  }

  const handleRequestTemplate = () => {
    toast("Request submitted! We'll notify you when it's ready.", {
      icon: '📨',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
  }

  return (
    <AppLayout>
      <div className="templates-page">
        <style>{`
          /* ── Page ── */
          .templates-page {
            min-height: 100vh;
            padding: 32px 40px 64px;
            background: transparent;
            font-family: 'Inter', sans-serif;
          }

          /* ── Header ── */
          .tpl-header {
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 20px;
            margin-bottom: 36px;
          }
          .tpl-header-left {}
          .tpl-title-row {
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 6px;
          }
          .tpl-icon-wrap {
            width: 44px;
            height: 44px;
            border-radius: 12px;
            background: linear-gradient(135deg, #6366f1, #a855f7);
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 4px 15px #6366f144;
          }
          .tpl-page-title {
            font-size: 28px;
            font-weight: 800;
            color: #f1f5f9;
            letter-spacing: -0.5px;
            margin: 0;
          }
          .tpl-subtitle {
            font-size: 14px;
            color: #94a3b8;
            margin: 0;
          }
          .tpl-stats {
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
          }
          .tpl-stat-pill {
            display: flex;
            align-items: center;
            gap: 6px;
            background: #1e293b;
            border: 1px solid #334155;
            border-radius: 100px;
            padding: 6px 14px;
            font-size: 13px;
            font-weight: 600;
            color: #a5b4fc;
          }

          /* ── Filter Bar ── */
          .tpl-filter-bar {
            display: flex;
            align-items: center;
            gap: 14px;
            flex-wrap: wrap;
            margin-bottom: 32px;
          }
          .tpl-search-wrap {
            position: relative;
            flex: 1;
            min-width: 200px;
            max-width: 320px;
          }
          .tpl-search-icon {
            position: absolute;
            left: 12px;
            top: 50%;
            transform: translateY(-50%);
            color: #64748b;
          }
          .tpl-search-input {
            width: 100%;
            background: #1e293b;
            border: 1px solid #334155;
            border-radius: 10px;
            padding: 9px 14px 9px 38px;
            font-size: 14px;
            color: #f1f5f9;
            outline: none;
            transition: border-color 0.2s;
            box-sizing: border-box;
          }
          .tpl-search-input::placeholder { color: #64748b; }
          .tpl-search-input:focus { border-color: #6366f1; }

          .tpl-category-pills {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            align-items: center;
          }
          .tpl-filter-label {
            color: #64748b;
            font-size: 13px;
            display: flex;
            align-items: center;
            gap: 5px;
          }
          .tpl-cat-pill {
            background: #1e293b;
            border: 1px solid #334155;
            border-radius: 100px;
            padding: 6px 16px;
            font-size: 13px;
            font-weight: 500;
            color: #94a3b8;
            cursor: pointer;
            transition: all 0.2s;
          }
          .tpl-cat-pill:hover {
            border-color: #6366f1;
            color: #a5b4fc;
          }
          .tpl-cat-pill.active {
            background: linear-gradient(90deg, #6366f1, #a855f7);
            border-color: transparent;
            color: #fff;
            box-shadow: 0 2px 12px #6366f155;
          }

          /* ── Grid ── */
          .tpl-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 24px;
            margin-bottom: 56px;
          }

          /* ── Template Card ── */
          .template-card {
            background: #0f172a;
            border: 1px solid #1e293b;
            border-radius: 16px;
            overflow: hidden;
            transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
            cursor: pointer;
          }
          .template-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 20px 50px #6366f133;
            border-color: #6366f1;
          }

          .template-thumb {
            position: relative;
            height: 220px;
            overflow: hidden;
          }

          .template-pro-badge {
            position: absolute;
            top: 10px;
            right: 10px;
            background: linear-gradient(90deg, #f59e0b, #fbbf24);
            color: #1c1917;
            font-size: 10px;
            font-weight: 800;
            padding: 3px 10px;
            border-radius: 100px;
            display: flex;
            align-items: center;
            gap: 4px;
            letter-spacing: 0.5px;
            box-shadow: 0 2px 8px #f59e0b55;
          }

          /* ── Overlay ── */
          .template-card-overlay {
            position: absolute;
            inset: 0;
            background: rgba(6, 9, 23, 0.82);
            backdrop-filter: blur(4px);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 12px;
            z-index: 5;
          }
          .overlay-btn {
            display: flex;
            align-items: center;
            gap: 7px;
            border: none;
            border-radius: 10px;
            padding: 10px 22px;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.15s, box-shadow 0.15s;
            width: 160px;
            justify-content: center;
          }
          .overlay-btn:hover { transform: scale(1.04); }
          .overlay-btn-ghost {
            background: rgba(255,255,255,0.1);
            color: #f1f5f9;
            border: 1px solid rgba(255,255,255,0.2);
          }
          .overlay-btn-primary {
            background: linear-gradient(90deg, #6366f1, #a855f7);
            color: #fff;
            box-shadow: 0 4px 14px #6366f155;
          }

          /* ── Info ── */
          .template-info {
            padding: 14px 16px 16px;
            display: flex;
            flex-direction: column;
            gap: 8px;
          }
          .template-meta-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
          }
          .template-name {
            font-size: 15px;
            font-weight: 700;
            color: #f1f5f9;
          }
          .template-desc {
            font-size: 12px;
            color: #64748b;
            margin: 0;
            line-height: 1.5;
          }
          .template-stats-row {
            display: flex;
            gap: 14px;
            align-items: center;
          }
          .template-rating, .template-downloads {
            display: flex;
            align-items: center;
            gap: 4px;
            font-size: 12px;
            color: #94a3b8;
            font-weight: 500;
          }
          .template-use-btn {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            border: none;
            border-radius: 10px;
            padding: 9px 0;
            font-size: 13px;
            font-weight: 700;
            color: #fff;
            cursor: pointer;
            margin-top: 2px;
            width: 100%;
            transition: opacity 0.2s, transform 0.2s;
            letter-spacing: 0.2px;
          }
          .template-use-btn:hover {
            opacity: 0.9;
            transform: scale(1.01);
          }

          /* ── Empty State ── */
          .tpl-empty {
            text-align: center;
            padding: 60px 20px;
            color: #64748b;
          }
          .tpl-empty-icon {
            width: 64px;
            height: 64px;
            border-radius: 50%;
            background: #1e293b;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 16px;
          }
          .tpl-empty h3 { color: #94a3b8; margin: 0 0 6px; }
          .tpl-empty p { margin: 0; font-size: 14px; }

          /* ── Footer CTA ── */
          .tpl-footer-cta {
            background: linear-gradient(135deg, #1e293b, #0f172a);
            border: 1px solid #334155;
            border-radius: 20px;
            padding: 40px;
            text-align: center;
          }
          .tpl-footer-icon {
            width: 52px;
            height: 52px;
            border-radius: 14px;
            background: linear-gradient(135deg, #6366f1, #a855f7);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 14px;
            box-shadow: 0 4px 16px #6366f144;
          }
          .tpl-footer-cta h3 {
            font-size: 20px;
            font-weight: 700;
            color: #f1f5f9;
            margin: 0 0 8px;
          }
          .tpl-footer-cta p {
            color: #64748b;
            margin: 0 0 24px;
            font-size: 14px;
          }

          /* ── Preview Modal ── */
          .preview-modal-body {
            display: flex;
            gap: 28px;
            padding: 4px;
          }
          .preview-thumb-large {
            width: 260px;
            flex-shrink: 0;
            height: 340px;
            border-radius: 12px;
            overflow: hidden;
            border: 1px solid #334155;
          }
          .preview-details {
            flex: 1;
            display: flex;
            flex-direction: column;
            gap: 18px;
          }
          .preview-header {
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 12px;
          }
          .preview-title {
            font-size: 22px;
            font-weight: 800;
            color: #f1f5f9;
            margin: 0 0 4px;
          }
          .preview-desc {
            color: #94a3b8;
            margin: 0;
            font-size: 14px;
          }
          .preview-pro-badge {
            display: flex;
            align-items: center;
            gap: 5px;
            background: linear-gradient(90deg, #f59e0b, #fbbf24);
            color: #1c1917;
            font-size: 11px;
            font-weight: 800;
            padding: 4px 12px;
            border-radius: 100px;
            white-space: nowrap;
          }
          .preview-stats {
            display: flex;
            gap: 16px;
            flex-wrap: wrap;
          }
          .preview-stat {
            display: flex;
            align-items: center;
            gap: 6px;
            font-size: 13px;
            color: #94a3b8;
            font-weight: 500;
          }
          .preview-color-dots {
            display: flex;
            align-items: center;
            gap: 8px;
          }
          .color-dot {
            width: 22px;
            height: 22px;
            border-radius: 50%;
            border: 2px solid #334155;
            display: inline-block;
          }
          .color-label {
            font-size: 12px;
            color: #64748b;
            margin-left: 4px;
          }
          .preview-use-btn {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            border: none;
            border-radius: 12px;
            padding: 12px 0;
            font-size: 15px;
            font-weight: 700;
            color: #fff;
            cursor: pointer;
            width: 100%;
            margin-top: auto;
            transition: opacity 0.2s, transform 0.2s;
            box-shadow: 0 4px 16px rgba(99,102,241,0.35);
          }
          .preview-use-btn:hover { opacity: 0.9; transform: scale(1.01); }

          @media (max-width: 640px) {
            .templates-page { padding: 20px 16px 48px; }
            .tpl-grid { grid-template-columns: 1fr; }
            .preview-modal-body { flex-direction: column; }
            .preview-thumb-large { width: 100%; height: 200px; }
          }
        `}</style>

        {/* ── Header ── */}
        <div className="tpl-header">
          <div className="tpl-header-left">
            <div className="tpl-title-row">
              <div className="tpl-icon-wrap">
                <LayoutTemplate size={22} color="#fff" />
              </div>
              <h1 className="tpl-page-title">Resume Templates</h1>
            </div>
            <p className="tpl-subtitle">Professionally designed templates to get you hired</p>
          </div>
          <div className="tpl-stats">
            {[
              { label: '50+ Templates', icon: <LayoutTemplate size={14} /> },
              { label: '10K+ Downloads', icon: <Download size={14} /> },
              { label: '4.9★ Rating', icon: <Star size={14} fill="#f59e0b" stroke="#f59e0b" /> },
            ].map((s) => (
              <div key={s.label} className="tpl-stat-pill">
                {s.icon}
                {s.label}
              </div>
            ))}
          </div>
        </div>

        {/* ── Filter Bar ── */}
        <div className="tpl-filter-bar">
          <div className="tpl-search-wrap">
            <Search size={16} className="tpl-search-icon" />
            <input
              className="tpl-search-input"
              placeholder="Search templates..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>
          <div className="tpl-category-pills">
            <span className="tpl-filter-label">
              <Filter size={14} />
              Filter:
            </span>
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                className={`tpl-cat-pill ${activeCategory === cat ? 'active' : ''}`}
                onClick={() => setActiveCategory(cat)}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        {/* ── Grid ── */}
        <div className="tpl-grid">
          <AnimatePresence mode="popLayout">
            {filtered.length > 0 ? (
              filtered.map((template, i) => (
                <TemplateCard
                  key={template.id}
                  template={template}
                  index={i}
                  onPreview={setPreviewTemplate}
                  onUse={handleUse}
                />
              ))
            ) : (
              <motion.div
                key="empty"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                style={{ gridColumn: '1 / -1' }}
              >
                <div className="tpl-empty">
                  <div className="tpl-empty-icon">
                    <Search size={28} color="#475569" />
                  </div>
                  <h3>No templates found</h3>
                  <p>Try a different search term or category filter.</p>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* ── Footer CTA ── */}
        <div className="tpl-footer-cta">
          <div className="tpl-footer-icon">
            <Sparkles size={24} color="#fff" />
          </div>
          <h3>Can't find what you're looking for?</h3>
          <p>
            Tell us your vision and our design team will create a custom template just for you.
          </p>
          <Button variant="primary" onClick={handleRequestTemplate}>
            Request a Template
            <ChevronRight size={16} />
          </Button>
        </div>

        {/* ── Preview Modal ── */}
        <AnimatePresence>
          {previewTemplate && (
            <Modal
              isOpen={!!previewTemplate}
              onClose={() => setPreviewTemplate(null)}
              title={`Preview — ${previewTemplate.name}`}
            >
              <PreviewModalContent
                template={previewTemplate}
                onUse={handleUse}
              />
            </Modal>
          )}
        </AnimatePresence>
      </div>
    </AppLayout>
  )
}
