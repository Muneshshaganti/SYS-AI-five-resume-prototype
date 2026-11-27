import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

type EventRecord = {
  id?: string | number;
  candidate_name?: string;
  candidate?: string | { full_name?: string; name?: string };
  candidate_id?: string;
  event_type?: string;
  type?: string;
  severity?: string;
  status?: string;
  timestamp?: string;
  created_at?: string;
  description?: string;
};

const rowsFrom = (data: any): EventRecord[] =>
  Array.isArray(data) ? data : Array.isArray(data?.events) ? data.events : Array.isArray(data?.items) ? data.items : [];
const who = (event: EventRecord) => typeof event.candidate === 'string'
  ? event.candidate
  : event.candidate_name || event.candidate?.full_name || event.candidate?.name || event.candidate_id || 'Candidate not identified';
const when = (event: EventRecord) => {
  const raw = event.timestamp || event.created_at;
  if (!raw) return '—';
  const parsed = new Date(raw);
  return Number.isNaN(parsed.getTime()) ? String(raw) : parsed.toLocaleString();
};

export default function ProctoringReview() {
  const [events, setEvents] = useState<EventRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reviewingId, setReviewingId] = useState<string | null>(null);
  const [reviewNote, setReviewNote] = useState('');

  const loadEvents = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = await api.get('/proctoring/events');
      setEvents(rowsFrom(response.data));
    } catch (requestError) {
      console.error('Failed to load proctoring events', requestError);
      setError('Proctoring events could not be loaded. No review action is available until event records are returned.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadEvents(); }, [loadEvents]);

  const reviewEvent = async (event: EventRecord, status: 'CONFIRMED' | 'DISMISSED') => {
    if (event.id === undefined || event.id === null || !String(event.id).trim()) {
      toast.error('This event has no event ID and cannot be updated.');
      return;
    }
    setReviewingId(String(event.id));
    try {
      await api.post(`/proctoring/events/${encodeURIComponent(String(event.id))}/review`, {
        status,
        notes: reviewNote.trim(),
      });
      toast.success('Event review saved.');
      setReviewNote('');
      await loadEvents();
    } catch (requestError: any) {
      console.error('Failed to save event review', requestError);
      toast.error(requestError?.response?.data?.detail || 'Review was not saved. Please retry.');
    } finally {
      setReviewingId(null);
    }
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div><h1>Proctoring Review</h1><div className="sub">Review event records returned by the platform and capture an HR assessment.</div></div>
        <button className="btn btn-outline" onClick={() => void loadEvents()} disabled={loading}>Refresh Events</button>
      </div>
      <div className="card card-pad mb-20">
        <div className="section-title">Review Note</div>
        <textarea value={reviewNote} onChange={(event) => setReviewNote(event.target.value)} rows={3} placeholder="Record why the event is being confirmed or dismissed…" />
        <p className="text-xs text-slate mt-6">An automated flag is not, by itself, proof of misconduct. Review the supporting evidence before confirming an event.</p>
      </div>
      {error && <div className="alert alert-amber mb-20" role="alert"><span className="alert-icon">⚠️</span><span>{error}</span></div>}
      <div className="card card-pad">
        <div className="section-title">Event Review Queue</div>
        {loading ? <div className="text-sm text-slate p-16" role="status">Loading events…</div> : events.length === 0 ? <div className="text-sm text-slate p-16">{error ? 'Review queue unavailable.' : 'No event records were returned.'}</div> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Timestamp</th><th>Candidate</th><th>Event</th><th>Severity</th><th>Status</th><th>HR Review</th></tr></thead>
              <tbody>{events.map((event, index) => {
                const id = event.id == null ? '' : String(event.id);
                const reviewed = ['CONFIRMED', 'DISMISSED', 'REVIEWED'].includes(String(event.status || '').toUpperCase());
                return (
                  <tr key={id || `${when(event)}-${index}`}>
                    <td className="text-xs mono">{when(event)}</td><td>{who(event)}</td>
                    <td>{event.event_type || event.type || event.description || 'Event type not supplied'}</td>
                    <td><span className={`badge ${String(event.severity || '').toUpperCase() === 'HIGH' ? 'badge-red' : String(event.severity || '').toUpperCase() === 'MEDIUM' ? 'badge-amber' : 'badge-gray'}`}>{event.severity || 'Unknown'}</span></td>
                    <td>{event.status || 'Pending review'}</td>
                    <td>{reviewed ? <span className="text-xs text-slate">Already reviewed</span> : (
                      <div className="flex gap-6">
                        <button className="btn btn-outline btn-sm" disabled={!id || reviewingId !== null} onClick={() => void reviewEvent(event, 'DISMISSED')}>Dismiss</button>
                        <button className="btn btn-primary btn-sm" disabled={!id || reviewingId !== null} onClick={() => void reviewEvent(event, 'CONFIRMED')}>{reviewingId === id ? 'Saving…' : 'Confirm'}</button>
                      </div>
                    )}{!id && !reviewed && <div className="text-xs text-slate mt-6">Missing event ID</div>}</td>
                  </tr>
                );
              })}</tbody>
            </table>
          </div>
        )}
      </div>
      <div className="alert alert-indigo mt-20"><span className="alert-icon">ℹ️</span><span>This screen only reviews event records. Webcam evidence, face-match scores, identity comparisons and exam controls need verified evidence and session APIs before they can be shown.</span></div>
    </div>
  );
}
