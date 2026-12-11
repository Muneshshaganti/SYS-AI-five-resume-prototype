import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';
import {
  AnalyticsOverview,
  countRows,
  HorizontalBars,
  JobPerformanceTable,
  MetricCard,
  ScoreDistribution,
  StatusDonut,
} from '../../components/analytics/OverviewCharts';

export default function Analytics() {
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = await api.get('/platform/analytics/overview');
      setData(response.data);
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Analytics could not be loaded from PostgreSQL.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Recruitment Analytics</h1>
          <div className="sub">Recruitment, ATS, assessment and interview performance from persisted records.</div>
          <div className="text-xs text-slate mt-6">Source: PostgreSQL · No mock or forecast values.</div>
        </div>
        <button className="btn btn-outline" onClick={() => void load()} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
      {loading && !data ? <div className="card card-pad">Loading analytics…</div> : null}

      {data && (
        <>
          <div className="grid-3 mb-20">
            <MetricCard label="Candidates" value={data.totals.candidates} accent="#3156A6" />
            <MetricCard label="Total jobs" value={data.totals.jobs} accent="#3156A6" />
            <MetricCard label="Open jobs" value={data.totals.open_jobs} accent="#159A83" />
            <MetricCard label="Applications" value={data.totals.applications} accent="#3156A6" />
            <MetricCard label="Latest ATS results" value={data.totals.latest_ats_results} accent="#7C66B5" />
            <MetricCard
              label="Average ATS score"
              value={data.totals.average_ats_score == null ? '—' : data.totals.average_ats_score + '/100'}
              helper="Only numeric, completed ATS scores"
              accent="#159A83"
            />
            <MetricCard label="Assessment invitations" value={data.totals.assessment_invitations} accent="#D49A32" />
            <MetricCard label="Assessment submissions" value={data.totals.assessment_submissions} accent="#D49A32" />
            <MetricCard label="Interviews" value={data.totals.interviews} helper={data.totals.completed_interviews + ' completed'} accent="#7C66B5" />
          </div>

          <div className="grid-2 mb-16">
            <ScoreDistribution rows={countRows(data.ats_score_distribution)} />
            <StatusDonut
              title="Application outcomes"
              subtitle="Distribution of current application statuses."
              rows={countRows(data.application_status)}
            />
          </div>

          <div className="grid-2 mb-16">
            <HorizontalBars title="ATS screening outcomes" rows={countRows(data.ats_status)} color="#159A83" />
            <HorizontalBars title="Resume processing status" rows={countRows(data.processing_status)} color="#D49A32" />
          </div>

          <div className="grid-2 mb-16">
            <HorizontalBars title="Assessment invitations" rows={countRows(data.assessment_status)} color="#3156A6" />
            <HorizontalBars title="Assessment attempts" rows={countRows(data.assessment_attempt_status)} color="#7C66B5" />
          </div>

          <div className="grid-2 mb-16">
            <HorizontalBars title="Assessment HR review" rows={countRows(data.assessment_review_status)} color="#D49A32" />
            <HorizontalBars title="Interview status" rows={countRows(data.interview_status)} color="#3156A6" />
          </div>

          <div className="grid-2 mb-16">
            <HorizontalBars title="Interview scorecards" rows={countRows(data.interview_scorecards)} color="#159A83" />
            <HorizontalBars
              title="Candidates by location"
              subtitle="Candidate profile location, not inferred from IP or resume."
              rows={data.candidate_locations || []}
              color="#3156A6"
              emptyLabel="No candidate location data has been recorded."
            />
          </div>

          <div className="grid-2 mb-16">
            <HorizontalBars
              title="Applicant-reported experience"
              subtitle="Self-reported application form values grouped into broad bands; not verified employment history."
              rows={countRows(data.candidate_experience)}
              color="#7C66B5"
              emptyLabel="No usable applicant-reported experience values are available."
            />
            <HorizontalBars
              title="Most matched skills"
              subtitle="Counts are based on skills present in the latest ATS matched-skill results."
              rows={data.top_matched_skills || []}
              color="#159A83"
              emptyLabel="No matched-skill data is available yet."
            />
          </div>

          <JobPerformanceTable jobs={data.top_jobs || []} />
        </>
      )}
    </div>
  );
}
