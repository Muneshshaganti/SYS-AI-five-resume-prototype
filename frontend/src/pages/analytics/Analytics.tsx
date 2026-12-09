import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';

type AnalyticsData = {
  generated_from: string;
  totals: Record<string, number>;
  application_status: Record<string, number>;
  processing_status: Record<string, number>;
  ats_status: Record<string, number>;
  assessment_status: Record<string, number>;
  assessment_attempt_status: Record<string, number>;
  assessment_review_status: Record<string, number>;
  interview_status: Record<string, number>;
  interview_scorecards: Record<string, number>;
};

const Metric = ({ label, value }: { label: string; value: number | undefined }) => (
  <div className="card card-pad"><div className="val mono">{(value ?? 0).toLocaleString()}</div><div className="lbl">{label}</div></div>
);

const Distribution = ({ title, values }: { title: string; values: Record<string, number> }) => {
  const entries = Object.entries(values || {}).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, count]) => count));
  return <section className="card card-pad">
    <div className="section-title">{title}</div>
    {entries.length === 0 ? <p className="text-sm text-slate">No records yet.</p> : entries.map(([name, count]) => (
      <div key={name} className="mb-12">
        <div className="flex justify-between text-sm mb-6"><span>{name.replaceAll('_', ' ')}</span><b className="mono">{count.toLocaleString()}</b></div>
        <div className="hbar-track"><div className="hbar-fill" style={{ width: (count / max * 100) + '%' }} /></div>
      </div>
    ))}
  </section>;
};

export default function Analytics() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const response = await api.get('/platform/analytics/overview');
      setData(response.data);
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Analytics could not be loaded from PostgreSQL.');
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  return <div className="w-full">
    <div className="page-header"><div><h1>Recruitment Analytics</h1><div className="sub">Live aggregates calculated from persisted recruitment, ATS, assessment and interview records.</div></div><button className="btn btn-outline" onClick={() => void load()} disabled={loading}>Refresh</button></div>
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    {loading ? <div className="card card-pad">Loading analytics…</div> : data && <>
      <p className="text-xs text-slate mb-12">Source: {data.generated_from}. Figures are database counts, not forecasts or sample values.</p>
      <div className="grid-3 mb-20">
        <Metric label="Candidates" value={data.totals.candidates} />
        <Metric label="Open jobs" value={data.totals.open_jobs} />
        <Metric label="Applications" value={data.totals.applications} />
        <Metric label="Latest ATS results" value={data.totals.latest_ats_results} />
        <Metric label="Assessment invitations" value={data.totals.assessment_invitations} />
        <Metric label="Assessment submissions" value={data.totals.assessment_submissions} />
        <Metric label="Interviews" value={data.totals.interviews} />
        <Metric label="Completed interviews" value={data.totals.completed_interviews} />
        <Metric label="Scorecards submitted" value={data.totals.scorecards_submitted} />
      </div>
      <div className="grid-2 mb-20">
        <Distribution title="Application outcomes" values={data.application_status} />
        <Distribution title="Resume processing" values={data.processing_status} />
        <Distribution title="ATS screening outcomes" values={data.ats_status} />
        <Distribution title="Assessment invitations" values={data.assessment_status} />
        <Distribution title="Assessment attempts" values={data.assessment_attempt_status} />
        <Distribution title="Assessment HR review" values={data.assessment_review_status} />
        <Distribution title="Interview status" values={data.interview_status} />
        <Distribution title="Interview scorecards" values={data.interview_scorecards} />
      </div>
    </>}
  </div>;
}
