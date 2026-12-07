
import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../lib/auth';
import { api } from '../../lib/api';

interface CandidateRecord {
  id: string;
  full_name?: string;
  status?: string;
  ats_score?: number | { total_score?: number };
  applications?: Array<{ ats_score?: { total_score?: number }; status?: string }>;
}

interface JobRecord {
  id: string;
  title?: string;
  department?: string;
  location?: string;
  status?: string;
  applicant_count?: number;
  applications_count?: number;
}

const asRows = <T,>(payload: any, key: string): T[] => {
  if (Array.isArray(payload)) return payload as T[];
  if (Array.isArray(payload?.[key])) return payload[key] as T[];
  if (Array.isArray(payload?.items)) return payload.items as T[];
  return [];
};

const scoreOf = (candidate: CandidateRecord): number | null => {
  const raw = typeof candidate.ats_score === 'number'
    ? candidate.ats_score
    : candidate.ats_score?.total_score ?? candidate.applications?.[0]?.ats_score?.total_score;
  const parsed = Number(raw);
  return raw !== null && raw !== undefined && Number.isFinite(parsed) ? parsed : null;
};

const statusOf = (candidate: CandidateRecord) =>
  String(candidate.status || candidate.applications?.[0]?.status || 'APPLIED').toUpperCase();

