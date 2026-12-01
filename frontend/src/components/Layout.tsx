import React, { useEffect } from 'react';
import { Link, useLocation, useNavigate, Outlet } from 'react-router-dom';
import { useAuth } from '../lib/auth';

export const Layout = ({ children }: { children?: React.ReactNode }) => {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const initials = user?.full_name?.split(' ').filter(Boolean).map((part) => part[0]).join('').slice(0, 2).toUpperCase() || 'HR';
  const pageTitle = [
    ['/jobs/new', 'Create Job'], ['/jobs', 'Job Management'], ['/dashboard', 'Dashboard'],
    ['/ats-config', 'ATS Configuration'], ['/candidates', 'Candidates'], ['/assessment', 'Assessment Setup'],
    ['/invitations', 'Invitations'], ['/live-monitoring', 'Live Monitoring'], ['/proctoring-review', 'Proctoring Review'],
    ['/final-review', 'Final Review & Scores'], ['/hr-interviews', 'HR Interviews'], ['/decisions', 'Final Decisions'],
    ['/analytics', 'Analytics'], ['/settings', 'Settings']
  ].find(([path]) => location.pathname === path || location.pathname.startsWith(path + '/'))?.[1] || 'Recruitment Portal';
  const isCandidateMode = location.pathname.startsWith('/candidate-view');

  useEffect(() => {
    // Map legacy HTML navigation to React Router
    (window as any).showHR = (id: string) => {
      const map: any = {
        dashboard: '/dashboard',
        jobs: '/jobs',
        screeningConfig: '/ats-config',
        candidates: '/candidates',
        candidateProfile: '/candidates', // Redirect back to candidates list for now
        assessmentSetup: '/assessment',
        invitations: '/invitations',
        liveMonitoring: '/live-monitoring',
        proctoringReview: '/proctoring-review',
        finalReview: '/final-review',
        hrInterview: '/hr-interviews',
        decisions: '/decisions',
        analytics: '/analytics',
        settings: '/settings'
      };
      if (map[id]) navigate(map[id]);
    };

    (window as any).candStep = (id: string) => {
      const map: any = {
        apply: '/candidate-view',
        invitation: '/candidate-view/invitation',
        deviceCheck: '/candidate-view/device-check',
        consent: '/candidate-view/consent',
        exam: '/candidate-view/exam',
        submitted: '/candidate-view/submitted'
      };
      if (map[id]) navigate(map[id]);
    };
  }, [navigate]);

  const NavItem = ({ to, icon, label, badge, badgeColor }: { to: string, icon: string, label: string, badge?: string, badgeColor?: string }) => {
    const isActive = location.pathname === to || location.pathname.startsWith(to + '/');
    return (
      <Link
        to={to}
        style={{
          display: 'flex', alignItems: 'center', gap: '10px', padding: '9px 18px',
          color: isActive ? '#fff' : '#C7CAE0', fontSize: '13px', fontWeight: 500,
          borderLeft: `3px solid ${isActive ? 'var(--gold)' : 'transparent'}`,
          background: isActive ? 'rgba(255,255,255,0.09)' : 'transparent',
          textDecoration: 'none', transition: 'all .1s'
        }}
      >
        <span style={{ width: '17px', textAlign: 'center', fontSize: '14px' }}>{icon}</span>
        {label}
        {badge && <span style={{ marginLeft: 'auto', background: badgeColor || 'var(--gold)', color: '#fff', padding: '1px 7px', borderRadius: '10px', fontSize: '10px', fontWeight: 700 }}>{badge}</span>}
      </Link>
    );
  };

  const GroupLabel = ({ text }: { text: string }) => (
    <div style={{ fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.08em', color: '#7D84A6', padding: '12px 18px 5px' }}>{text}</div>
  );

  if (isCandidateMode) {
    return (
      <div style={{ minHeight: '100vh', background: 'var(--paper)' }}>
        <div style={{ position: 'fixed', top: 0, left: 0, right: 0, height: '44px', background: 'var(--sys-navy)', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 20px', zIndex: 300, fontSize: '12.5px', borderBottom: '1px solid rgba(255,255,255,0.08)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div style={{ width: '26px', height: '26px', borderRadius: '6px', background: 'linear-gradient(135deg, var(--sys-cyan), #0284C7)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'Inter, sans-serif', fontWeight: 800, fontSize: '12px', color: '#fff', boxShadow: '0 2px 8px rgba(0, 163, 224, 0.4)' }}>SI</div>
            <div style={{ fontFamily: 'Inter, sans-serif', fontWeight: 700, fontSize: '15px', color: '#fff', letterSpacing: '-0.3px' }}>SYS<span style={{ color: 'var(--sys-cyan)' }}>INTELLI</span> <span style={{ fontSize: '11px', fontWeight: 500, color: 'var(--slate-light)', background: 'rgba(255,255,255,0.1)', padding: '2px 6px', borderRadius: '4px', marginLeft: '4px' }}>AI</span></div>
          </div>
          <div style={{ display: 'flex', gap: '6px' }}>
            <button onClick={() => navigate('/dashboard')} style={{ background: 'transparent', color: 'rgba(255,255,255,0.7)', border: '1px solid rgba(255,255,255,0.15)', padding: '5px 16px', borderRadius: '20px', fontWeight: 600, fontSize: '12px', cursor: 'pointer' }}>🏢 HR Portal</button>
            <button style={{ background: 'var(--sys-cyan)', color: '#fff', border: 'none', padding: '5px 16px', borderRadius: '20px', fontWeight: 600, fontSize: '12px', cursor: 'pointer' }}>👤 Candidate Experience</button>
          </div>
          <div style={{ color: 'rgba(255,255,255,0.5)', fontSize: '11px', display: 'flex', alignItems: 'center', gap: '12px' }}>
            <span>SysIntelli Enterprise Platform</span>
            <button onClick={() => logout()} style={{ background: 'transparent', border: 'none', color: 'rgba(255,255,255,0.6)', cursor: 'pointer', fontSize: '11px' }}>Sign Out</button>
          </div>
        </div>
        <div style={{ paddingTop: '44px' }}>
          <div style={{ background: 'var(--surface)', borderBottom: '1px solid var(--hairline)', padding: '12px 28px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <div style={{ color: 'var(--slate)', fontSize: '12.5px' }}><b>Candidate Portal</b></div>
            <div style={{ display: 'flex', gap: '4px' }}>
              <Link to="/candidate-view" className="btn btn-ghost btn-sm">1 · Apply</Link>
              <Link to="/candidate-view/invitation" className="btn btn-ghost btn-sm">2 · Invitation</Link>
              <Link to="/candidate-view/device-check" className="btn btn-ghost btn-sm">3 · Device Check</Link>
              <Link to="/candidate-view/consent" className="btn btn-ghost btn-sm">4 · Consent</Link>
              <Link to="/candidate-view/exam" className="btn btn-ghost btn-sm">5 · Exam</Link>
              <Link to="/candidate-view/submitted" className="btn btn-ghost btn-sm">6 · Submitted</Link>
            </div>
          </div>
        </div>
        <div>{children || <Outlet />}</div>
      </div>
    );
  }

  return (
    <div style={{ minHeight: '100vh', background: 'var(--paper)' }}>
      <div style={{ position: 'fixed', top: 0, left: 0, right: 0, height: '44px', background: 'var(--sys-navy)', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 20px', zIndex: 300, fontSize: '12.5px', borderBottom: '1px solid rgba(255,255,255,0.08)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <div style={{ width: '26px', height: '26px', borderRadius: '6px', background: 'linear-gradient(135deg, var(--sys-cyan), #0284C7)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'Inter, sans-serif', fontWeight: 800, fontSize: '12px', color: '#fff', boxShadow: '0 2px 8px rgba(0, 163, 224, 0.4)' }}>SI</div>
          <div style={{ fontFamily: 'Inter, sans-serif', fontWeight: 700, fontSize: '15px', color: '#fff', letterSpacing: '-0.3px' }}>SYS<span style={{ color: 'var(--sys-cyan)' }}>INTELLI</span> <span style={{ fontSize: '11px', fontWeight: 500, color: 'var(--slate-light)', background: 'rgba(255,255,255,0.1)', padding: '2px 6px', borderRadius: '4px', marginLeft: '4px' }}>AI</span></div>
        </div>
        <div style={{ display: 'flex', gap: '6px' }}>
          <button style={{ background: 'var(--sys-cyan)', color: '#fff', border: 'none', padding: '5px 16px', borderRadius: '20px', fontWeight: 600, fontSize: '12px', cursor: 'pointer' }}>🏢 HR Portal</button>
          <button onClick={() => navigate('/candidate-view')} style={{ background: 'transparent', color: 'rgba(255,255,255,0.7)', border: '1px solid rgba(255,255,255,0.15)', padding: '5px 16px', borderRadius: '20px', fontWeight: 600, fontSize: '12px', cursor: 'pointer' }}>👤 Candidate Experience</button>
        </div>
        <div style={{ color: 'rgba(255,255,255,0.5)', fontSize: '11px', display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span>Enterprise Portal</span>
          <button onClick={() => { localStorage.removeItem('access_token'); navigate('/login'); }} style={{ background: 'transparent', border: 'none', color: 'rgba(255,255,255,0.6)', cursor: 'pointer', fontSize: '11px' }}>Sign Out</button>
        </div>
      </div>

      <div style={{ display: 'flex', width: '100%', minHeight: 'calc(100vh - 44px)', marginTop: '44px' }}>
        <div style={{ width: '230px', background: 'var(--sys-navy-light)', color: '#fff', position: 'fixed', top: '44px', bottom: 0, overflowY: 'auto', padding: '16px 0', borderRight: '1px solid rgba(255,255,255,0.06)' }}>
          <GroupLabel text="Overview" />
          <NavItem to="/dashboard" icon="▦" label="Dashboard" />

          <GroupLabel text="Recruitment" />
          <NavItem to="/jobs" icon="▤" label="Manage Jobs" />
          <NavItem to="/jobs/new" icon="＋" label="Create Job" />
          <NavItem to="/ats-config" icon="⚙" label="ATS Configuration" />
          <NavItem to="/candidates" icon="☰" label="Candidates" />

          <GroupLabel text="Assessment" />
          <NavItem to="/assessment" icon="✎" label="Generate Questions" />
          <NavItem to="/invitations" icon="✉" label="Send Invitations" />

          <GroupLabel text="Exam & Proctoring" />
          <NavItem to="/live-monitoring" icon="●" label="Live Monitoring" />
          <NavItem to="/proctoring-review" icon="🛡" label="Proctoring Review" />

          <GroupLabel text="Final Decision" />
          <NavItem to="/final-review" icon="⇄" label="Final Review & Scores" />
          <NavItem to="/hr-interviews" icon="📅" label="HR Interviews" />
          <NavItem to="/decisions" icon="✓" label="Decisions" />

          <GroupLabel text="Insights" />
          <NavItem to="/analytics" icon="◔" label="Analytics" />
          <NavItem to="/settings" icon="✦" label="Settings" />
        </div>

        <div style={{ marginLeft: '230px', flex: 1 }}>
          <div style={{ background: 'var(--surface)', borderBottom: '1px solid var(--hairline)', padding: '12px 28px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', position: 'sticky', top: '42px', zIndex: 50 }}>
            <div style={{ color: 'var(--slate)', fontSize: '12.5px' }}><b>{pageTitle}</b></div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <Link to="/candidates" className="btn btn-ghost btn-sm">Find Candidates</Link>
              <div title={user?.full_name || user?.email || 'HR user'} style={{ width: '30px', height: '30px', borderRadius: '50%', background: 'var(--indigo)', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: '11px' }}>{initials}</div>
            </div>
          </div>
          <div style={{ padding: '24px 28px 60px', maxWidth: '1400px' }}>
            {children || <Outlet />}
          </div>
        </div>
      </div>
    </div>
  );
};
