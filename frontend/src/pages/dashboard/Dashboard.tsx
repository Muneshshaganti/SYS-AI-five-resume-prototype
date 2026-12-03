import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../lib/auth';
import { api } from '../../lib/api';

type DashboardStats = {
  total_candidates: number;
  open_jobs: number;
  applications: number;
  ats_completed: number;
  strong_matches: number;
  processing_failures: number;
  assessments_pending: number | null;
  interviews_scheduled: number | null;
  final_decisions: number | null;
  unavailable_metrics?: Record<string, string>;
};

type JobRecord = {
  id: number;
  title?: string;
  department?: string;
  location?: string;
  status?: string;
};

const formatMetric = (value: number | null | undefined, loaded: boolean) => {
  if (!loaded) return '—';
  if (value === null || value === undefined) return 'Not available';
  return value.toLocaleString();
};

export default function Dashboard() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError('');
      const [statsResult, jobsResult] = await Promise.allSettled([
        api.get('/dashboard/stats'),
        api.get('/jobs/'),
      ]);
      if (!active) return;

      if (statsResult.status === 'fulfilled') {
        setStats(statsResult.value.data);
      } else {
        console.error('Dashboard metrics could not be loaded', statsResult.reason);
        setError('Dashboard metrics could not be loaded. Check API access and database availability.');
      }

      if (jobsResult.status === 'fulfilled') {
        setJobs(jobsResult.value.data?.jobs || []);
      } else {
        console.error('Dashboard job list could not be loaded', jobsResult.reason);
      }
      setLoading(false);
    };
    void load();
    return () => { active = false; };
  }, []);

  const metrics = [
    { key: 'total_candidates', label: 'Total Candidates', value: stats?.total_candidates, tone: 'stripe-indigo', route: '/candidates' },
    { key: 'open_jobs', label: 'Open Jobs', value: stats?.open_jobs, tone: 'stripe-green', route: '/jobs' },
    { key: 'applications', label: 'Applications', value: stats?.applications, tone: 'stripe-indigo', route: '/candidates' },
    { key: 'ats_completed', label: 'ATS Completed', value: stats?.ats_completed, tone: 'stripe-gold', route: '/candidates' },
    { key: 'strong_matches', label: 'Strong Matches', value: stats?.strong_matches, tone: 'stripe-green', route: '/candidates' },
    { key: 'processing_failures', label: 'Processing Failures', value: stats?.processing_failures, tone: 'stripe-red', route: '/candidates' },
    { key: 'assessments_pending', label: 'Assessments Pending', value: stats?.assessments_pending, tone: 'stripe-amber', route: '/assessment' },
    { key: 'interviews_scheduled', label: 'Interviews Scheduled', value: stats?.interviews_scheduled, tone: 'stripe-indigo', route: '/hr-interviews' },
    { key: 'final_decisions', label: 'Final Decisions', value: stats?.final_decisions, tone: 'stripe-gold', route: '/decisions' },
  ];

  const today = new Date().toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Welcome, {user?.full_name?.split(' ')[0] || 'HR Team'}</h1>
          <div className="sub">Recruitment overview · {today}</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" onClick={() => navigate('/analytics')}>Analytics</button>
          <button className="btn btn-primary" onClick={() => navigate('/jobs/new')}>Create Job</button>
        </div>
      </div>

      {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}

      <div className="grid-3 mb-20">
        {metrics.map((metric) => (
          <button
            key={metric.key}
            type="button"
            className={'card card-pad ' + metric.tone}
            onClick={() => navigate(metric.route)}
            style={{ textAlign: 'left', cursor: 'pointer' }}
          >
            <div className="val mono" style={{ fontSize: '22px' }}>
              {formatMetric(metric.value, !loading && Boolean(stats))}
            </div>
            <div className="lbl">{metric.label}</div>
            {metric.value === null && !loading && stats?.unavailable_metrics?.[metric.key] && (
              <div className="text-xs text-slate mt-6">{stats.unavailable_metrics[metric.key]}</div>
            )}
          </button>
        ))}
      </div>

      <div className="grid-2 mb-20">
        <section className="card card-pad">
          <div className="section-title">Recruitment Operations</div>
          <div className="check-row flex justify-between items-center">
            <span className="text-sm">Resume screening completed</span>
            <b className="mono">{formatMetric(stats?.ats_completed, !loading && Boolean(stats))}</b>
          </div>
          <div className="check-row flex justify-between items-center">
            <span className="text-sm">Strong ATS matches</span>
            <b className="mono">{formatMetric(stats?.strong_matches, !loading && Boolean(stats))}</b>
          </div>
          <div className="check-row flex justify-between items-center">
            <span className="text-sm">Processing failures</span>
            <b className="mono">{formatMetric(stats?.processing_failures, !loading && Boolean(stats))}</b>
          </div>
          <p className="text-xs text-slate mt-12">
            ATS results are calculated by backend Python rules from extracted resume evidence. HR must review the evidence before making a hiring decision.
          </p>
        </section>

        <section className="card card-pad">
          <div className="section-title">Recent Job Openings</div>
          {loading ? (
            <p className="text-sm text-slate">Loading jobs…</p>
          ) : jobs.length === 0 ? (
            <p className="text-sm text-slate">No job records are available.</p>
          ) : jobs.slice(0, 6).map((job) => (
            <div key={job.id} className="check-row flex justify-between items-center gap-12">
              <div>
                <b className="text-sm">{job.title || 'Untitled role'}</b>
                <div className="text-xs text-slate mt-6">
                  {[job.department, job.location].filter(Boolean).join(' · ') || 'Job details not provided'}
                </div>
              </div>
              <span className="badge badge-indigo">{job.status || 'Unknown'}</span>
            </div>
          ))}
          <button className="btn btn-ghost btn-sm mt-12" onClick={() => navigate('/jobs')}>View all jobs</button>
        </section>
      </div>

      <section className="card card-pad">
        <div className="section-title">Metrics not yet connected</div>
        <p className="text-sm text-slate">
          Assessment and interview totals display as “Not available” until those modules persist their records and expose reporting endpoints. Final decisions are counted from saved application outcomes.
        </p>
      </section>
    </div>
  );
}
