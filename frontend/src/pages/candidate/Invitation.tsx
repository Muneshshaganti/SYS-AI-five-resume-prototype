import React from 'react';
import { useNavigate } from 'react-router-dom';

export default function Invitation() {
  const navigate = useNavigate();

  return (
    <div className="cand-shell">
      <div className="cand-card">
        <h2 style={{ fontSize: '20px', textAlign: 'center', marginBottom: '8px' }}>
          Assessment Invitation Not Available
        </h2>
        <div className="alert alert-amber mb-16" role="alert">
          <span className="alert-icon">ℹ️</span>
          <span>
            The candidate application API is available, but this build does not yet create or validate
            assessment invitations or secure exam access tokens.
          </span>
        </div>
        <p style={{ color: 'var(--slate)', fontSize: '13px', lineHeight: 1.7, marginBottom: '18px' }}>
          No assessment invitation has been issued from this page. The recruitment team will need
          a connected invitation service before an assessment can be scheduled.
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
