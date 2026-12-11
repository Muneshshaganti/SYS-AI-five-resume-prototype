import React from 'react';
import { useNavigate } from 'react-router-dom';

export default function DeviceCheck() {
  const navigate = useNavigate();
  return (
    <div className="cand-shell">
      <div className="cand-card" style={{ maxWidth: '640px' }}>
        <h2 style={{ fontSize: '21px', textAlign: 'center', marginBottom: '12px' }}>Before you begin</h2>
        <div className="alert alert-amber mb-16" role="status">Automated proctoring, camera capture, identity matching, and device telemetry are not configured. No biometric or webcam data will be collected by this assessment flow.</div>
        <p className="text-sm text-slate mb-16">Please keep a stable internet connection. Your answers are saved to the server as you work. The server enforces the assessment expiry time.</p>
        <button className="btn btn-primary w-full" style={{ justifyContent: 'center' }} onClick={() => navigate('/candidate-view/exam')}>Open assessment</button>
      </div>
    </div>
  );
}
