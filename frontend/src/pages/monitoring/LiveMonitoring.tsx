import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';

type ExamSession = {
  attempt_id: number;
  invitation_id: number;
  application_id: number;
  candidate_name: string;
  candidate_email?: string | null;
  job_id?: number | null;
  job_title: string;
  assessment_title: string;
  status: 'IN_PROGRESS' | 'TIME_EXPIRED' | string;
  started_at: string;
  expires_at: string;
  last_saved_at?: string | null;
  last_activity_at: string;
  answered_questions: number;
  total_questions: number;
  progress_pct: number;
};

type MonitoringResponse = {
  observed_at: string;
  total: number;
  active_count: number;
  expired_count: number;
  sessions: ExamSession[];
};

const dateTime = (value?: string | null) => value
  ? new Date(value).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
  : 'Not available';

function sessionState(session: ExamSession) {
  return session.status === 'TIME_EXPIRED'
    ? { label: 'Time expired · awaiting finalization', tone: 'badge badge-amber' }
    : { label: 'In progress', tone: 'badge badge-green' };
}

export default function LiveMonitoring() {
  const [data, setData] = useState<MonitoringResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async (background = false) => {
    if (background) setRefreshing(true);
    else setLoading(true);
    setError('');
    try {
      const response = await api.get('/assessments/monitoring/sessions');
      setData(response.data);
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Active exam sessions could not be loaded.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => { void load(true); }, 15000);
    return () => window.clearInterval(timer);
  }, [load]);

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Live Exam Monitoring</h1>
          <div className="sub">Monitor persisted candidate exam attempts, saved-answer progress and time limits.</div>
        </div>
        <button className="btn btn-outline" type="button" onClick={() => void load(true)} disabled={loading || refreshing}>
          {refreshing ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      <div className="alert alert-indigo mb-16" role="note">
        This screen monitors exam-session state only. Webcam capture, browser-focus telemetry, identity matching, suspicious-activity detection and automated proctoring actions are not configured. No proctoring events are inferred or fabricated.
      </div>

      {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}

      {loading ? (
        <div className="card card-pad text-sm text-slate" role="status">Loading live exam sessions…</div>
      ) : (
        <>
          <div className="grid-3 mb-16">
            <div className="card card-pad stripe-indigo">
              <div className="val mono">{data?.total ?? 0}</div>
              <div className="lbl">Open exam attempts</div>
            </div>
            <div className="card card-pad stripe-green">
              <div className="val mono">{data?.active_count ?? 0}</div>
              <div className="lbl">Within time limit</div>
            </div>
            <div className="card card-pad stripe-amber">
              <div className="val mono">{data?.expired_count ?? 0}</div>
              <div className="lbl">Past expiry</div>
            </div>
          </div>

          <section className="card card-pad">
            <div className="flex justify-between items-center gap-8 flex-wrap mb-12">
              <div>
                <div className="section-title">Active exam sessions</div>
                <div className="text-xs text-slate">Updated {dateTime(data?.observed_at)}</div>
              </div>
              <span className="badge badge-blue">Auto-refresh · 15 seconds</span>
            </div>

            {!data?.sessions?.length ? (
              <div className="text-sm text-slate p-16">
                No candidate exam attempts are currently in progress.
              </div>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Candidate / application</th>
                      <th>Job / assessment</th>
                      <th>Answer progress</th>
                      <th>Started</th>
                      <th>Expiry</th>
                      <th>Last activity</th>
                      <th>Session state</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.sessions.map((session) => {
                      const state = sessionState(session);
                      return (
                        <tr key={session.attempt_id}>
                          <td>
                            <b>{session.candidate_name}</b>
                            <div className="text-xs text-slate">{session.candidate_email || '—'}</div>
                            <div className="text-xs text-slate">Application #{session.application_id}</div>
                          </td>
                          <td>
                            <b>{session.job_title}</b>
                            <div className="text-xs text-slate">{session.assessment_title}</div>
                          </td>
                          <td style={{ minWidth: 150 }}>
                            <b>{session.answered_questions}/{session.total_questions} answers saved</b>
                            <div style={{ height: 6, borderRadius: 99, background: '#e8edf3', overflow: 'hidden', marginTop: 7 }}>
                              <div style={{ height: '100%', width: Math.min(100, Math.max(0, session.progress_pct)) + '%', background: '#2788b8' }} />
                            </div>
                            <div className="text-xs text-slate mt-4">{session.progress_pct.toFixed(1)}% of questions with a saved answer</div>
                          </td>
                          <td>{dateTime(session.started_at)}</td>
                          <td>{dateTime(session.expires_at)}</td>
                          <td>{dateTime(session.last_activity_at)}</td>
                          <td><span className={state.tone}>{state.label}</span></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {data?.expired_count ? (
            <div className="alert alert-amber mt-16" role="note">
              Expired attempts remain visible until the candidate flow finalizes them. This monitor is read-only and does not change submissions or scores.
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
