import React from 'react';
import { useNavigate } from 'react-router-dom';

export default function Submitted() {
  const navigate = useNavigate();

  return (
    <div className="cand-shell">
      <div className="cand-card" style={{textAlign: 'center'}}>
        <div style={{fontSize: '60px', marginBottom: '16px'}}>🎉</div>
        <h2 style={{fontSize: '24px', marginBottom: '8px'}}>Assessment Submitted!</h2>
        <p style={{color: 'var(--slate)', fontSize: '13px', marginBottom: '24px'}}>Thank you. Your assessment has been successfully submitted and is being evaluated.</p>

        <div className="card card-pad mb-16" style={{textAlign: 'left', background: 'var(--green-light)', borderColor: 'var(--green)'}}>
          <div className="check-row">
            <span style={{fontSize: '13px', fontWeight: 600, color: 'var(--green)'}}>✅ Assessment</span>
            <span className="text-sm text-slate">Submitted successfully</span>
          </div>
          <div className="check-row">
            <span style={{fontSize: '13px', fontWeight: 600, color: 'var(--green)'}}>📊 Evaluation</span>
            <span className="text-sm text-slate">AI scoring in progress (5–10 min)</span>
          </div>
          <div className="check-row">
            <span style={{fontSize: '13px', fontWeight: 600, color: 'var(--green)'}}>📧 Confirmation Email</span>
            <span className="text-sm text-slate">Sent to your inbox</span>
          </div>
          <div className="check-row">
            <span style={{fontSize: '13px', fontWeight: 600, color: 'var(--green)'}}>💬 WhatsApp</span>
            <span className="text-sm text-slate">Confirmation message sent</span>
          </div>
          <div className="check-row">
            <span style={{fontSize: '13px', fontWeight: 600, color: 'var(--green)'}}>⏱️ Results</span>
            <span className="text-sm text-slate">You will hear back within 3–5 business days</span>
          </div>
        </div>

        <div className="alert alert-indigo">
          <span className="alert-icon">ℹ️</span>
          <span>HR will review your profile, ATS score, and assessment results before making a decision. You will be notified by Email and WhatsApp.</span>
        </div>

        <div style={{marginTop: '24px', padding: '16px', background: 'var(--paper)', borderRadius: '8px'}}>
          <div style={{fontSize: '12px', color: 'var(--slate)'}}>Your Reference Number</div>
          <div style={{fontFamily: "'IBM Plex Mono', monospace", fontSize: '18px', fontWeight: 600, color: 'var(--indigo)', marginTop: '4px'}}>SYS-2026-BA-04012</div>
        </div>

        <button className="btn btn-outline w-full mt-16" style={{justifyContent: 'center'}} onClick={() => navigate('/login')}>Return to Login</button>
      </div>
    </div>
  );
}
