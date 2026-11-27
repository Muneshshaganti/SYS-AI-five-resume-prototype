import React, { useState } from 'react';
import { api } from '../../lib/api';

export default function ProctoringReview() {
  const [loading, setLoading] = useState(false);
  const [reviewNote, setReviewNote] = useState('');

  const handleReviewEvent = async (eventId: string, status: string) => {
    setLoading(true);
    try {
      await api.post(`/proctoring/events/${eventId}/review`, {
        status: status,
        notes: reviewNote
      });
      alert(`Event marked as ${status}`);
    } catch (err) {
      console.warn("Failed to review event (mock ID)", err);
      alert(`Mock Review: Marked as ${status}`);
    } finally {
      setLoading(false);
      setReviewNote('');
    }
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Proctoring Review</h1>
          <div className="sub">Detailed proctoring analysis for completed exam sessions</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline">📥 Export Report</button>
        </div>
      </div>

      <div className="grid-2">
        <div className="card card-pad">
          <div className="section-title">Sandeep Kumar — Proctoring Summary</div>
          <div className="grid-2-eq mb-16">
            <div className="stat-box"><div className="n" style={{color: 'var(--red)'}}>2</div><div className="l">High Severity</div></div>
            <div className="stat-box"><div className="n" style={{color: 'var(--amber)'}}>3</div><div className="l">Medium Severity</div></div>
          </div>
          <div className="alert alert-red">
            <span className="alert-icon">🚨</span>
            <span><b>Recommendation:</b> Multiple high-severity violations detected. HR review required before proceeding to final decision.</span>
          </div>

          <div className="divider"></div>

          <div className="section-title" style={{fontSize: '13px'}}>Face Verification Log</div>
          {[
            ['14:05', '✅ MATCH', '98.2% confidence'],
            ['14:10', '✅ MATCH', '96.8% confidence'],
            ['14:15', '⚠️ NO FACE', 'Camera obstructed'],
            ['14:20', '✅ MATCH', '91.4% confidence'],
            ['14:25', '❌ MISMATCH', 'Different person detected']
          ].map(([t, r, c], i) => (
            <div key={i} className="check-row">
              <span className="mono text-xs" style={{color: 'var(--slate)'}}>{t}</span>
              <span className="text-sm">{r}</span>
              <span className="text-xs text-slate">{c}</span>
            </div>
          ))}
        </div>

        <div className="card card-pad">
          <div className="section-title">Identity Comparison</div>
          <div className="grid-2-eq mb-12">
            <div>
              <div className="text-xs text-slate mb-6" style={{textAlign: 'center'}}>Application Photo</div>
              <div style={{background: 'var(--paper)', border: '1px solid var(--hairline)', borderRadius: '8px', height: '140px', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '30px'}}>👤</div>
            </div>
            <div>
              <div className="text-xs text-slate mb-6" style={{textAlign: 'center'}}>Last Webcam Frame</div>
              <div style={{background: 'var(--paper)', border: '1px solid var(--hairline)', borderRadius: '8px', height: '140px', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '30px'}}>👥</div>
            </div>
          </div>

          <div className="alert alert-red">
            <span className="alert-icon">❌</span>
            <span>Last face check showed <b>possible impersonation</b>. Confidence: 34%. HR must decide whether to disqualify.</span>
          </div>

          <div className="divider"></div>

          <div className="section-title" style={{fontSize: '13px'}}>Flag Timeline</div>
          {[
            {e: 'Tab Switch', t: '14:32', s: 'HIGH', id: 'evt_1'},
            {e: 'Face Missing', t: '14:28', s: 'MEDIUM', id: 'evt_2'},
            {e: 'No Face', t: '14:15', s: 'HIGH', id: 'evt_3'},
            {e: 'Noise', t: '14:10', s: 'LOW', id: 'evt_4'}
          ].map((item, i) => (
            <div key={i} className="check-row" style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
              <span className="text-sm">{item.e}</span>
              <span className="mono text-xs text-slate">{item.t}</span>
              <span className={`badge ${item.s === 'HIGH' ? 'badge-red' : item.s === 'MEDIUM' ? 'badge-amber' : 'badge-gold'}`}>{item.s}</span>

              {item.s === 'HIGH' && (
                <button
                  className="btn btn-ghost btn-sm"
                  style={{padding: '2px 8px'}}
                  disabled={loading}
                  onClick={() => handleReviewEvent('00000000-0000-0000-0000-000000000000', 'CONFIRMED')}
                >
                  Confirm Viol.
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
