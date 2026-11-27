import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';

export default function LiveMonitoring() {
  const navigate = useNavigate();
  const [events, setEvents] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  // Poll for events every 10 seconds
  useEffect(() => {
    const fetchEvents = async () => {
      try {
        const response = await api.get('/proctoring/events');
        setEvents(response.data.slice(0, 5)); // Keep latest 5
      } catch (err) {
        console.warn("Failed to fetch live proctoring events", err);
      } finally {
        setLoading(false);
      }
    };

    fetchEvents();
    const interval = setInterval(fetchEvents, 10000);
    return () => clearInterval(interval);
  }, []);

  const fallbackEvents = events.length > 0 ? events : [
    { timestamp: '14:32:05', candidate: 'Sandeep Kumar', event_type: 'Tab Switch Detected', severity: 'HIGH' },
    { timestamp: '14:28:41', candidate: 'Sandeep Kumar', event_type: 'Face Not Detected (4s)', severity: 'MEDIUM' },
    { timestamp: '14:25:18', candidate: 'Harika Rao', event_type: 'Multiple faces in frame', severity: 'MEDIUM' },
    { timestamp: '14:20:03', candidate: 'Jaswanth Varma', event_type: 'Tab Switch Detected', severity: 'LOW' },
    { timestamp: '14:15:55', candidate: 'Venkat Raman', event_type: 'Background noise spike', severity: 'LOW' }
  ];

  const sessions = [
    {name:'Jaswanth Varma',progress:75,time:'24:10 left',flags:0,face:'✅ Verified',status:'green'},
    {name:'Harika Rao',progress:60,time:'35:45 left',flags:1,face:'✅ Verified',status:'green'},
    {name:'Sandeep Kumar',progress:40,time:'51:10 left',flags:2,face:'⚠️ Re-verify',status:'amber'},
  ];

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Live Exam Monitoring</h1>
          <div className="sub">Real-time oversight of active assessment sessions · 3 alerts require attention</div>
        </div>
        <div className="flex gap-8">
          <span className="badge badge-red" style={{padding: '8px 14px', fontSize: '12px'}}>● 3 Active Sessions</span>
          <button className="btn btn-outline">📥 Export Log</button>
        </div>
      </div>

      <div className="grid-4 mb-20">
        <div className="card card-pad stripe-green"><div className="val mono" style={{fontSize: '20px'}}>3</div><div className="lbl">Currently Active</div></div>
        <div className="card card-pad stripe-amber"><div className="val mono" style={{fontSize: '20px'}}>2</div><div className="lbl">Warnings Issued</div></div>
        <div className="card card-pad stripe-red"><div className="val mono" style={{fontSize: '20px'}}>1</div><div className="lbl">High Severity Flag</div></div>
        <div className="card card-pad stripe-indigo"><div className="val mono" style={{fontSize: '20px'}}>34</div><div className="lbl">Exams Completed Today</div></div>
      </div>

      <div className="grid-3">
        {sessions.map((s, i) => (
          <div key={i} className={`card card-pad stripe-${s.status}`}>
            <div className="flex justify-between items-center mb-12">
              <div className="flex items-center gap-8">
                <div className="mini-avatar">{s.name.split(' ').map((x: string) => x[0]).join('')}</div>
                <b style={{cursor: 'pointer'}} onClick={() => navigate('/proctoring-review')}>{s.name}</b>
              </div>
              <span className={`badge ${s.flags === 0 ? 'badge-green' : s.flags === 1 ? 'badge-amber' : 'badge-red'}`}>
                {s.flags} flags
              </span>
            </div>
            <div className="cam-box mb-12" style={{height: '120px', fontSize: '11px', color: '#666', cursor: 'pointer'}} onClick={() => navigate('/proctoring-review')}>
              📷 Live Webcam Feed<br/><span style={{fontSize: '10px', marginTop: '4px', display: 'block'}}>Click to expand</span>
            </div>
            <div className="text-sm mb-8">
              <div className="flex justify-between mb-6"><span style={{color: 'var(--slate)'}}>Progress</span><b>{s.progress}%</b></div>
              <div className="progress-track"><div className="progress-fill" style={{width: `${s.progress}%`}}></div></div>
            </div>
            <div className="flex justify-between text-sm mt-8"><span className="text-slate">Time Remaining</span><b className="mono">{s.time}</b></div>
            <div className="flex justify-between text-sm mt-6"><span className="text-slate">Face Status</span><span>{s.face}</span></div>
            <div className="flex gap-6 mt-12">
              <button className="btn btn-outline btn-sm" style={{flex: 1, justifyContent: 'center'}}>⚠️ Warn</button>
              <button className="btn btn-danger btn-sm" style={{flex: 1, justifyContent: 'center'}}>■ Terminate</button>
            </div>
          </div>
        ))}
      </div>

      <div className="card card-pad mt-20">
        <div className="section-title">Recent Proctoring Events</div>
        <div className="table-wrap" style={{border: 'none'}}>
          <table>
            <thead><tr><th>Time</th><th>Candidate</th><th>Event</th><th>Severity</th><th>Action</th></tr></thead>
            <tbody>
              {fallbackEvents.map((evt: any, idx: number) => (
                <tr key={idx}>
                  <td className="mono">{evt.timestamp.substring(11, 19) || evt.timestamp}</td>
                  <td>{evt.candidate || 'Candidate ' + idx}</td>
                  <td>{evt.event_type}</td>
                  <td><span className={`badge ${evt.severity === 'HIGH' ? 'badge-red' : evt.severity === 'MEDIUM' ? 'badge-amber' : 'badge-gray'}`}>{evt.severity}</span></td>
                  <td><button className="btn btn-ghost btn-sm" onClick={() => navigate('/proctoring-review')}>Review →</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
