import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../lib/auth';
import { api } from '../../lib/api';
import AsyncState from '../../components/ui/AsyncState';
import {
  AnalyticsOverview,
  countRows,
  HorizontalBars,
  JobPerformanceTable,
  MetricCard,
  ScoreDistribution,
  StatusDonut,
} from '../../components/analytics/OverviewCharts';

const value = (record: Record<string, number> | undefined, key: string) => Number(record?.[key] || 0);

export default function Dashboard() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = await api.get('/platform/analytics/overview');
      setData(response.data);
    } catch (requestError: unknown) {
      console.error('Dashboard analytics could not be loaded', requestError);
      const message = requestError && typeof requestError === 'object' && 'response' in requestError
        ? (requestError as { response?: { data?: { detail?: string } } }).response?.data?.detail
        : undefined;
      setError(message || 'Dashboard data could not be loaded. Check API access and database availability.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const needsAttention = useMemo(() => {
    if (!data) return 0;
    return value(data.ats_status, 'REVIEW_REQUIRED')
      + value(data.ats_status, 'PENDING_EVIDENCE')
      + value(data.ats_status, 'MANUAL_REVIEW')
      + Number(data.totals.processing_failures || 0);
  }, [data]);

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
          <div className="sub">Hiring overview · {today}</div>
          <div className="text-xs text-slate mt-6">Live figures from saved recruitment and assessment records.</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" type="button" onClick={() => navigate('/analytics')}>Detailed analytics</button>
          <button className="btn btn-outline" type="button" onClick={() => void load()} disabled={loading}>
            {loading ? 'Refreshing…' : 'Refresh'}
          </button>
          <button className="btn btn-primary" type="button" onClick={() => navigate('/jobs/new')}>Create Job</button>
        </div>
      </div>

      {error && data && (
        <div className="alert alert-amber mb-16" role="alert">
          The latest refresh failed. Previously loaded figures are still shown. {error}
        </div>
      )}
      {loading && !data && (
        <AsyncState kind="loading" title="Loading hiring overview"
          description="Retrieving saved candidates, applications, screening and assessment totals." />
      )}
      {!loading && !data && error && (
        <AsyncState kind="error" title="Dashboard data is unavailable" description={error}
          onRetry={() => void load()} />
      )}
      {!loading && !data && !error && (
        <AsyncState kind="empty" title="No dashboard data returned"
          description="The analytics endpoint did not return an overview. Refresh the page or check the API response."
          onRetry={() => void load()} />
      )}

      {data && (
        <>
          <div className="grid-3 mb-20">
            <MetricCard label="Total candidates" value={data.totals.candidates} helper="Unique candidate profiles" accent="#3156A6" />
            <MetricCard label="Open jobs" value={data.totals.open_jobs} helper="Currently published openings" accent="#159A83" />
            <MetricCard label="Applications" value={data.totals.applications} helper="Applications saved in the system" accent="#3156A6" />
            <MetricCard label="ATS evaluated" value={data.totals.latest_ats_results} helper="Latest result per application" accent="#7C66B5" />
            <MetricCard label="Strong matches" value={value(data.ats_status, 'STRONG_MATCH')} helper="Still require HR review" accent="#159A83" />
            <MetricCard label="Needs attention" value={needsAttention} helper="Pending evidence, manual review, or processing failures" accent="#C45B66" />
          </div>

          <div className="grid-2 mb-16">
            <ScoreDistribution rows={countRows(data.ats_score_distribution)} />
            <StatusDonut title="Applications by status"
              subtitle="Current application status in the recruitment pipeline."
              rows={countRows(data.application_status)} />
          </div>

          <div className="grid-2 mb-16">
            <HorizontalBars title="ATS screening outcomes"
              subtitle="Latest screening result for each application."
              rows={countRows(data.ats_status)} color="#159A83" />
            <HorizontalBars title="Resume processing"
              subtitle="Processing state of submitted applications."
              rows={countRows(data.processing_status)} color="#D49A32" />
          </div>

          <div className="grid-2 mb-16">
            <HorizontalBars title="Candidates by location"
              subtitle="Candidate profile locations; records without a location are omitted."
              rows={data.candidate_locations || []} color="#3156A6"
              emptyLabel="No candidate location data has been recorded." />
            <HorizontalBars title="Applicant-reported experience"
              subtitle="Self-reported experience grouped into broad bands. This is not ATS-verified experience."
              rows={countRows(data.candidate_experience)} color="#7C66B5"
              emptyLabel="No applicant-reported experience data has been recorded." />
          </div>

          <div className="grid-2 mb-16">
            <HorizontalBars title="Most matched skills"
              subtitle="Skills appearing in the latest ATS matched-skill results."
              rows={data.top_matched_skills || []} color="#159A83"
              emptyLabel="Matched skills will appear after ATS results are available." />
            <section className="card card-pad">
              <h2 className="section-title">Hiring activity at a glance</h2>
              <div className="check-row flex justify-between items-center">
                <span className="text-sm">Assessment invitations</span>
                <b className="mono">{(data.totals.assessment_invitations || 0).toLocaleString('en-IN')}</b>
              </div>
              <div className="check-row flex justify-between items-center">
                <span className="text-sm">Assessment submissions</span>
                <b className="mono">{(data.totals.assessment_submissions || 0).toLocaleString('en-IN')}</b>
              </div>
              <div className="check-row flex justify-between items-center">
                <span className="text-sm">Interviews scheduled / recorded</span>
                <b className="mono">{(data.totals.interviews || 0).toLocaleString('en-IN')}</b>
              </div>
              <div className="check-row flex justify-between items-center">
                <span className="text-sm">Completed interviews</span>
                <b className="mono">{(data.totals.completed_interviews || 0).toLocaleString('en-IN')}</b>
              </div>
              <div className="check-row flex justify-between items-center">
                <span className="text-sm">Interview scorecards submitted</span>
                <b className="mono">{(data.totals.scorecards_submitted || 0).toLocaleString('en-IN')}</b>
              </div>
              <p className="text-xs text-slate mt-12">
                Use Detailed analytics for the full status breakdown. Counts are separate stage totals, not a conversion funnel.
              </p>
            </section>
          </div>

          <JobPerformanceTable jobs={data.top_jobs || []} />
        </>
      )}
    </div>
  );
}
