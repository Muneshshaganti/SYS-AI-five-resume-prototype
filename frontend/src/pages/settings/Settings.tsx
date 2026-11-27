import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  User,
  Bell,
  CreditCard,
  Shield,
  Key,
  Camera,
  Save,
  Eye,
  EyeOff,
  Check,
  ChevronRight,
  Crown,
  Zap,
} from 'lucide-react'
import AppLayout from '../../components/layout/AppLayout.tsx'
import Button from '../../components/ui/Button.tsx'
import Badge from '../../components/ui/Badge.tsx'
import toast from 'react-hot-toast'

// ─── Types ────────────────────────────────────────────────────────────────────

type TabId = 'profile' | 'notifications' | 'billing' | 'security' | 'apikeys'

interface NotificationSetting {
  id: string
  label: string
  description: string
  enabled: boolean
}

interface ApiKey {
  id: string
  name: string
  masked: string
  created: string
  lastUsed: string
  active: boolean
}

// ─── Constants ────────────────────────────────────────────────────────────────

const TABS: { id: TabId; label: string; icon: React.ReactNode }[] = [
  { id: 'profile', label: 'Profile', icon: <User size={17} /> },
  { id: 'notifications', label: 'Notifications', icon: <Bell size={17} /> },
  { id: 'billing', label: 'Billing', icon: <CreditCard size={17} /> },
  { id: 'security', label: 'Security', icon: <Shield size={17} /> },
  { id: 'apikeys', label: 'API Keys', icon: <Key size={17} /> },
]

const BILLING_FEATURES = [
  'Unlimited resume exports',
  'AI-powered ATS scoring',
  'All 50+ premium templates',
  'Priority email support',
  'Advanced analytics dashboard',
  'Custom branding options',
]

const BILLING_HISTORY = [
  { date: 'Dec 15, 2026', amount: '$19.00', status: 'Paid', invoice: 'INV-2026-12' },
  { date: 'Nov 15, 2026', amount: '$19.00', status: 'Paid', invoice: 'INV-2026-11' },
  { date: 'Oct 15, 2026', amount: '$19.00', status: 'Paid', invoice: 'INV-2026-10' },
]

const MOCK_SESSIONS = [
  { id: 's1', device: 'Chrome on macOS', location: 'San Francisco, CA', lastActive: 'Active now', isCurrent: true },
  { id: 's2', device: 'Safari on iPhone 15', location: 'San Francisco, CA', lastActive: '2 hours ago', isCurrent: false },
  { id: 's3', device: 'Firefox on Windows 11', location: 'New York, NY', lastActive: '3 days ago', isCurrent: false },
]

const MOCK_API_KEYS: ApiKey[] = [
  {
    id: 'k1',
    name: 'Production App',
    masked: 'sk_live_prod...x8Km',
    created: 'Dec 1, 2026',
    lastUsed: '2 hours ago',
    active: true,
  },
  {
    id: 'k2',
    name: 'Dev Testing',
    masked: 'sk_live_dev...4Rqz',
    created: 'Nov 10, 2026',
    lastUsed: '5 days ago',
    active: true,
  },
]

// ─── Password Strength ─────────────────────────────────────────────────────────

function getPasswordStrength(pw: string): { score: number; label: string; color: string } {
  if (pw.length === 0) return { score: 0, label: '', color: '#334155' }
  if (pw.length < 6) return { score: 20, label: 'Weak', color: '#ef4444' }
  if (pw.length < 10) return { score: 50, label: 'Fair', color: '#f59e0b' }
  if (pw.length < 14) return { score: 75, label: 'Good', color: '#6366f1' }
  return { score: 100, label: 'Strong', color: '#22c55e' }
}

// ─── Toggle Component ──────────────────────────────────────────────────────────

const Toggle: React.FC<{ enabled: boolean; onChange: () => void }> = ({ enabled, onChange }) => (
  <button
    className={`settings-toggle ${enabled ? 'toggle-on' : ''}`}
    onClick={onChange}
    aria-pressed={enabled}
  >
    <span className="toggle-thumb" />
  </button>
)

// ─── Tab: Profile ──────────────────────────────────────────────────────────────

