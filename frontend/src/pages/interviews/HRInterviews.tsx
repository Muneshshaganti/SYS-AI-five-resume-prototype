import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import toast from 'react-hot-toast';

interface CandidateOption {
  id: string;
  full_name?: string;
  name?: string;
  email?: string;
}

interface InterviewRecord {
  id: string;
  candidate_name?: string;
  candidate?: string | { full_name?: string; name?: string };
  interviewer_name?: string;
  interviewer?: string | { full_name?: string; name?: string };
  scheduled_at?: string;
  duration_minutes?: number;
  status?: string;
  meeting_url?: string;
  join_url?: string;
  meet_link?: string;
}

const rowsFrom = <T,>(data: any, key: string): T[] =>
  Array.isArray(data) ? data : Array.isArray(data?.[key]) ? data[key] : Array.isArray(data?.items) ? data.items : [];
const personName = (value: InterviewRecord['candidate'] | InterviewRecord['interviewer']) =>
  typeof value === 'string' ? value : value?.full_name || value?.name || '';

const localDateInput = (date: Date) => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
};

export default function HRInterviews() {
  const { user } = useAuth();
  const [candidates, setCandidates] = useState<CandidateOption[]>([]);
  const [interviews, setInterviews] = useState<InterviewRecord[]>([]);
  const [candidateId, setCandidateId] = useState('');
  const [date, setDate] = useState(() => {
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    return localDateInput(tomorrow);
  });
  const [time, setTime] = useState('11:00');
  const [duration, setDuration] = useState(45);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const loadData = useCallback(async () => {
    setLoading(true);
    setError('');
    const [candidateResult, interviewResult] = await Promise.allSettled([
      api.get('/candidates'),
      api.get('/interviews'),
    ]);

    if (candidateResult.status === 'fulfilled') {
      const rows = rowsFrom<CandidateOption>(candidateResult.value.data, 'candidates');
      setCandidates(rows);
      setCandidateId((current) => current || rows[0]?.id || '');
    } else {
      console.error('Failed to load candidates for interview scheduling', candidateResult.reason);
      setError('Candidate data could not be loaded. Interview scheduling is unavailable.');
    }

    if (interviewResult.status === 'fulfilled') {
      setInterviews(rowsFrom<InterviewRecord>(interviewResult.value.data, 'interviews'));
    } else {
      console.error('Failed to load interviews', interviewResult.reason);
      setError((current) => current ? current + ' Interview records could not be loaded.' : 'Interview records could not be loaded.');
    }
    setLoading(false);
  }, []);

  useEffect(() => { void loadData(); }, [loadData]);

  const handleSchedule = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!candidateId) {
      toast.error('Select a candidate with a valid ID.');
      return;
    }
    if (!user?.id) {
      toast.error('The signed-in HR account has no user ID to assign as interviewer.');
      return;
    }
    const scheduledAt = new Date(`${date}T${time}:00`);
    if (Number.isNaN(scheduledAt.getTime()) || scheduledAt <= new Date()) {
      toast.error('Choose a valid future interview date and time.');
      return;
    }

    setSaving(true);
    try {
      const response = await api.post('/interviews/schedule', {
        candidate_id: candidateId,
        interviewer_id: user.id,
        scheduled_at: scheduledAt.toISOString(),
        duration_minutes: duration,
      });
      toast.success('Interview schedule request accepted by the API.');
      const created = response.data?.interview || response.data;
      if (created?.id) setInterviews((current) => [created, ...current]);
      else await loadData();
    } catch (requestError: any) {
      console.error('Failed to schedule interview', requestError);
      toast.error(requestError?.response?.data?.detail || 'Interview was not scheduled. Please retry.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div><h1>HR & Technical Interviews</h1><div className="sub">Schedule candidate interviews using actual candidate and interviewer IDs.</div></div>
        <button className="btn btn-outline" onClick={() => void loadData()} disabled={loading}>Refresh</button>
      </div>

      {error && <div className="alert alert-amber mb-20" role="alert"><span className="alert-icon">⚠️</span><span>{error}</span></div>}

      <div className="grid-2 mb-20">
        <div className="card card-pad">
          <div className="section-title">Schedule an Interview</div>
          <form onSubmit={handleSchedule}>
            <div className="field">
              <label htmlFor="interview-candidate">Candidate *</label>
              <select id="interview-candidate" value={candidateId} onChange={(event) => setCandidateId(event.target.value)} required disabled={loading || candidates.length === 0}>
                {candidates.length === 0 && <option value="">No candidates available</option>}
                {candidates.map((candidate) => <option key={candidate.id} value={candidate.id}>{candidate.full_name || candidate.name || candidate.id}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Interviewer</label>
              <input value={user?.full_name || user?.email || 'Signed-in HR user'} readOnly />
              <div className="text-xs text-slate mt-6">The signed-in account is sent as interviewer_id.</div>
            </div>
            <div className="form-grid">
              <div className="field"><label htmlFor="interview-date">Date *</label><input id="interview-date" type="date" min={localDateInput(new Date())} value={date} onChange={(event) => setDate(event.target.value)} required /></div>
              <div className="field"><label htmlFor="interview-time">Time *</label><input id="interview-time" type="time" value={time} onChange={(event) => setTime(event.target.value)} required /></div>
            </div>
            <div className="field">
              <label htmlFor="interview-duration">Duration</label>
              <select id="interview-duration" value={duration} onChange={(event) => setDuration(Number(event.target.value))}>
                <option value={30}>30 minutes</option><option value={45}>45 minutes</option><option value={60}>60 minutes</option><option value={90}>90 minutes</option>
              </select>
            </div>
            <button className="btn btn-primary" type="submit" disabled={saving || loading || !candidateId || !user?.id}>{saving ? 'Scheduling…' : 'Schedule Interview'}</button>
          </form>
        </div>

        <div className="card card-pad">
          <div className="section-title">Integration Status</div>
          <div className="alert alert-indigo mb-12"><span className="alert-icon">ℹ️</span><span>Scheduling uses the existing POST /interviews/schedule API.</span></div>
          <ul className="text-sm text-slate" style={{paddingLeft: '18px', lineHeight: 1.9}}>
            <li>Calendar sync with Google / Microsoft is not connected here.</li>
            <li>Meeting links appear only when returned by the backend.</li>
            <li>Email / WhatsApp interview invitations are not confirmed by this UI.</li>
            <li>Structured interview scorecard persistence needs a backend evaluation endpoint.</li>
          </ul>
        </div>
      </div>

      <div className="card card-pad">
        <div className="section-title">Interview Schedule</div>
        {loading ? <div className="text-sm text-slate p-16" role="status">Loading interviews…</div> : interviews.length === 0 ? <div className="text-sm text-slate p-16">No interview records returned by the API.</div> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Candidate</th><th>Interviewer</th><th>Date & Time</th><th>Duration</th><th>Status</th><th>Meeting</th></tr></thead>
              <tbody>{interviews.map((item) => {
                const meetingUrl = item.meeting_url || item.join_url || item.meet_link;
                const candidate = item.candidate_name || personName(item.candidate) || 'Candidate not supplied';
                const interviewer = item.interviewer_name || personName(item.interviewer) || 'Interviewer not supplied';
                const timestamp = item.scheduled_at ? new Date(item.scheduled_at) : null;
                return (
                  <tr key={item.id}>
                    <td><b>{candidate}</b></td><td>{interviewer}</td>
                    <td>{timestamp && !Number.isNaN(timestamp.getTime()) ? timestamp.toLocaleString() : '—'}</td>
                    <td>{item.duration_minutes ? `${item.duration_minutes} min` : '—'}</td>
                    <td><span className="badge badge-gray">{item.status || 'Unknown'}</span></td>
                    <td>{meetingUrl ? <a href={meetingUrl} target="_blank" rel="noreferrer" className="btn btn-ghost btn-sm">Open meeting →</a> : 'Not supplied by API'}</td>
                  </tr>
                );
              })}</tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
