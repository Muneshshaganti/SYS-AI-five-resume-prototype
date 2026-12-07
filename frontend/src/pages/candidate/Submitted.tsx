import React from 'react';
import { useNavigate } from 'react-router-dom';

export default function Submitted() {
  const navigate = useNavigate();

  return (
    <div className="cand-shell">
      <div className="cand-card" style={{ textAlign: 'center' }}>
        <div style={{ fontSize: '48px', marginBottom: '12px' }}>✓</div>
        <h2 style={{ fontSize: '22px', marginBottom: '8px' }}>Application Received</h2>
        <p style={{ color: 'var(--slate)', fontSize: '13px', marginBottom: '18px', lineHeight: 1.7 }}>
          The recruitment API accepted your candidate application. This confirms the application
          submission only; it does not mean an assessment has been issued or completed.
        </p>
        <div className="alert alert-amber mb-16" role="status">
          <span className="alert-icon">ℹ️</span>
          <span>
            Assessment invitations, exam attempts, AI assessment scoring, email delivery, and WhatsApp
            notifications are not connected in this build.
          </span>
        </div>
        <button
          className="btn btn-outline w-full mt-16"
          style={{ justifyContent: 'center' }}
          onClick={() => navigate('/candidate-view')}
        >
          Return to Candidate Portal
        </button>
      </div>
    </div>
  );
}
