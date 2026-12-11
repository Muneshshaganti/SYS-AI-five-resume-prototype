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
    <article className="card card-pad analytics-metric" aria-label={label + ': ' + shown} style={{ borderTop: '3px solid ' + accent, minHeight: 104 }}>
      <div className="val mono" style={{ fontSize: 25, lineHeight: 1.2 }}>{shown}</div>
      <div className="lbl" style={{ marginTop: 7 }}>{label}</div>
      {helper ? <div className="text-xs text-slate mt-6">{helper}</div> : null}
    </article>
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
  const chartSummary = rows.map((item) => item.label + ': ' + item.count).join('; ');
  return (
    <section className="card card-pad analytics-chart" aria-label={title}>
      <h2 className="section-title">{title}</h2>
      {subtitle ? <p className="text-xs text-slate mb-8">{subtitle}</p> : null}
      {rows.length === 0 ? (
        <div className="analytics-chart__empty" role="status">{emptyLabel}</div>
      ) : (
        <>
          <p className="sr-only">{title} data: {chartSummary}</p>
          <ResponsiveContainer width="100%" height={Math.max(190, rows.length * 38 + 28)}>
            <BarChart accessibilityLayer data={rows} layout="vertical" margin={{ top: 6, right: 16, bottom: 4, left: 8 }}>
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
    const startA = Number(a.label.match(/\d+/)?.[0] || 0);
    const startB = Number(b.label.match(/\d+/)?.[0] || 0);
    return startA - startB;
  });
  const total = chartRows.reduce((sum, item) => sum + item.count, 0);
  const chartSummary = chartRows.map((item) => item.label + ': ' + item.count).join('; ');
  return (
    <section className="card card-pad analytics-chart" aria-label={title}>
      <h2 className="section-title">{title}</h2>
      <p className="text-xs text-slate mb-8">Latest numeric ATS result per application. Pending and manual-review results are not included.</p>
      {total === 0 ? (
        <div className="analytics-chart__empty" role="status">No scored ATS results yet.</div>
      ) : (
        <>
          <p className="sr-only">{title} data: {chartSummary}</p>
          <ResponsiveContainer width="100%" height={236}>
            <BarChart accessibilityLayer data={chartRows} margin={{ top: 18, right: 12, bottom: 4, left: -18 }}>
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
  const chartSummary = rows.map((item) => item.label + ': ' + item.count).join('; ');
  return (
    <section className="card card-pad analytics-chart" aria-label={title}>
      <h2 className="section-title">{title}</h2>
      {subtitle ? <p className="text-xs text-slate mb-8">{subtitle}</p> : null}
      {total === 0 ? (
        <div className="analytics-chart__empty" role="status">No records available yet.</div>
      ) : (
        <>
          <p className="sr-only">{title} data: {chartSummary}</p>
          <ResponsiveContainer width="100%" height={230}>
            <PieChart accessibilityLayer>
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
    <section className="card card-pad analytics-chart" aria-label="Job performance">
      <h2 className="section-title">Job performance</h2>
      <p className="text-xs text-slate mb-8">Application and screening counts by job opening, using saved records.</p>
      {jobs.length === 0 ? (
        <div className="analytics-chart__empty" role="status">Create a job opening to see its application activity.</div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Job opening</th>
                <th scope="col" className="text-right">Applications</th>
                <th scope="col" className="text-right">ATS done</th>
                <th scope="col" className="text-right">Strong matches</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.job_id}>
                  <td>
                    <b>{job.title}</b>
                    <div className="text-xs text-slate mt-4">{job.department || 'Department not set'}</div>
                  </td>
                  <td className="mono text-right">{job.applications.toLocaleString('en-IN')}</td>
                  <td className="mono text-right">{job.ats_completed.toLocaleString('en-IN')}</td>
                  <td className="mono text-right">{job.strong_matches.toLocaleString('en-IN')}</td>
                  <td><span className="badge badge-indigo">{job.status || 'Unknown'}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