const ProfileTab: React.FC = () => {
  const email = localStorage.getItem('user_email') || 'user@example.com'
  const defaultName = email.split('@')[0].replace(/[^a-zA-Z]/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

  const [form, setForm] = useState({
    name: defaultName,
    email,
    phone: '+1 (555) 123-4567',
    location: 'San Francisco, CA',
    linkedin: 'linkedin.com/in/yourname',
    github: 'github.com/yourhandle',
    website: 'yoursite.com',
    bio: 'Passionate software engineer with 5+ years of experience building scalable web applications.',
  })

  const [hoverAvatar, setHoverAvatar] = useState(false)

  const initials = form.name
    .split(' ')
    .map((n) => n[0])
    .join('')
    .toUpperCase()
    .slice(0, 2)

  const handleSave = () => {
    toast.success('Profile saved successfully!', {
      icon: '✅',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
  }

  return (
    <div className="settings-tab-content">
      {/* Avatar */}
      <div className="profile-avatar-section">
        <div
          className="profile-avatar"
          onMouseEnter={() => setHoverAvatar(true)}
          onMouseLeave={() => setHoverAvatar(false)}
        >
          <span className="avatar-initials">{initials}</span>
          <AnimatePresence>
            {hoverAvatar && (
              <motion.div
                className="avatar-overlay"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              >
                <Camera size={22} color="#fff" />
                <span>Upload</span>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
        <div>
          <p className="avatar-name">{form.name}</p>
          <p className="avatar-email">{form.email}</p>
          <Badge variant="success" size="sm">Pro Member</Badge>
        </div>
      </div>

      {/* Form */}
      <div className="settings-form-grid">
        {[
          { label: 'Full Name', key: 'name', type: 'text', placeholder: 'John Doe' },
          { label: 'Email Address', key: 'email', type: 'email', placeholder: 'john@example.com' },
          { label: 'Phone', key: 'phone', type: 'tel', placeholder: '+1 (555) 000-0000' },
          { label: 'Location', key: 'location', type: 'text', placeholder: 'City, Country' },
          { label: 'LinkedIn URL', key: 'linkedin', type: 'url', placeholder: 'linkedin.com/in/...' },
          { label: 'GitHub URL', key: 'github', type: 'url', placeholder: 'github.com/...' },
          { label: 'Website URL', key: 'website', type: 'url', placeholder: 'yoursite.com' },
        ].map(({ label, key, type, placeholder }) => (
          <div key={key} className="settings-field">
            <label className="settings-label">{label}</label>
            <input
              type={type}
              className="settings-input"
              value={(form as any)[key]}
              placeholder={placeholder}
              onChange={(e) => setForm({ ...form, [key]: e.target.value })}
            />
          </div>
        ))}
        <div className="settings-field full-width">
          <label className="settings-label">Bio / About</label>
          <textarea
            className="settings-textarea"
            rows={4}
            value={form.bio}
            placeholder="Tell recruiters about yourself..."
            onChange={(e) => setForm({ ...form, bio: e.target.value })}
          />
        </div>
      </div>

      <div className="settings-save-row">
        <Button variant="primary" onClick={handleSave}>
          <Save size={16} />
          Save Changes
        </Button>
      </div>
    </div>
  )
}

// ─── Tab: Notifications ────────────────────────────────────────────────────────

const NotificationsTab: React.FC = () => {
  const [notifs, setNotifs] = useState<NotificationSetting[]>([
    { id: 'email', label: 'Email Notifications', description: 'Receive updates and alerts via email', enabled: true },
    { id: 'weekly', label: 'Weekly Resume Report', description: 'Get a weekly summary of your resume performance', enabled: true },
    { id: 'ats', label: 'ATS Score Updates', description: 'Notify when your ATS score changes significantly', enabled: true },
    { id: 'templates', label: 'New Template Alerts', description: 'Be the first to know about new templates', enabled: false },
    { id: 'product', label: 'Product Updates', description: 'Feature announcements and changelog updates', enabled: true },
    { id: 'marketing', label: 'Marketing Emails', description: 'Promotions, tips, and special offers', enabled: false },
  ])

  const toggle = (id: string) => {
    setNotifs((prev) => prev.map((n) => (n.id === id ? { ...n, enabled: !n.enabled } : n)))
  }

  const handleSave = () => {
    toast.success('Notification preferences saved!', {
      icon: '🔔',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
  }

  return (
    <div className="settings-tab-content">
      <div className="settings-section-header">
        <h3 className="settings-section-title">Email Preferences</h3>
        <p className="settings-section-desc">Manage how and when we reach out to you.</p>
      </div>
      <div className="notif-list">
        {notifs.map((n) => (
          <div key={n.id} className="notif-row">
            <div className="notif-text">
              <span className="notif-label">{n.label}</span>
              <span className="notif-desc">{n.description}</span>
            </div>
            <Toggle enabled={n.enabled} onChange={() => toggle(n.id)} />
          </div>
        ))}
      </div>
      <div className="settings-save-row">
        <Button variant="primary" onClick={handleSave}>
          <Save size={16} />
          Save Preferences
        </Button>
      </div>
    </div>
  )
}

// ─── Tab: Billing ──────────────────────────────────────────────────────────────

const BillingTab: React.FC = () => {
  const handleManage = () =>
    toast('Redirecting to billing portal...', {
      icon: '💳',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
  const handleUpgrade = () =>
    toast.success('Contact sales@resumeai.com for Enterprise pricing!', {
      icon: '🚀',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
  const handleDownload = (invoice: string) =>
    toast(`Downloading ${invoice}...`, {
      icon: '📄',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
  const handleCancel = () =>
    toast.error('Please contact support to cancel your subscription.', {
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })

  return (
    <div className="settings-tab-content">
      {/* Current Plan */}
      <div className="billing-plan-card">
        <div className="billing-plan-header">
          <div className="billing-plan-icon">
            <Crown size={22} color="#f59e0b" />
          </div>
          <div>
            <div className="billing-plan-name">Pro Plan</div>
            <div className="billing-plan-sub">Billed monthly · Renews Jan 15, 2027</div>
          </div>
          <div className="billing-plan-price">
            $19<span>/mo</span>
          </div>
        </div>
        <div className="billing-features-grid">
          {BILLING_FEATURES.map((f) => (
            <div key={f} className="billing-feature">
              <Check size={14} color="#22c55e" />
              {f}
            </div>
          ))}
        </div>
        <div className="billing-actions">
          <Button variant="primary" onClick={handleUpgrade}>
            <Zap size={15} />
            Upgrade to Enterprise
          </Button>
          <Button variant="outline" onClick={handleManage}>
            Manage Billing
          </Button>
        </div>
      </div>

      {/* Billing History */}
      <div className="settings-section-header" style={{ marginTop: '28px' }}>
        <h3 className="settings-section-title">Billing History</h3>
      </div>
      <div className="billing-table-wrap">
        <table className="billing-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Amount</th>
              <th>Status</th>
              <th>Invoice</th>
            </tr>
          </thead>
          <tbody>
            {BILLING_HISTORY.map((row) => (
              <tr key={row.invoice}>
                <td>{row.date}</td>
                <td>{row.amount}</td>
                <td>
                  <span className="billing-status-paid">
                    <Check size={12} />
                    {row.status}
                  </span>
                </td>
                <td>
                  <button
                    className="billing-download-link"
                    onClick={() => handleDownload(row.invoice)}
                  >
                    {row.invoice}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Danger Zone */}
      <div className="danger-zone">
        <div className="danger-zone-header">
          <h4 className="danger-title">Cancel Subscription</h4>
          <p className="danger-desc">
            Canceling will downgrade your account to Free at the end of your billing period. You'll
            lose access to Pro features.
          </p>
        </div>
        <button className="danger-btn" onClick={handleCancel}>
          Cancel Subscription
        </button>
      </div>
    </div>
  )
}

// ─── Tab: Security ─────────────────────────────────────────────────────────────

const SecurityTab: React.FC = () => {
  const [passwords, setPasswords] = useState({ current: '', newPw: '', confirm: '' })
  const [showCurrent, setShowCurrent] = useState(false)
  const [sessions, setSessions] = useState(MOCK_SESSIONS)

  const strength = getPasswordStrength(passwords.newPw)

  const handleUpdatePassword = () => {
    if (!passwords.current || !passwords.newPw || !passwords.confirm) {
      toast.error('Please fill in all password fields.')
      return
    }
    if (passwords.newPw !== passwords.confirm) {
      toast.error("New passwords don't match.")
      return
    }
    toast.success('Password updated successfully!', {
      icon: '🔒',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
    setPasswords({ current: '', newPw: '', confirm: '' })
  }

  const handle2FA = () =>
    toast("2FA setup coming soon! We'll email you instructions.", {
      icon: '📱',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })

  const handleRevoke = (id: string, device: string) => {
    setSessions((prev) => prev.filter((s) => s.id !== id))
    toast.success(`Session revoked: ${device}`, {
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
  }

  const handleDeleteAccount = () =>
    toast.error('Please contact support@resumeai.com to delete your account.', {
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })

  return (
    <div className="settings-tab-content">
      {/* Change Password */}
      <div className="security-card">
        <div className="settings-section-header">
          <h3 className="settings-section-title">Change Password</h3>
          <p className="settings-section-desc">Use a strong, unique password for your account.</p>
        </div>
        <div className="settings-form-grid single-col">
          {/* Current password */}
          <div className="settings-field">
            <label className="settings-label">Current Password</label>
            <div className="password-input-wrap">
              <input
                type={showCurrent ? 'text' : 'password'}
                className="settings-input"
                placeholder="••••••••"
                value={passwords.current}
                onChange={(e) => setPasswords({ ...passwords, current: e.target.value })}
              />
              <button className="pw-toggle-btn" onClick={() => setShowCurrent(!showCurrent)}>
                {showCurrent ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>
          {/* New password */}
          <div className="settings-field">
            <label className="settings-label">New Password</label>
            <input
              type="password"
              className="settings-input"
              placeholder="••••••••"
              value={passwords.newPw}
              onChange={(e) => setPasswords({ ...passwords, newPw: e.target.value })}
            />
            {passwords.newPw.length > 0 && (
              <div className="pw-strength-wrap">
                <div className="pw-strength-bar">
                  <div
                    className="pw-strength-fill"
                    style={{ width: `${strength.score}%`, background: strength.color }}
                  />
                </div>
                <span className="pw-strength-label" style={{ color: strength.color }}>
                  {strength.label}
                </span>
              </div>
            )}
          </div>
          {/* Confirm */}
          <div className="settings-field">
            <label className="settings-label">Confirm New Password</label>
            <input
              type="password"
              className="settings-input"
              placeholder="••••••••"
              value={passwords.confirm}
              onChange={(e) => setPasswords({ ...passwords, confirm: e.target.value })}
            />
          </div>
        </div>
        <div className="settings-save-row">
          <Button variant="primary" onClick={handleUpdatePassword}>
            <Shield size={16} />
            Update Password
          </Button>
        </div>
      </div>

      {/* 2FA */}
      <div className="security-card">
        <div className="security-row">
          <div>
            <h4 className="security-card-title">Two-Factor Authentication</h4>
            <p className="security-card-desc">Add an extra layer of security to your account.</p>
            <Badge variant="warning" size="sm">Not Enabled</Badge>
          </div>
          <Button variant="outline" onClick={handle2FA}>
            Enable 2FA
            <ChevronRight size={15} />
          </Button>
        </div>
      </div>

      {/* Active Sessions */}
      <div className="security-card">
        <div className="settings-section-header">
          <h3 className="settings-section-title">Active Sessions</h3>
          <p className="settings-section-desc">These devices are currently signed in to your account.</p>
        </div>
        <div className="sessions-list">
          {sessions.map((s) => (
            <div key={s.id} className="session-row">
              <div className="session-device-icon">
                <Shield size={18} color="#6366f1" />
              </div>
              <div className="session-info">
                <span className="session-device">{s.device}</span>
                <span className="session-meta">
                  {s.location} · {s.lastActive}
                </span>
              </div>
              {s.isCurrent ? (
                <Badge variant="success" size="sm">Current</Badge>
              ) : (
                <button
                  className="session-revoke-btn"
                  onClick={() => handleRevoke(s.id, s.device)}
                >
                  Revoke
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Danger Zone */}
      <div className="danger-zone">
        <div className="danger-zone-header">
          <h4 className="danger-title">Delete Account</h4>
          <p className="danger-desc">
            Permanently delete your account and all data. This action cannot be undone.
          </p>
        </div>
        <button className="danger-btn" onClick={handleDeleteAccount}>
          Delete Account
        </button>
      </div>
    </div>
  )
}

// ─── Tab: API Keys ─────────────────────────────────────────────────────────────

const ApiKeysTab: React.FC = () => {
  const [keyName, setKeyName] = useState('')
  const [permissions, setPermissions] = useState({
    readResumes: true,
    writeResumes: false,
    atsAnalysis: true,
    aiFeatures: false,
  })
  const [apiKeys, setApiKeys] = useState<ApiKey[]>(MOCK_API_KEYS)

  const togglePermission = (key: keyof typeof permissions) => {
    setPermissions((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  const handleGenerate = () => {
    if (!keyName.trim()) {
      toast.error('Please enter a name for your API key.')
      return
    }
    const newKey: ApiKey = {
      id: `k${Date.now()}`,
      name: keyName,
      masked: `sk_live_${Math.random().toString(36).slice(2, 8)}...${Math.random().toString(36).slice(2, 6)}`,
      created: new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' }),
      lastUsed: 'Never',
      active: true,
    }
    setApiKeys((prev) => [newKey, ...prev])
    setKeyName('')
    toast.success(`API key "${newKey.name}" generated!`, {
      icon: '🔑',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
  }

  const handleCopy = (key: ApiKey) => {
    navigator.clipboard.writeText(key.masked).catch(() => {})
    toast.success('Key copied to clipboard!', {
      icon: '📋',
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
  }

  const handleRevoke = (id: string) => {
    setApiKeys((prev) => prev.filter((k) => k.id !== id))
    toast.success('API key revoked.', {
      style: { borderRadius: '10px', background: '#1e293b', color: '#f8fafc' },
    })
  }

  const PERMISSION_LABELS: { key: keyof typeof permissions; label: string }[] = [
    { key: 'readResumes', label: 'Read Resumes' },
    { key: 'writeResumes', label: 'Write Resumes' },
    { key: 'atsAnalysis', label: 'ATS Analysis' },
    { key: 'aiFeatures', label: 'AI Features' },
  ]

  return (
    <div className="settings-tab-content">
      {/* Intro */}
      <div className="apikey-intro">
        <div className="apikey-intro-icon">
          <Key size={22} color="#6366f1" />
        </div>
        <div>
          <h3 className="apikey-intro-title">API Access</h3>
          <p className="apikey-intro-desc">
            Integrate Resume AI into your own apps. API access is available on <strong>Pro</strong> and{' '}
            <strong>Enterprise</strong> plans.
          </p>
        </div>
        <Badge variant="success" size="sm">Active</Badge>
      </div>

      {/* Create Key */}
      <div className="security-card">
        <div className="settings-section-header">
          <h3 className="settings-section-title">Create New API Key</h3>
        </div>
        <div className="apikey-create-form">
          <div className="settings-field" style={{ flex: 1 }}>
            <label className="settings-label">Key Name / Label</label>
            <input
              type="text"
              className="settings-input"
              placeholder="e.g. Production App"
              value={keyName}
              onChange={(e) => setKeyName(e.target.value)}
            />
          </div>
          <div className="settings-field" style={{ flex: 1 }}>
            <label className="settings-label">Permissions</label>
            <div className="apikey-permissions">
              {PERMISSION_LABELS.map(({ key, label }) => (
                <label key={key} className="apikey-perm-check">
                  <input
                    type="checkbox"
                    checked={permissions[key]}
                    onChange={() => togglePermission(key)}
                  />
                  {label}
                </label>
              ))}
            </div>
          </div>
        </div>
        <div className="settings-save-row">
          <Button variant="primary" onClick={handleGenerate}>
            <Key size={16} />
            Generate API Key
          </Button>
        </div>
      </div>

      {/* Existing Keys */}
      <div className="settings-section-header" style={{ marginTop: '28px' }}>
        <h3 className="settings-section-title">Existing Keys</h3>
      </div>
      <div className="billing-table-wrap">
        <table className="billing-table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Key</th>
              <th>Created</th>
              <th>Last Used</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {apiKeys.map((k) => (
              <tr key={k.id}>
                <td style={{ fontWeight: 600, color: '#f1f5f9' }}>{k.name}</td>
                <td>
                  <code className="apikey-masked">{k.masked}</code>
                </td>
                <td>{k.created}</td>
                <td>{k.lastUsed}</td>
                <td>
                  <span className="billing-status-paid">
                    <Check size={12} />
                    Active
                  </span>
                </td>
                <td>
                  <div className="apikey-actions">
                    <button className="apikey-action-btn copy" onClick={() => handleCopy(k)}>
                      Copy
                    </button>
                    <button className="apikey-action-btn revoke" onClick={() => handleRevoke(k.id)}>
                      Revoke
                    </button>
                  </div>
                </td>
              </tr>
            ))}
            {apiKeys.length === 0 && (
              <tr>
                <td colSpan={6} style={{ textAlign: 'center', color: '#64748b', padding: '24px' }}>
                  No API keys yet. Generate one above.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Docs link */}
      <div className="apikey-docs-link">
        <Key size={14} />
        <a href="#" onClick={(e) => { e.preventDefault(); toast('API documentation coming soon!') }}>
          View API Documentation →
        </a>
      </div>
    </div>
  )
}

// ─── Main Component ────────────────────────────────────────────────────────────

export default function Settings() {
  const [activeTab, setActiveTab] = useState<TabId>('profile')

  const tabComponents: Record<TabId, React.ReactNode> = {
    profile: <ProfileTab />,
    notifications: <NotificationsTab />,
    billing: <BillingTab />,
    security: <SecurityTab />,
    apikeys: <ApiKeysTab />,
  }

  return (
    <AppLayout>
      <div className="settings-page">
        <style>{`
          /* ── Page ── */
          .settings-page {
            min-height: 100vh;
            padding: 32px 40px 64px;
            font-family: 'Inter', sans-serif;
          }

          /* ── Page Header ── */
          .settings-page-header {
            margin-bottom: 32px;
          }
          .settings-page-title {
            font-size: 28px;
            font-weight: 800;
            color: #f1f5f9;
            margin: 0 0 4px;
            letter-spacing: -0.5px;
          }
          .settings-page-sub {
            font-size: 14px;
            color: #64748b;
            margin: 0;
          }

          /* ── Layout ── */
          .settings-layout {
            display: flex;
            gap: 28px;
            align-items: flex-start;
          }

          /* ── Sidebar ── */
          .settings-sidebar {
            width: 220px;
            flex-shrink: 0;
            background: #0f172a;
            border: 1px solid #1e293b;
            border-radius: 16px;
            padding: 8px;
            position: sticky;
            top: 24px;
          }
          .settings-tab-btn {
            display: flex;
            align-items: center;
            gap: 10px;
            width: 100%;
            border: none;
            background: transparent;
            padding: 11px 14px;
            border-radius: 10px;
            font-size: 14px;
            font-weight: 500;
            color: #94a3b8;
            cursor: pointer;
            transition: all 0.2s;
            text-align: left;
          }
          .settings-tab-btn:hover {
            background: #1e293b;
            color: #f1f5f9;
          }
          .settings-tab-btn.active {
            background: linear-gradient(90deg, #6366f1, #7c3aed);
            color: #fff;
            box-shadow: 0 4px 14px #6366f133;
          }

          /* ── Content Area ── */
          .settings-content {
            flex: 1;
            min-width: 0;
            background: #0f172a;
            border: 1px solid #1e293b;
            border-radius: 16px;
            overflow: hidden;
          }
          .settings-tab-content {
            padding: 28px;
            display: flex;
            flex-direction: column;
            gap: 20px;
          }

          /* ── Section Headers ── */
          .settings-section-header { margin-bottom: 4px; }
          .settings-section-title {
            font-size: 16px;
            font-weight: 700;
            color: #f1f5f9;
            margin: 0 0 4px;
          }
          .settings-section-desc {
            font-size: 13px;
            color: #64748b;
            margin: 0;
          }

          /* ── Form ── */
          .settings-form-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 16px;
          }
          .settings-form-grid.single-col {
            grid-template-columns: 1fr;
          }
          .settings-field { display: flex; flex-direction: column; gap: 6px; }
          .settings-field.full-width { grid-column: 1 / -1; }
          .settings-label {
            font-size: 13px;
            font-weight: 600;
            color: #94a3b8;
          }
          .settings-input {
            background: #1e293b;
            border: 1px solid #334155;
            border-radius: 10px;
            padding: 10px 14px;
            font-size: 14px;
            color: #f1f5f9;
            outline: none;
            transition: border-color 0.2s;
            width: 100%;
            box-sizing: border-box;
            font-family: inherit;
          }
          .settings-input::placeholder { color: #475569; }
          .settings-input:focus { border-color: #6366f1; box-shadow: 0 0 0 3px #6366f122; }
          .settings-textarea {
            background: #1e293b;
            border: 1px solid #334155;
            border-radius: 10px;
            padding: 10px 14px;
            font-size: 14px;
            color: #f1f5f9;
            outline: none;
            resize: vertical;
            transition: border-color 0.2s;
            width: 100%;
            box-sizing: border-box;
            font-family: inherit;
          }
          .settings-textarea:focus { border-color: #6366f1; }
          .settings-save-row {
            display: flex;
            justify-content: flex-end;
            margin-top: 8px;
          }

          /* ── Profile Avatar ── */
          .profile-avatar-section {
            display: flex;
            align-items: center;
            gap: 20px;
            padding-bottom: 24px;
            border-bottom: 1px solid #1e293b;
          }
          .profile-avatar {
            width: 76px;
            height: 76px;
            border-radius: 50%;
            background: linear-gradient(135deg, #6366f1, #a855f7);
            display: flex;
            align-items: center;
            justify-content: center;
            position: relative;
            cursor: pointer;
            flex-shrink: 0;
            box-shadow: 0 4px 16px #6366f155;
          }
          .avatar-initials {
            font-size: 26px;
            font-weight: 800;
            color: #fff;
            letter-spacing: -1px;
            user-select: none;
          }
          .avatar-overlay {
            position: absolute;
            inset: 0;
            border-radius: 50%;
            background: rgba(0,0,0,0.65);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 3px;
            font-size: 11px;
            font-weight: 700;
            color: #fff;
          }
          .avatar-name { font-size: 17px; font-weight: 700; color: #f1f5f9; margin: 0 0 2px; }
          .avatar-email { font-size: 13px; color: #64748b; margin: 0 0 6px; }

          /* ── Toggle ── */
          .settings-toggle {
            position: relative;
            width: 44px;
            height: 24px;
            border-radius: 100px;
            background: #334155;
            border: none;
            cursor: pointer;
            transition: background 0.25s;
            flex-shrink: 0;
          }
          .settings-toggle.toggle-on { background: linear-gradient(90deg, #6366f1, #a855f7); }
          .toggle-thumb {
            position: absolute;
            top: 3px;
            left: 3px;
            width: 18px;
            height: 18px;
            border-radius: 50%;
            background: #fff;
            transition: transform 0.25s;
            box-shadow: 0 1px 4px rgba(0,0,0,0.3);
          }
          .settings-toggle.toggle-on .toggle-thumb { transform: translateX(20px); }

          /* ── Notifications ── */
          .notif-list { display: flex; flex-direction: column; gap: 0; }
          .notif-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 16px 0;
            border-bottom: 1px solid #1e293b;
            gap: 16px;
          }
          .notif-row:last-child { border-bottom: none; }
          .notif-text { display: flex; flex-direction: column; gap: 2px; }
          .notif-label { font-size: 14px; font-weight: 600; color: #f1f5f9; }
          .notif-desc { font-size: 12px; color: #64748b; }

          /* ── Billing ── */
          .billing-plan-card {
            background: linear-gradient(135deg, #1e293b, #0f172a);
            border: 1px solid #334155;
            border-radius: 14px;
            padding: 24px;
            display: flex;
            flex-direction: column;
            gap: 18px;
          }
          .billing-plan-header {
            display: flex;
            align-items: center;
            gap: 14px;
          }
          .billing-plan-icon {
            width: 46px;
            height: 46px;
            border-radius: 12px;
            background: linear-gradient(135deg, #f59e0b22, #f59e0b44);
            border: 1px solid #f59e0b44;
            display: flex;
            align-items: center;
            justify-content: center;
          }
          .billing-plan-name { font-size: 18px; font-weight: 800; color: #f1f5f9; }
          .billing-plan-sub { font-size: 12px; color: #64748b; margin-top: 2px; }
          .billing-plan-price {
            margin-left: auto;
            font-size: 28px;
            font-weight: 900;
            color: #f1f5f9;
            line-height: 1;
          }
          .billing-plan-price span { font-size: 14px; font-weight: 500; color: #64748b; }
          .billing-features-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
          }
          .billing-feature {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 13px;
            color: #94a3b8;
            font-weight: 500;
          }
          .billing-actions { display: flex; gap: 12px; flex-wrap: wrap; }

          .billing-table-wrap {
            background: #0a0f1e;
            border: 1px solid #1e293b;
            border-radius: 12px;
            overflow: hidden;
          }
          .billing-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 14px;
          }
          .billing-table th {
            padding: 12px 16px;
            text-align: left;
            font-size: 12px;
            font-weight: 700;
            color: #64748b;
            letter-spacing: 0.5px;
            text-transform: uppercase;
            border-bottom: 1px solid #1e293b;
            background: #0f172a;
          }
          .billing-table td {
            padding: 14px 16px;
            color: #94a3b8;
            border-bottom: 1px solid #1e293b;
          }
          .billing-table tr:last-child td { border-bottom: none; }
          .billing-status-paid {
            display: inline-flex;
            align-items: center;
            gap: 5px;
            background: #15803d22;
            color: #22c55e;
            font-size: 12px;
            font-weight: 600;
            padding: 3px 10px;
            border-radius: 100px;
            border: 1px solid #22c55e33;
          }
          .billing-download-link {
            background: none;
            border: none;
            color: #6366f1;
            font-size: 13px;
            cursor: pointer;
            text-decoration: underline;
            padding: 0;
            font-family: inherit;
          }
          .billing-download-link:hover { color: #a5b4fc; }

          /* ── Danger Zone ── */
          .danger-zone {
            border: 1px solid #ef444433;
            background: #ef444411;
            border-radius: 12px;
            padding: 20px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 20px;
            flex-wrap: wrap;
            margin-top: 8px;
          }
          .danger-zone-header {}
          .danger-title { font-size: 15px; font-weight: 700; color: #fca5a5; margin: 0 0 4px; }
          .danger-desc { font-size: 13px; color: #94a3b8; margin: 0; max-width: 420px; }
          .danger-btn {
            background: transparent;
            border: 1px solid #ef4444;
            border-radius: 10px;
            color: #ef4444;
            padding: 9px 20px;
            font-size: 14px;
            font-weight: 700;
            cursor: pointer;
            transition: background 0.2s, color 0.2s;
            white-space: nowrap;
            font-family: inherit;
          }
          .danger-btn:hover { background: #ef4444; color: #fff; }

          /* ── Security ── */
          .security-card {
            background: #080d1a;
            border: 1px solid #1e293b;
            border-radius: 14px;
            padding: 22px;
            display: flex;
            flex-direction: column;
            gap: 18px;
          }
          .security-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 20px;
          }
          .security-card-title { font-size: 15px; font-weight: 700; color: #f1f5f9; margin: 0 0 4px; }
          .security-card-desc { font-size: 13px; color: #64748b; margin: 0 0 8px; }

          .password-input-wrap { position: relative; }
          .password-input-wrap .settings-input { padding-right: 42px; }
          .pw-toggle-btn {
            position: absolute;
            right: 12px;
            top: 50%;
            transform: translateY(-50%);
            background: none;
            border: none;
            color: #64748b;
            cursor: pointer;
            padding: 0;
            display: flex;
            align-items: center;
          }
          .pw-toggle-btn:hover { color: #94a3b8; }
          .pw-strength-wrap {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-top: 6px;
          }
          .pw-strength-bar {
            flex: 1;
            height: 5px;
            background: #1e293b;
            border-radius: 100px;
            overflow: hidden;
          }
          .pw-strength-fill {
            height: 100%;
            border-radius: 100px;
            transition: width 0.3s, background 0.3s;
          }
          .pw-strength-label { font-size: 12px; font-weight: 600; }

          .sessions-list { display: flex; flex-direction: column; gap: 0; }
          .session-row {
            display: flex;
            align-items: center;
            gap: 14px;
            padding: 14px 0;
            border-bottom: 1px solid #1e293b;
          }
          .session-row:last-child { border-bottom: none; }
          .session-device-icon {
            width: 38px;
            height: 38px;
            border-radius: 10px;
            background: #1e293b;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
          }
          .session-info { flex: 1; }
          .session-device { font-size: 14px; font-weight: 600; color: #f1f5f9; display: block; }
          .session-meta { font-size: 12px; color: #64748b; display: block; }
          .session-revoke-btn {
            background: none;
            border: 1px solid #334155;
            color: #94a3b8;
            border-radius: 8px;
            padding: 5px 14px;
            font-size: 13px;
            cursor: pointer;
            transition: border-color 0.2s, color 0.2s;
            font-family: inherit;
          }
          .session-revoke-btn:hover { border-color: #ef4444; color: #ef4444; }

          /* ── API Keys ── */
          .apikey-intro {
            display: flex;
            align-items: center;
            gap: 14px;
            background: #1e293b;
            border: 1px solid #334155;
            border-radius: 12px;
            padding: 16px;
          }
          .apikey-intro-icon {
            width: 44px;
            height: 44px;
            border-radius: 12px;
            background: #6366f122;
            border: 1px solid #6366f144;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
          }
          .apikey-intro-title { font-size: 15px; font-weight: 700; color: #f1f5f9; margin: 0 0 2px; }
          .apikey-intro-desc { font-size: 13px; color: #64748b; margin: 0; }

          .apikey-create-form {
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
          }
          .apikey-permissions {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 8px;
            padding-top: 4px;
          }
          .apikey-perm-check {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 13px;
            color: #94a3b8;
            cursor: pointer;
          }
          .apikey-perm-check input[type="checkbox"] {
            width: 16px;
            height: 16px;
            accent-color: #6366f1;
          }
          .apikey-masked {
            font-family: 'JetBrains Mono', 'Fira Code', monospace;
            font-size: 12px;
            background: #1e293b;
            border-radius: 6px;
            padding: 3px 8px;
            color: #a5b4fc;
            border: 1px solid #334155;
            white-space: nowrap;
          }
          .apikey-actions { display: flex; gap: 8px; }
          .apikey-action-btn {
            background: none;
            border-radius: 8px;
            padding: 4px 12px;
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s;
            font-family: inherit;
          }
          .apikey-action-btn.copy {
            border: 1px solid #334155;
            color: #94a3b8;
          }
          .apikey-action-btn.copy:hover { border-color: #6366f1; color: #6366f1; }
          .apikey-action-btn.revoke {
            border: 1px solid #ef444433;
            color: #ef4444;
          }
          .apikey-action-btn.revoke:hover { background: #ef4444; color: #fff; border-color: #ef4444; }
          .apikey-docs-link {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 13px;
            color: #6366f1;
            margin-top: 8px;
          }
          .apikey-docs-link a { color: #6366f1; text-decoration: none; }
          .apikey-docs-link a:hover { text-decoration: underline; }

          @media (max-width: 768px) {
            .settings-page { padding: 16px 12px 48px; }
            .settings-layout { flex-direction: column; }
            .settings-sidebar { width: 100%; position: static; display: flex; flex-wrap: wrap; gap: 4px; }
            .settings-tab-btn { flex: 1; min-width: 80px; }
            .settings-form-grid { grid-template-columns: 1fr; }
            .billing-features-grid { grid-template-columns: 1fr; }
          }
        `}</style>

        {/* ── Page Header ── */}
        <div className="settings-page-header">
          <h1 className="settings-page-title">Account Settings</h1>
          <p className="settings-page-sub">Manage your profile, billing, and preferences</p>
        </div>

        {/* ── Layout ── */}
        <div className="settings-layout">
          {/* Sidebar */}
          <nav className="settings-sidebar">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                className={`settings-tab-btn ${activeTab === tab.id ? 'active' : ''}`}
                onClick={() => setActiveTab(tab.id)}
              >
                {tab.icon}
                {tab.label}
              </button>
            ))}
          </nav>

          {/* Content */}
          <div className="settings-content">
            <AnimatePresence mode="wait">
              <motion.div
                key={activeTab}
                initial={{ opacity: 0, x: 12 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -12 }}
                transition={{ duration: 0.22, ease: 'easeOut' }}
              >
                {tabComponents[activeTab]}
              </motion.div>
            </AnimatePresence>
          </div>
        </div>
      </div>
    </AppLayout>
  )
}
