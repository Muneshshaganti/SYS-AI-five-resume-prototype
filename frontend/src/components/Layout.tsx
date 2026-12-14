import React, { useEffect, useState } from 'react';
import {
  Activity, BarChart3, BriefcaseBusiness, CalendarDays, CheckCircle2,
  ClipboardCheck, ClipboardList, LayoutDashboard, LogOut, Mail, Menu,
  MonitorDot, Plus, Search, Settings, ShieldCheck, SlidersHorizontal,
  Users, UserRound, X, Building2, ChevronRight,
} from 'lucide-react';
import BrandLogo from './BrandLogo';
import { Link, useLocation, useNavigate, Outlet } from 'react-router-dom';
import { useAuth } from '../lib/auth';

const PAGE_TITLES: Array<[string, string]> = [
  ['/jobs/new', 'Create Job'], ['/jobs', 'Manage Jobs'], ['/dashboard', 'Dashboard'],
  ['/ats-config', 'ATS Configuration'], ['/candidates', 'Candidates'],
  ['/assessment', 'Assessment Setup'], ['/invitations', 'Invitations'],
  ['/live-monitoring', 'Live Monitoring'], ['/proctoring-review', 'Proctoring Review'],
  ['/final-review', 'Final Review & Scores'], ['/final-scoring', 'Combined Final Scoring'], ['/hr-interviews', 'HR Interviews'],
  ['/decisions', 'Final Decisions'], ['/analytics', 'Analytics'], ['/settings', 'Settings'],
];

