import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export type CountItem = { label: string; count: number };
export type JobMetric = {
  job_id: number;
  title: string;
  department: string;
  status: string;
  applications: number;
  ats_completed: number;
  strong_matches: number;
};

export type AnalyticsOverview = {
  generated_from: string;
  totals: {
    candidates: number;
    jobs: number;
    open_jobs: number;
    applications: number;
    latest_ats_results: number;
    assessment_invitations: number;
    assessment_submissions: number;
    interviews: number;
    completed_interviews: number;
    scorecards_submitted: number;
    processing_failures?: number;
    average_ats_score?: number | null;
  };
  application_status: Record<string, number>;
  processing_status: Record<string, number>;
  ats_status: Record<string, number>;
  assessment_status: Record<string, number>;
  assessment_attempt_status: Record<string, number>;
  assessment_review_status: Record<string, number>;
  interview_status: Record<string, number>;
  interview_scorecards: Record<string, number>;
  ats_score_distribution?: Record<string, number>;
  candidate_locations?: CountItem[];
  candidate_experience?: Record<string, number>;
  top_matched_skills?: CountItem[];
  top_jobs?: JobMetric[];
};

const CHART_COLORS = ['#3156A6', '#159A83', '#E0A23B', '#C45B66', '#718096', '#7C66B5'];

export const countRows = (values?: Record<string, number>): CountItem[] =>
  Object.entries(values || {})
    .map(([label, count]) => ({ label: label.replaceAll('_', ' '), count: Number(count) || 0 }))
    .filter((item) => item.count > 0)
    .sort((a, b) => b.count - a.count);

export function MetricCard({
  label,
  value,
  helper,
  accent = '#3156A6',
}: {
  label: string;
  value: number | string | null | undefined;
  helper?: string;
  accent?: string;
}) {
  const shown = typeof value === 'number' ? value.toLocaleString('en-IN') : value ?? '—';
  return (
    <div className="card card-pad" style={{ borderTop: '3px solid ' + accent, minHeight: 104 }}>
      <div className="val mono" style={{ fontSize: 25, lineHeight: 1.2 }}>{shown}</div>
      <div className="lbl" style={{ marginTop: 7 }}>{label}</div>
      {helper ? <div className="text-xs text-slate mt-6">{helper}</div> : null}
    </div>
  );
}

export function HorizontalBars({
  title,
  subtitle,
  rows,
  color = '#3156A6',
  emptyLabel = 'No records available yet.',
}: {
  title: string;
  subtitle?: string;
  rows: CountItem[];
  color?: string;
  emptyLabel?: string;
}) {
  const total = rows.reduce((sum, item) => sum + item.count, 0);
  return (
    <section className="card card-pad">
      <div className="section-title">{title}</div>
      {subtitle ? <p className="text-xs text-slate mb-8">{subtitle}</p> : null}
      {rows.length === 0 ? (
        <div className="text-sm text-slate" style={{ padding: '38px 8px', textAlign: 'center' }}>{emptyLabel}</div>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={Math.max(190, rows.length * 38 + 28)}>
            <BarChart data={rows} layout="vertical" margin={{ top: 6, right: 16, bottom: 4, left: 8 }}>
              <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#E8EDF4" />
              <XAxis type="number" allowDecimals={false} axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: '#718096' }} />
              <YAxis type="category" dataKey="label" width={128} interval={0} axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: '#3C485B' }} />
              <Tooltip />
              <Bar dataKey="count" name="Records" fill={color} radius={[0, 7, 7, 0]} maxBarSize={20} />
            </BarChart>
          </ResponsiveContainer>
          <div className="text-xs text-slate mt-4">Total: {total.toLocaleString('en-IN')} records</div>
        </>
      )}
    </section>
  );
}

