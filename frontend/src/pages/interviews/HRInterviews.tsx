import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

type Application = {
  id: number;
  job_id: number;
  job_title: string;
  status: string;
  candidate: { full_name: string; email: string };
};
type Interviewer = { id: number; full_name: string; email: string; role: string };
type Interview = {
  id: number;
  application_id: number;
  candidate_name: string;
  candidate_email: string;
  job_title: string;
  interviewer_id: number;
  interviewer_name: string;
  interview_type: string;
  scheduled_at: string;
  duration_minutes: number;
  meeting_url?: string | null;
  status: string;
  overall_score?: number | null;
  recommendation?: string | null;
  strengths?: string[];
  scorecard_notes?: string | null;
};

const localDateTime = () => {
  const date = new Date(Date.now() + 60 * 60 * 1000);
  date.setMinutes(date.getMinutes() - date.getTimezoneOffset());
  return date.toISOString().slice(0, 16);
};

export default function HRInterviews() {
  const [applications, setApplications] = useState<Application[]>([]);
  const [interviewers, setInterviewers] = useState<Interviewer[]>([]);
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [applicationId, setApplicationId] = useState('');
  const [interviewerId, setInterviewerId] = useState('');
  const [interviewType, setInterviewType] = useState('TECHNICAL');
  const [scheduledAt, setScheduledAt] = useState(localDateTime());
  const [duration, setDuration] = useState(60);
  const [meetingUrl, setMeetingUrl] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [scorecardId, setScorecardId] = useState<number | null>(null);
  const [score, setScore] = useState(0);
  const [recommendation, setRecommendation] = useState('HOLD');
  const [strengths, setStrengths] = useState('');
  const [notes, setNotes] = useState('');

  const load = useCallback(async () => {
    setError('');
    const results = await Promise.allSettled([
      api.get('/candidates/applications', { params: { page: 1, page_size: 500 } }),
      api.get('/platform/interviewers'),
      api.get('/interviews/'),
    ]);
    const [applicationsResult, interviewersResult, interviewsResult] = results;
    if (applicationsResult.status === 'fulfilled') {
      const rows = applicationsResult.value.data?.applications || [];
      setApplications(rows);
      setApplicationId((current) => current || (rows[0] ? String(rows[0].id) : ''));
    } else {
      setError('Applications could not be loaded. Check your HR role and API connection.');
    }
    if (interviewersResult.status === 'fulfilled') {
      const rows = interviewersResult.value.data?.interviewers || [];
      setInterviewers(rows);
      setInterviewerId((current) => current || (rows[0] ? String(rows[0].id) : ''));
    } else {
      setError('Interviewer accounts could not be loaded.');
    }
    if (interviewsResult.status === 'fulfilled') {
      setInterviews(interviewsResult.value.data?.interviews || []);
    } else {
      setError('Saved interviews could not be loaded.');
    }
    setLoading(false);
  }, []);

  useEffect(() => { void load(); }, [load]);

  const pendingScorecards = useMemo(
    () => interviews.filter((item) => ['SCHEDULED', 'CONFIRMED'].includes(item.status) && item.overall_score == null).length,
    [interviews],
  );

  const schedule = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true); setError('');
    try {
      const response = await api.post('/interviews/', {
        application_id: Number(applicationId),
        interviewer_id: Number(interviewerId),
        interview_type: interviewType,
        scheduled_at: new Date(scheduledAt).toISOString(),
        duration_minutes: duration,
        meeting_url: meetingUrl.trim() || null,
      });
      toast.success('Interview scheduled and saved.');
      setMeetingUrl('');
      setScheduledAt(localDateTime());
      await load();
      setInterviews((items) => items.some((item) => item.id === response.data.id) ? items : [...items, response.data]);
    } catch (requestError: any) {
      const message = requestError?.response?.data?.detail || 'Interview could not be scheduled.';
      setError(message);
      toast.error(message);
    } finally { setSaving(false); }
  };

  const updateStatus = async (item: Interview, status: string) => {
    try {
      await api.patch('/interviews/' + item.id, { status });
      toast.success('Interview status updated.');
      await load();
    } catch (requestError: any) {
      toast.error(requestError?.response?.data?.detail || 'Interview status could not be updated.');
    }
  };

  const submitScorecard = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!scorecardId) return;
    setSaving(true);
    try {
      await api.post('/interviews/' + scorecardId + '/scorecard', {
        overall_score: score,
        recommendation,
        strengths: strengths.split('\n').map((value) => value.trim()).filter(Boolean).slice(0, 20),
        notes,
      });
      toast.success('Interview scorecard saved.');
      setScorecardId(null); setScore(0); setRecommendation('HOLD'); setStrengths(''); setNotes('');
      await load();
    } catch (requestError: any) {
      toast.error(requestError?.response?.data?.detail || 'Scorecard could not be saved.');
    } finally { setSaving(false); }
  };

  if (loading) return <div className="card card-pad">Loading interview records…</div>;

  return (
    <div className="w-full">
      <div className="page-header">
        <div><h1>HR & Technical Interviews</h1><div className="sub">Schedule interviews against real applications, prevent interviewer overlaps, and persist scorecards.</div></div>
        <button className="btn btn-outline" onClick={() => void load()}>Refresh</button>
      </div>
      {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
      <div className="grid-3 mb-20">
        <div className="card card-pad stripe-indigo"><div className="val mono">{interviews.length}</div><div className="lbl">Saved interviews</div></div>
        <div className="card card-pad stripe-amber"><div className="val mono">{pendingScorecards}</div><div className="lbl">Awaiting scorecard</div></div>
        <div className="card card-pad stripe-green"><div className="val mono">{interviews.filter((item) => item.status === 'COMPLETED').length}</div><div className="lbl">Completed interviews</div></div>
      </div>
      <form className="card card-pad mb-20" onSubmit={(event) => void schedule(event)}>
        <div className="section-title">Schedule an interview</div>
        <div className="grid-2">
          <div className="field"><label>Candidate application</label><select required value={applicationId} onChange={(event) => setApplicationId(event.target.value)}>
            <option value="">Select application</option>
            {applications.map((item) => <option key={item.id} value={String(item.id)}>#{item.id} · {item.candidate?.full_name || 'Candidate'} · {item.job_title}</option>)}
          </select></div>
          <div className="field"><label>Interviewer</label><select required value={interviewerId} onChange={(event) => setInterviewerId(event.target.value)}>
            <option value="">Select interviewer</option>
            {interviewers.map((item) => <option key={item.id} value={String(item.id)}>{item.full_name} · {item.role}</option>)}
          </select></div>
          <div className="field"><label>Interview type</label><select value={interviewType} onChange={(event) => setInterviewType(event.target.value)}>
            <option value="TECHNICAL">Technical</option><option value="HR">HR</option><option value="MANAGERIAL">Managerial</option><option value="CULTURE">Culture</option>
          </select></div>
          <div className="field"><label>Scheduled date and time (local)</label><input type="datetime-local" required value={scheduledAt} onChange={(event) => setScheduledAt(event.target.value)} /></div>
          <div className="field"><label>Duration (minutes)</label><input type="number" min={15} max={240} step={15} required value={duration} onChange={(event) => setDuration(Number(event.target.value))} /></div>
          <div className="field"><label>Meeting URL (optional)</label><input type="url" value={meetingUrl} onChange={(event) => setMeetingUrl(event.target.value)} placeholder="https://…" /></div>
        </div>
        <div className="flex justify-between items-center mt-16">
          <p className="text-xs text-slate">Calendar invitations are not automated. The meeting URL is stored as entered.</p>
          <button className="btn btn-primary" type="submit" disabled={saving || !applicationId || !interviewerId}>{saving ? 'Saving…' : 'Schedule interview'}</button>
        </div>
      </form>

      {scorecardId !== null && <form className="card card-pad mb-20" onSubmit={(event) => void submitScorecard(event)}>
        <div className="section-title">Interview scorecard · #{scorecardId}</div>
        <div className="grid-2">
          <div className="field"><label>Overall score (0–100)</label><input type="number" min={0} max={100} value={score} onChange={(event) => setScore(Number(event.target.value))} required /></div>
          <div className="field"><label>Recommendation</label><select value={recommendation} onChange={(event) => setRecommendation(event.target.value)}><option value="STRONG_YES">Strong yes</option><option value="YES">Yes</option><option value="HOLD">Hold</option><option value="NO">No</option></select></div>
          <div className="field"><label>Strengths (one per line)</label><textarea rows={3} value={strengths} onChange={(event) => setStrengths(event.target.value)} /></div>
          <div className="field"><label>Interview notes</label><textarea rows={3} required minLength={3} value={notes} onChange={(event) => setNotes(event.target.value)} /></div>
        </div>
        <div className="flex gap-8 justify-end mt-12">
          <button type="button" className="btn btn-outline" onClick={() => setScorecardId(null)}>Cancel</button>
          <button type="submit" className="btn btn-primary" disabled={saving}>{saving ? 'Saving…' : 'Save scorecard'}</button>
        </div>
      </form>}

      <section className="card card-pad">
        <div className="section-title">Interview schedule</div>
        {interviews.length === 0 ? <p className="text-sm text-slate">No interviews have been scheduled yet.</p> : <div className="table-wrap"><table>
          <thead><tr><th>Candidate / Role</th><th>Interviewer</th><th>Schedule</th><th>Status</th><th>Scorecard</th><th>Actions</th></tr></thead>
          <tbody>{interviews.map((item) => <tr key={item.id}>
            <td><b>{item.candidate_name}</b><div className="text-xs text-slate">{item.job_title} · {item.interview_type}</div></td>
            <td>{item.interviewer_name}</td>
            <td>{new Date(item.scheduled_at).toLocaleString('en-IN')}<div className="text-xs text-slate">{item.duration_minutes} min</div>{item.meeting_url && <a href={item.meeting_url} target="_blank" rel="noreferrer">Meeting link</a>}</td>
            <td><span className="badge badge-indigo">{item.status}</span></td>
            <td>{item.overall_score == null ? 'Pending' : <><b>{item.overall_score}/100</b><div className="text-xs">{item.recommendation}</div></>}</td>
            <td><div className="flex gap-6 flex-wrap">
              {['SCHEDULED', 'CONFIRMED'].includes(item.status) && <><button className="btn btn-outline btn-sm" onClick={() => void updateStatus(item, item.status === 'SCHEDULED' ? 'CONFIRMED' : 'SCHEDULED')}>{item.status === 'SCHEDULED' ? 'Confirm' : 'Mark scheduled'}</button><button className="btn btn-ghost btn-sm" onClick={() => { setScorecardId(item.id); setScore(item.overall_score || 0); setRecommendation(item.recommendation || 'HOLD'); setStrengths((item.strengths || []).join('\n')); setNotes(item.scorecard_notes || ''); }}>Scorecard</button><button className="btn btn-ghost btn-sm" onClick={() => void updateStatus(item, 'CANCELLED')}>Cancel</button></>}
            </div></td>
          </tr>)}</tbody>
        </table></div>}
      </section>
      <div className="alert alert-indigo mt-16">Interview scheduling and scorecards are saved in PostgreSQL. Calendar synchronization and automatic meeting-link creation are not configured.</div>
    </div>
  );
}
