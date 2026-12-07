import React from 'react';
import { useNavigate } from 'react-router-dom';

export default function Consent() {
  const navigate = useNavigate();

  return (
    <div className="cand-shell">
      <div className="cand-card">
        <h2 style={{ fontSize: '20px', textAlign: 'center', marginBottom: '8px' }}>
          Assessment Session Unavailable
        </h2>
        <div className="alert alert-amber mb-16" role="alert">
          <span className="alert-icon">⚠️</span>
          <span>
            The assessment-session and proctoring APIs are not connected in this build.
            No exam attempt can be started or saved from this page.
          </span>
        </div>
        <p style={{ color: 'var(--slate)', fontSize: '13px', lineHeight: 1.7, marginBottom: '18px' }}>
          Do not provide biometric or webcam consent here. Webcam recording, screen monitoring,
          face verification, exam submissions, and retention controls must be implemented and
          approved before this workflow is enabled.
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
