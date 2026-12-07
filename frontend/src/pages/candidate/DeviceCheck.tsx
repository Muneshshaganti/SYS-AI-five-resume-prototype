import React from 'react';
import { useNavigate } from 'react-router-dom';

export default function DeviceCheck() {
  const navigate = useNavigate();

  return (
    <div className="cand-shell">
      <div className="cand-card" style={{ maxWidth: '640px' }}>
        <h2 style={{ fontSize: '20px', textAlign: 'center', marginBottom: '8px' }}>
          Device Verification Unavailable
        </h2>
        <div className="alert alert-amber mb-16" role="alert">
          <span className="alert-icon">⚠️</span>
          <span>
            This build does not connect to a real camera capture, device telemetry, face verification,
            or proctoring service. No reference photo has been captured or enrolled.
          </span>
        </div>
        <p style={{ color: 'var(--slate)', fontSize: '13px', lineHeight: 1.7, marginBottom: '18px' }}>
          The previous visual-only check has been disabled. Do not rely on this page for identity
          verification or assessment eligibility.
        </p>
        <button
          className="btn btn-primary w-full"
          style={{ justifyContent: 'center', padding: '12px' }}
          onClick={() => navigate('/candidate-view')}
        >
          Return to Candidate Portal
        </button>
      </div>
    </div>
  );
}