export default function Dashboard() {
  const navigate = useNavigate();
  const { user } = useAuth();

  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [candidates, setCandidates] = useState<CandidateRecord[]>([]);
  const [jobsLoaded, setJobsLoaded] = useState(false);
  const [candidatesLoaded, setCandidatesLoaded] = useState(false);
  const [jobsError, setJobsError] = useState('');
  const [candidatesError, setCandidatesError] = useState('');

  useEffect(() => {
    let active = true;

    const load = async () => {
      const [jobsResult, candidatesResult] = await Promise.allSettled([
        api.get('/jobs'),
        api.get('/resume-intake/candidates'),
      ]);

      if (!active) return;

      if (jobsResult.status === 'fulfilled') {
        setJobs(asRows<JobRecord>(jobsResult.value.data, 'jobs'));
      } else {
        console.error('Failed to load dashboard jobs', jobsResult.reason);
        setJobsError('Job metrics are unavailable because the jobs API could not be reached.');
      }

      setJobsLoaded(true);

      if (candidatesResult.status === 'fulfilled') {
        setCandidates(asRows<CandidateRecord>(candidatesResult.value.data, 'candidates'));
      } else {
        console.error('Failed to load dashboard candidates', candidatesResult.reason);
        setCandidatesError('Candidate metrics are unavailable because the candidates API could not be reached.');
      }

      setCandidatesLoaded(true);
    };

    void load();

    return () => {
      active = false;
    };
  }, []);

  const metrics = useMemo(() => {
    const scores = candidates
      .map(scoreOf)
      .filter((score): score is number => score !== null);

    const statuses = candidates.map(statusOf);

    // Include approved jobs in the Open Jobs count
    const openJobs = jobs.filter((job) =>
      ['OPEN', 'ACTIVE', 'PUBLISHED', 'APPROVED'].includes(
        String(job.status || '').trim().toUpperCase()
      )
    );

    return {
      totalApplicants: candidates.length,
      scored: scores.length,
      strongMatches: scores.filter((score) => score >= 80).length,
      shortlisted: statuses.filter(
        (status) => status.includes('SHORTLIST') || status.includes('SELECT')
      ).length,
      rejected: statuses.filter((status) => status.includes('REJECT')).length,
      openJobs: openJobs.length,
    };
  }, [jobs, candidates]);

  const today = new Date().toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });

  const kpis = [
    {
      label: 'Candidate Records',
      value: candidatesLoaded ? metrics.totalApplicants.toLocaleString() : '—',
      detail: 'From recruitment API',
      tone: 'stripe-indigo',
    },
    {
      label: 'Open Jobs',
      value: jobsLoaded ? metrics.openJobs.toLocaleString() : '—',
      detail: 'Approved / active roles',
      tone: 'stripe-green',
    },
    {
      label: 'ATS Scored',
      value: candidatesLoaded ? metrics.scored.toLocaleString() : '—',
      detail: 'Candidates with a score',
      tone: 'stripe-gold',
    },
    {
      label: 'Strong Matches',
      value: candidatesLoaded ? metrics.strongMatches.toLocaleString() : '—',
      detail: 'Score ≥ 80',
      tone: 'stripe-green',
    },
    {
      label: 'Shortlisted',
      value: candidatesLoaded ? metrics.shortlisted.toLocaleString() : '—',
      detail: 'Based on candidate status',
      tone: 'stripe-indigo',
    },
    {
      label: 'Rejected',
      value: candidatesLoaded ? metrics.rejected.toLocaleString() : '—',
      detail: 'Based on candidate status',
      tone: 'stripe-red',
    },
  ];

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Welcome, {user?.full_name?.split(' ')[0] || 'HR Team'} 👋</h1>
          <div className="sub">Recruitment overview · {today}</div>
        </div>

        <div className="flex gap-8">
          <button className="btn btn-outline" onClick={() => navigate('/analytics')}>
            Analytics
          </button>
          <button className="btn btn-primary" onClick={() => navigate('/jobs/new')}>
            + Create Job
          </button>
        </div>
      </div>

      {(jobsError || candidatesError) && (
        <div className="alert alert-amber mb-20" role="alert">
          <span className="alert-icon">⚠️</span>
          <span>{[jobsError, candidatesError].filter(Boolean).join(' ')}</span>
        </div>
      )}

      <div className="kpi-grid">
        {kpis.map((kpi) => (
          <div key={kpi.label} className={`card card-pad ${kpi.tone}`}>
            <div className="val mono" style={{ fontSize: '22px' }}>
              {kpi.value}
            </div>
            <div className="lbl">{kpi.label}</div>
            <div className="text-xs text-slate mt-6">{kpi.detail}</div>
          </div>
        ))}
      </div>

      <div className="grid-2 mb-20">
        <div className="card card-pad">
          <div className="section-title">Recruitment Pipeline</div>

          {[
            ['Applied / Candidate Records', candidatesLoaded ? metrics.totalApplicants : null],
            ['ATS Scored', candidatesLoaded ? metrics.scored : null],
            ['Strong Matches', candidatesLoaded ? metrics.strongMatches : null],
            ['Shortlisted', candidatesLoaded ? metrics.shortlisted : null],
            ['Rejected', candidatesLoaded ? metrics.rejected : null],
          ].map(([label, value]) => (
            <div key={String(label)} className="check-row flex justify-between items-center">
              <span className="text-sm">{label}</span>
              <b className="mono">
                {value === null ? '—' : Number(value).toLocaleString()}
              </b>
            </div>
          ))}

          <p className="text-xs text-slate mt-12">
            Stage counts are derived from the candidate API status field.
            Invitation and exam completion counts require their own backend reporting endpoints.
          </p>
        </div>

        <div className="card card-pad">
          <div className="section-title">Job Openings</div>

          {!jobsLoaded ? (
            <div className="text-sm text-slate">Loading jobs…</div>
          ) : jobs.length === 0 ? (
            <div className="text-sm text-slate">
              No job records returned by the API.
            </div>
          ) : (
            jobs.slice(0, 6).map((job) => (
              <div
                key={job.id}
                className="check-row flex justify-between items-center gap-12"
              >
                <div>
                  <b className="text-sm">{job.title || 'Untitled role'}</b>
                  <div className="text-xs text-slate mt-6">
                    {[job.department, job.location].filter(Boolean).join(' · ') || 'Job details not provided'}
                  </div>
                </div>
                <span className="badge badge-indigo">
                  {job.status || 'Unknown'}
                </span>
              </div>
            ))
          )}

          <button
            className="btn btn-ghost btn-sm mt-12"
            onClick={() => navigate('/jobs')}
          >
            View All Jobs →
          </button>
        </div>
      </div>

      <div className="card card-pad">
        <div className="section-title">Operational Checks</div>

        <div className="grid-3">
          <div>
            <b className="text-sm">Resume processing</b>
            <p className="text-xs text-slate mt-6">
              The S3 → SQS → Lambda screening worker is monitored in AWS.
              Queue health is not yet exposed in this UI.
            </p>
          </div>

          <div>
            <b className="text-sm">Assessment delivery</b>
            <p className="text-xs text-slate mt-6">
              Invitation delivery and exam completion metrics need a reporting API before they can be shown here.
            </p>
          </div>

          <div>
            <b className="text-sm">Human review</b>
            <p className="text-xs text-slate mt-6">
              AI scores are decision support. HR must review supporting evidence before a hiring decision.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
