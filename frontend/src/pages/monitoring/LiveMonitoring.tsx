import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';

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
const severityClass = (severity?: string) => {
  const value = String(severity || '').toUpperCase();
  return ['HIGH', 'CRITICAL'].includes(value) ? 'badge-red' : ['MEDIUM', 'WARNING'].includes(value) ? 'badge-amber' : 'badge-gray';
};

export default function LiveMonitoring() {
  const navigate = useNavigate();
  const [events, setEvents] = useState<EventRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [refreshing, setRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  useEffect(() => {
    let active = true;
    let firstLoad = true;
    const fetchEvents = async () => {
      if (!firstLoad && active) setRefreshing(true);
      try {
        const response = await api.get('/proctoring/events');
        if (active) {
          setEvents(rowsFrom(response.data));
          setError('');
          setLastUpdated(new Date());
        }
      } catch (requestError) {
        console.error('Failed to fetch proctoring events', requestError);
        if (active) setError('Proctoring events could not be loaded. Confirm the API service and event endpoint.');
      } finally {
        if (active) {
          setLoading(false);
          setRefreshing(false);
          firstLoad = false;
        }
      }
    };
    void fetchEvents();
    const interval = window.setInterval(fetchEvents, 15000);
    return () => { active = false; window.clearInterval(interval); };
  }, []);

  const counts = useMemo(() => ({
    total: events.length,
    high: events.filter((event) => ['HIGH', 'CRITICAL'].includes(String(event.severity || '').toUpperCase())).length,
    medium: events.filter((event) => ['MEDIUM', 'WARNING'].includes(String(event.severity || '').toUpperCase())).length,
    reviewed: events.filter((event) => ['REVIEWED', 'CONFIRMED', 'DISMISSED'].includes(String(event.status || '').toUpperCase())).length,
  }), [events]);

  const exportCsv = () => {
    const data = [
      ['Timestamp', 'Candidate', 'Event', 'Severity', 'Status', 'Description'],
      ...events.map((event) => [when(event), who(event), event.event_type || event.type || '', event.severity || '', event.status || '', event.description || '']),
    ];
    const csv = data.map((row) => row.map((value) => '"' + String(value).replace(/"/g, '""') + '"').join(',')).join('\n');
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'proctoring-events.csv';
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div><h1>Proctoring Event Monitor</h1><div className="sub">Event records from the proctoring API · refreshes every 15 seconds</div></div>
        <div className="flex gap-8 items-center">
          <span className="text-xs text-slate">{lastUpdated ? `Updated ${lastUpdated.toLocaleTimeString()}` : 'Not yet synced'}</span>
          <button className="btn btn-outline" onClick={exportCsv} disabled={!events.length}>Export Events</button>
          <button className="btn btn-primary" onClick={() => navigate('/proctoring-review')}>Review Events →</button>
        </div>
      </div>
      {error && <div className="alert alert-amber mb-20" role="alert"><span className="alert-icon">⚠️</span><span>{error}</span></div>}
      <div className="grid-4 mb-20">
        <div className="card card-pad stripe-indigo"><div className="val mono" style={{fontSize: '20px'}}>{loading ? '—' : counts.total}</div><div className="lbl">Events Returned</div></div>
        <div className="card card-pad stripe-red"><div className="val mono" style={{fontSize: '20px'}}>{loading ? '—' : counts.high}</div><div className="lbl">High / Critical</div></div>
        <div className="card card-pad stripe-amber"><div className="val mono" style={{fontSize: '20px'}}>{loading ? '—' : counts.medium}</div><div className="lbl">Medium / Warning</div></div>
        <div className="card card-pad stripe-green"><div className="val mono" style={{fontSize: '20px'}}>{loading ? '—' : counts.reviewed}</div><div className="lbl">Reviewed Events</div></div>
      </div>
      <div className="alert alert-indigo mb-20"><span className="alert-icon">ℹ️</span><span>This API supplies event records only. Active session counts, webcam feeds, exam progress, warning controls and session termination are not connected to a verified backend endpoint, so they are not presented as live.</span></div>
      <div className="card card-pad">
        <div className="section-title">Recent Proctoring Events {refreshing && <span className="hint">Refreshing…</span>}</div>
        {loading ? <div className="text-sm text-slate p-16" role="status">Loading events…</div> : events.length === 0 ? <div className="text-sm text-slate p-16">{error ? 'Event data is unavailable.' : 'No proctoring events were returned.'}</div> : (
          <div className="table-wrap" style={{border: 'none'}}>
            <table>
              <thead><tr><th>Time</th><th>Candidate</th><th>Event</th><th>Severity</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>{events.map((event, index) => (
                <tr key={event.id ?? `${when(event)}-${index}`}>
                  <td className="mono text-xs">{when(event)}</td><td>{who(event)}</td>
                  <td>{event.event_type || event.type || event.description || 'Event type not supplied'}</td>
                  <td><span className={`badge ${severityClass(event.severity)}`}>{event.severity || 'Unknown'}</span></td>
                  <td>{event.status || 'Pending review'}</td>
                  <td><button className="btn btn-ghost btn-sm" onClick={() => navigate('/proctoring-review')}>Review →</button></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