const NAV_GROUPS = [
  { label: 'Overview', items: [{ to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard }] },
  { label: 'Recruitment', items: [
    { to: '/jobs', label: 'Manage Jobs', icon: BriefcaseBusiness },
    { to: '/jobs/new', label: 'Create Job', icon: Plus },
    { to: '/ats-config', label: 'ATS Configuration', icon: SlidersHorizontal },
    { to: '/candidates', label: 'Candidates', icon: Users },
  ] },
  { label: 'Assessment', items: [
    { to: '/assessment', label: 'Assessment Setup', icon: ClipboardList },
    { to: '/invitations', label: 'Send Invitations', icon: Mail },
  ] },
  { label: 'Exam & Proctoring', items: [
    { to: '/live-monitoring', label: 'Live Monitoring', icon: MonitorDot },
    { to: '/proctoring-review', label: 'Proctoring Review', icon: ShieldCheck },
  ] },
  { label: 'Final Decision', items: [
    { to: '/final-review', label: 'Final Review & Scores', icon: ClipboardCheck },
    { to: '/final-scoring', label: 'Combined Final Scoring', icon: SlidersHorizontal },
    { to: '/hr-interviews', label: 'HR Interviews', icon: CalendarDays },
    { to: '/decisions', label: 'Decisions', icon: CheckCircle2 },
  ] },
  { label: 'Insights & Admin', items: [
    { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    { to: '/settings', label: 'Platform Settings', icon: Settings },
  ] },
];

const CANDIDATE_STEPS = [
  { to: '/candidate-view', label: 'Apply' },
  { to: '/candidate-view/invitation', label: 'Invitation' },
  { to: '/candidate-view/device-check', label: 'Device check' },
  { to: '/candidate-view/consent', label: 'Consent' },
  { to: '/candidate-view/exam', label: 'Exam' },
  { to: '/candidate-view/submitted', label: 'Submitted' },
];

type LegacyNavigationWindow = Window & {
  showHR?: (id: string) => void;
  candStep?: (id: string) => void;
};

export const Layout = ({ children }: { children?: React.ReactNode }) => {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const initials = user?.full_name?.split(' ').filter(Boolean).map((part) => part[0]).join('').slice(0, 2).toUpperCase() || 'HR';
  const displayName = user?.full_name?.trim() || user?.email || 'HR team';
  const pageTitle = PAGE_TITLES.find(([path]) =>
    location.pathname === path || location.pathname.startsWith(path + '/'),
  )?.[1] || 'Recruitment Portal';
  const isCandidateMode = location.pathname.startsWith('/candidate-view');

  useEffect(() => {
    const legacyWindow = window as LegacyNavigationWindow;
    const hrRoutes: Record<string, string> = {
      dashboard: '/dashboard', jobs: '/jobs', screeningConfig: '/ats-config',
      candidates: '/candidates', candidateProfile: '/candidates',
      assessmentSetup: '/assessment', invitations: '/invitations',
      liveMonitoring: '/live-monitoring', proctoringReview: '/proctoring-review',
      finalReview: '/final-review', finalScoring: '/final-scoring', hrInterview: '/hr-interviews',
      decisions: '/decisions', analytics: '/analytics', settings: '/settings',
    };
    const candidateRoutes: Record<string, string> = {
      apply: '/candidate-view', invitation: '/candidate-view/invitation',
      deviceCheck: '/candidate-view/device-check', consent: '/candidate-view/consent',
      exam: '/candidate-view/exam', submitted: '/candidate-view/submitted',
    };
    legacyWindow.showHR = (id) => { if (hrRoutes[id]) navigate(hrRoutes[id]); };
    legacyWindow.candStep = (id) => { if (candidateRoutes[id]) navigate(candidateRoutes[id]); };
    return () => {
      delete legacyWindow.showHR;
      delete legacyWindow.candStep;
    };
  }, [navigate]);

  useEffect(() => { setMobileNavOpen(false); }, [location.pathname]);

  if (isCandidateMode) {
    return (
      <div className="app-candidate-shell">
        <header className="app-topbar">
          <div className="app-topbar__brand"><BrandLogo /></div>
          <nav className="app-topbar__portal-switch" aria-label="Portal navigation">
            <Link to="/dashboard" className="app-topbar__portal-link">
              <Building2 size={15} aria-hidden="true" /> HR Portal
            </Link>
            <Link to="/candidate-view" className="app-topbar__portal-link is-active" aria-current="page">
              <UserRound size={15} aria-hidden="true" /> Candidate Experience
            </Link>
          </nav>
          <div className="app-topbar__right">
            <span className="app-topbar__context">Candidate Portal</span>
            <button className="app-signout" type="button" onClick={() => void logout()}>
              <LogOut size={15} aria-hidden="true" /><span>Sign out</span>
            </button>
          </div>
        </header>
        <div className="app-candidate-subnav">
          <div className="app-candidate-subnav__label">
            <span className="app-candidate-subnav__eyebrow">Candidate workspace</span>
            <strong>Application journey</strong>
          </div>
          <nav className="app-candidate-steps" aria-label="Candidate application steps">
            {CANDIDATE_STEPS.map((step, index) => {
              const active = location.pathname === step.to
                || (step.to !== '/candidate-view' && location.pathname.startsWith(step.to + '/'));
              return (
                <Link key={step.to} to={step.to}
                  className={active ? 'app-candidate-step is-active' : 'app-candidate-step'}
                  aria-current={active ? 'step' : undefined}>
                  <span>{index + 1}</span>{step.label}
                </Link>
              );
            })}
          </nav>
        </div>
        <main className="app-candidate-content">{children || <Outlet />}</main>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <header className="app-topbar">
        <div className="app-topbar__left">
          <button className="app-mobile-menu-button" type="button"
            aria-label={mobileNavOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileNavOpen} aria-controls="hr-main-navigation"
            onClick={() => setMobileNavOpen((open) => !open)}>
            {mobileNavOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
          <div className="app-topbar__brand"><BrandLogo /></div>
        </div>

        <nav className="app-topbar__portal-switch" aria-label="Portal navigation">
          <Link to="/dashboard" className="app-topbar__portal-link is-active" aria-current="page">
            <Building2 size={15} aria-hidden="true" /> HR Portal
          </Link>
          <Link to="/candidate-view" className="app-topbar__portal-link">
            <UserRound size={15} aria-hidden="true" /> Candidate Experience
          </Link>
        </nav>

        <div className="app-topbar__right">
          <span className="app-topbar__context">Enterprise Portal</span>
          <div className="app-user-chip" title={displayName}>
            <span className="app-user-chip__avatar">{initials}</span>
            <span className="app-user-chip__details">
              <strong>{displayName}</strong><small>{user?.role || 'HR team'}</small>
            </span>
          </div>
          <button className="app-signout" type="button" onClick={() => void logout()}>
            <LogOut size={15} aria-hidden="true" /><span>Sign out</span>
          </button>
        </div>
      </header>

      {mobileNavOpen && (
        <button className="app-sidebar-backdrop" type="button"
          aria-label="Close navigation menu" onClick={() => setMobileNavOpen(false)} />
      )}

      <aside id="hr-main-navigation"
        className={mobileNavOpen ? 'app-sidebar is-open' : 'app-sidebar'}
        aria-label="Main navigation">
        <div className="app-sidebar__intro">
          <span className="app-sidebar__eyebrow">Workspace</span>
          <strong>Recruitment operations</strong>
        </div>
        <nav className="app-sidebar__nav">
          {NAV_GROUPS.map((group) => (
            <div className="app-sidebar__group" key={group.label}>
              <p className="app-sidebar__group-title">{group.label}</p>
              {group.items.map((item) => {
                const active = location.pathname === item.to
                  || (item.to !== '/jobs' && location.pathname.startsWith(item.to + '/'))
                  || (item.to === '/jobs' && location.pathname.startsWith('/jobs/') && location.pathname !== '/jobs/new');
                const Icon = item.icon;
                return (
                  <Link key={item.to} to={item.to}
                    className={active ? 'app-nav-link is-active' : 'app-nav-link'}
                    aria-current={active ? 'page' : undefined}
                    onClick={() => setMobileNavOpen(false)}>
                    <Icon size={17} strokeWidth={1.8} aria-hidden="true" />
                    <span>{item.label}</span>
                    <ChevronRight className="app-nav-link__chevron" size={14} aria-hidden="true" />
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>
        <div className="app-sidebar__footer">
          <div className="app-sidebar__footer-icon"><Activity size={17} aria-hidden="true" /></div>
          <div><strong>SYS AI Platform</strong><span>Recruitment & assessment</span></div>
        </div>
      </aside>

      <div className="app-workspace">
        <div className="app-pagebar">
          <div>
            <div className="app-pagebar__eyebrow">SYS AI Recruitment & Assessment</div>
            <div className="app-pagebar__title">{pageTitle}</div>
          </div>
          <div className="app-pagebar__actions">
            <Link to="/candidates" className="btn btn-outline app-pagebar__find">
              <Search size={15} aria-hidden="true" /> Find candidates
            </Link>
            <Link to="/jobs/new" className="btn btn-primary app-pagebar__create">
              <Plus size={15} aria-hidden="true" /> Create job
            </Link>
          </div>
        </div>
        <main className="app-content">{children || <Outlet />}</main>
      </div>
    </div>
  );
};
