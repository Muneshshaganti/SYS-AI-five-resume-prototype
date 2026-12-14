import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

type ReviewAction = { id: number; action: string; reason: string; reviewer?: string | null; reviewed_at: string };
type ProctoringEvent = {
  id: number;
  attempt_id: number;
  application_id: number;
  candidate_name: string;
  job_title: string;
  assessment_title: string;
  event_type: string;
  occurred_at: string;
  received_at: string;
  evidence_quality: string;
  review_actions: ReviewAction[];
  latest_action: string;
};

export default function ProctoringReview() {
  const [events, setEvents] = useState<ProctoringEvent[]>([]);
  const [reasons, setReasons] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const response = await api.get('/assessments/proctoring/events');
      setEvents(response.data?.events || []);
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Browser activity records could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const review = async (eventId: number, action: 'FLAG' | 'DISMISS' | 'ESCALATE') => {
    const reason = (reasons[eventId] || '').trim();
    if (reason.length < 5) {
      toast.error('Add a review reason of at least five characters.');
      return;
    }
    setBusyId(eventId);
    try {
      await api.post('/assessments/proctoring/events/' + eventId + '/review', { action, reason });
      toast.success('Review action saved to the audit history.');
      setReasons((current) => ({ ...current, [eventId]: '' }));
      await load();
    } catch (requestError: any) {
      toast.error(requestError?.response?.data?.detail || 'Review action could not be saved.');
    } finally {
      setBusyId(null);
    }
  };

  return <div className="w-full">
    <div className="page-header">
      <div><h1>Proctoring Review</h1><div className="sub">Review consented browser activity indicators and record an auditable HR decision.</div></div>
      <button className="btn btn-outline" onClick={() => { setLoading(true); void load(); }} disabled={loading}>Refresh</button>
    </div>
    <div className="alert alert-amber mb-16" role="note">
      Evidence is limited to browser-reported events. These signals can be incomplete or inaccurate and are not proof of misconduct. No webcam, microphone, screen recording or identity evidence is collected by this feature. Always review context and provide a reason.
    </div>
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    {loading ? <div className="card card-pad text-sm text-slate">Loading event records…</div> : !events.length ? <div className="card card-pad text-sm text-slate">No consented browser activity events have been recorded.</div> : <div className="flex flex-col gap-12">
      {events.map((event) => <section className="card card-pad" key={event.id}>
        <div className="flex justify-between gap-8 flex-wrap">
          <div><b>{event.candidate_name}</b><div className="text-xs text-slate">{event.job_title} · {event.assessment_title}</div><div className="text-xs text-slate">Application #{event.application_id} · Attempt #{event.attempt_id} · Event #{event.id}</div></div>
          <span className="badge badge-amber">{event.latest_action.replaceAll('_', ' ')}</span>
        </div>
        <div className="grid-2 mt-12">
          <div><span className="text-xs text-slate">Client-reported event</span><div><b>{event.event_type.replaceAll('_', ' ')}</b></div></div>
          <div><span className="text-xs text-slate">Occurred / received</span><div className="text-sm">{new Date(event.occurred_at).toLocaleString('en-IN')} / {new Date(event.received_at).toLocaleString('en-IN')}</div></div>
        </div>
        <div className="text-xs text-slate mt-8">Evidence quality: {event.evidence_quality}</div>
        {event.review_actions?.length > 0 && <div className="mt-12"><b className="text-sm">Audit history</b>{event.review_actions.map((item) => <div key={item.id} className="border-b py-6 text-xs"><b>{item.action}</b> by {item.reviewer || 'Reviewer'} · {new Date(item.reviewed_at).toLocaleString('en-IN')}<div>{item.reason}</div></div>)}</div>}
        <div className="field mt-12"><label htmlFor={'reason-' + event.id}>Review reason</label><textarea id={'reason-' + event.id} rows={2} value={reasons[event.id] || ''} onChange={(change) => setReasons((current) => ({ ...current, [event.id]: change.target.value }))} placeholder="Record the context and reason for your decision." /></div>
        <div className="flex gap-8 flex-wrap mt-8">
          <button className="btn btn-outline btn-sm" disabled={busyId === event.id} onClick={() => void review(event.id, 'FLAG')}>Flag for follow-up</button>
          <button className="btn btn-ghost btn-sm" disabled={busyId === event.id} onClick={() => void review(event.id, 'DISMISS')}>Dismiss</button>
          <button className="btn btn-ghost btn-sm" disabled={busyId === event.id} onClick={() => void review(event.id, 'ESCALATE')}>Escalate</button>
        </div>
      </section>)}
    </div>}
  </div>;
}
