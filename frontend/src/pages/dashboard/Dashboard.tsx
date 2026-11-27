import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../lib/auth';
import { api } from '../../lib/api';
import { legacyHelpers } from '../../lib/legacy-html';

export default function Dashboard() {
  const navigate = useNavigate();
  const { user } = useAuth();

  // Real Data states
  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({
    totalApplicants: 4012,
    atsScreened: 3400,
    strongMatch: 486,
    assessmentSent: 50,
    examsCompleted: 37,
    recommended: 14,
  });
  const [activeJobs, setActiveJobs] = useState<any[]>([]);

  useEffect(() => {
    // Fetch data from real backend endpoint
    const fetchData = async () => {
      try {
        const response = await api.get('/jobs');
        setActiveJobs(response.data.jobs || []);
      } catch (err) {
        console.error('Failed to fetch dashboard data', err);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, []);

  const today = new Date().toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' });

  // Use the extracted legacy HTML helpers to maintain 100% fidelity without rewriting the complex SVG graphs yet.
  // We can dynamically inject real data where possible.

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Good morning, {user?.full_name?.split(' ')[0] || 'User'} 👋</h1>
          <div className="sub">Here's your hiring overview — {today}</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" onClick={() => navigate('/analytics')}>📊 Analytics</button>
          <button className="btn btn-primary" onClick={() => navigate('/jobs/new')}>+ Create Job</button>
        </div>
      </div>

      <div className="kpi-grid">
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.kpi(stats.totalApplicants.toLocaleString(), 'Total Applicants', '+8% vs last month', 'up') }} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.kpi(stats.atsScreened.toLocaleString(), 'ATS Screened', '85% processed', 'up') }} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.kpi(stats.strongMatch.toLocaleString(), 'Strong Match', 'Score ≥ 80', 'up') }} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.kpi(stats.assessmentSent.toLocaleString(), 'Assessment Sent', 'Invitations dispatched', '') }} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.kpi(stats.examsCompleted.toLocaleString(), 'Exams Completed', '74% completion rate', 'up') }} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.kpi(stats.recommended.toLocaleString(), 'Recommended', 'AI + HR final list', 'up') }} />
      </div>

      <div className="grid-2 mb-20">
        <div className="card card-pad">
          <div className="section-title">Recruitment Pipeline <span className="hint">All active jobs</span></div>
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.pipeRow('Applied', stats.totalApplicants.toLocaleString(), 100, 'var(--indigo)') }} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.pipeRow('ATS Screened', stats.atsScreened.toLocaleString(), 85, 'var(--indigo)') }} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.pipeRow('Strong + Good Match', '1,120', 28, 'var(--gold)') }} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.pipeRow('Assessment Invited', stats.assessmentSent.toLocaleString(), 1.2, 'var(--amber)') }} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.pipeRow('Exams Completed', stats.examsCompleted.toLocaleString(), 0.9, 'var(--green)') }} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.pipeRow('Final Recommended', stats.recommended.toLocaleString(), 0.3, 'var(--green)') }} />
        </div>
        <div className="card card-pad">
          <div className="section-title">ATS Score Distribution</div>
          <div className="vbars" dangerouslySetInnerHTML={{ __html:
            legacyHelpers.vbar('0–20','12',6) +
            legacyHelpers.vbar('21–40','58',22) +
            legacyHelpers.vbar('41–60','410',55) +
            legacyHelpers.vbar('61–80','1,240',85) +
            legacyHelpers.vbar('81–100', stats.strongMatch.toLocaleString(),100)
          }} />
          <div className="flex justify-between mt-8 text-xs text-slate"><span>Score Range</span><span>Candidates</span></div>
        </div>
      </div>

      <div className="grid-3">
        <div className="card card-pad">
          <div className="section-title">Candidates by Location</div>
          <div dangerouslySetInnerHTML={{ __html:
            legacyHelpers.hbar('Hyderabad','1,240',100) +
            legacyHelpers.hbar('Bengaluru','980',79) +
            legacyHelpers.hbar('Pune','610',49) +
            legacyHelpers.hbar('Remote','1,182',95)
          }} />
        </div>
        <div className="card card-pad">
          <div className="section-title">Top Skills Detected</div>
          <div dangerouslySetInnerHTML={{ __html:
            legacyHelpers.hbar('SQL','2,410',100) +
            legacyHelpers.hbar('Python','1,890',78) +
            legacyHelpers.hbar('Power BI','1,120',46) +
            legacyHelpers.hbar('Stakeholder Mgmt','980',41)
          }} />
        </div>
        <div className="card card-pad">
          <div className="section-title">Active Jobs</div>

          {loading ? (
            <div className="text-xs text-slate mt-6">Loading jobs...</div>
          ) : activeJobs.length === 0 ? (
            <div className="text-xs text-slate mt-6">No active jobs found.</div>
          ) : (
            activeJobs.slice(0, 4).map((job, idx) => (
              <div key={job.id || idx} className="check-row" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px', borderBottom: '1px solid var(--hairline)' }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: '13px', cursor: 'pointer' }} onClick={() => navigate('/jobs/new')}>{job.title}</div>
                  <div className="text-xs text-slate mt-6" style={{ marginTop: '4px' }}>{job.department} • {job.location}</div>
                </div>
                <span className="badge badge-indigo">{job.status || 'Active'}</span>
              </div>
            ))
          )}

          <button className="btn btn-ghost btn-sm mt-12" onClick={() => navigate('/jobs/new')}>+ Post New Job →</button>
        </div>
      </div>
    </div>
  );
}