export function ScoreDistribution({
  rows,
  title = 'ATS score distribution',
}: {
  rows: CountItem[];
  title?: string;
}) {
  const chartRows = [...rows].sort((a, b) => {
    const startA = Number(a.label.match(/\\d+/)?.[0] || 0);
    const startB = Number(b.label.match(/\\d+/)?.[0] || 0);
    return startA - startB;
  });
  const total = chartRows.reduce((sum, item) => sum + item.count, 0);
  return (
    <section className="card card-pad">
      <div className="section-title">{title}</div>
      <p className="text-xs text-slate mb-8">Latest numeric ATS result per application. Pending and manual-review results are not included.</p>
      {total === 0 ? (
        <div className="text-sm text-slate" style={{ padding: '38px 8px', textAlign: 'center' }}>No scored ATS results yet.</div>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={236}>
            <BarChart data={chartRows} margin={{ top: 18, right: 12, bottom: 4, left: -18 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E8EDF4" />
              <XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: '#3C485B' }} />
              <YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: '#718096' }} />
              <Tooltip />
              <Bar dataKey="count" name="Candidates" fill="#3156A6" radius={[7, 7, 0, 0]} maxBarSize={46} />
            </BarChart>
          </ResponsiveContainer>
          <div className="text-xs text-slate">Scored applications: {total.toLocaleString('en-IN')}</div>
        </>
      )}
    </section>
  );
}

export function StatusDonut({
  title,
  rows,
  subtitle,
}: {
  title: string;
  rows: CountItem[];
  subtitle?: string;
}) {
  const total = rows.reduce((sum, item) => sum + item.count, 0);
  return (
    <section className="card card-pad">
      <div className="section-title">{title}</div>
      {subtitle ? <p className="text-xs text-slate mb-8">{subtitle}</p> : null}
      {total === 0 ? (
        <div className="text-sm text-slate" style={{ padding: '38px 8px', textAlign: 'center' }}>No records available yet.</div>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={230}>
            <PieChart>
              <Pie data={rows} dataKey="count" nameKey="label" innerRadius={54} outerRadius={82} paddingAngle={2}>
                {rows.map((item, index) => <Cell key={item.label} fill={CHART_COLORS[index % CHART_COLORS.length]} />)}
              </Pie>
              <Tooltip />
              <Legend verticalAlign="bottom" height={38} wrapperStyle={{ fontSize: 11 }} />
            </PieChart>
          </ResponsiveContainer>
          <div className="text-xs text-slate">Total: {total.toLocaleString('en-IN')} records</div>
        </>
      )}
    </section>
  );
}

export function JobPerformanceTable({ jobs }: { jobs: JobMetric[] }) {
  return (
    <section className="card card-pad">
      <div className="section-title">Job performance</div>
      <p className="text-xs text-slate mb-8">Application and screening counts by job opening, using saved records.</p>
      {jobs.length === 0 ? (
        <div className="text-sm text-slate" style={{ padding: '28px 8px', textAlign: 'center' }}>Create a job opening to see its application activity.</div>
      ) : (
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
            <thead>
              <tr style={{ color: '#718096', textAlign: 'left', borderBottom: '1px solid #E8EDF4' }}>
                <th style={{ padding: '9px 8px' }}>Job opening</th>
                <th style={{ padding: '9px 8px', textAlign: 'right' }}>Applications</th>
                <th style={{ padding: '9px 8px', textAlign: 'right' }}>ATS done</th>
                <th style={{ padding: '9px 8px', textAlign: 'right' }}>Strong matches</th>
                <th style={{ padding: '9px 8px' }}>Status</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.job_id} style={{ borderBottom: '1px solid #F0F3F7' }}>
                  <td style={{ padding: '11px 8px', minWidth: 190 }}>
                    <b>{job.title}</b>
                    <div className="text-xs text-slate mt-4">{job.department || 'Department not set'}</div>
                  </td>
                  <td className="mono" style={{ padding: '11px 8px', textAlign: 'right' }}>{job.applications.toLocaleString('en-IN')}</td>
                  <td className="mono" style={{ padding: '11px 8px', textAlign: 'right' }}>{job.ats_completed.toLocaleString('en-IN')}</td>
                  <td className="mono" style={{ padding: '11px 8px', textAlign: 'right' }}>{job.strong_matches.toLocaleString('en-IN')}</td>
                  <td style={{ padding: '11px 8px' }}><span className="badge badge-indigo">{job.status || 'Unknown'}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
