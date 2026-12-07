import React from 'react';
import { useNavigate } from 'react-router-dom';

export default function Exam() {
  const navigate = useNavigate();

  return (
    <div className="cand-shell">
      <div className="cand-card">
        <h2 style={{ fontSize: '20px', textAlign: 'center', marginBottom: '8px' }}>
          Exam Workspace Unavailable
        </h2>
        <div className="alert alert-amber mb-16" role="alert">
          <span className="alert-icon">⚠️</span>
          <span>
            A real assessment attempt, answer persistence, code execution sandbox, and proctoring
            service are not connected to the backend yet.
          </span>
        </div>
        <p style={{ color: 'var(--slate)', fontSize: '13px', lineHeight: 1.7, marginBottom: '18px' }}>
          This page will not show sample test results, assign a simulated score, or claim that
          proctoring is active. The assessment cannot be started or submitted until the backend
          attempt lifecycle and secure execution services are available.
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
