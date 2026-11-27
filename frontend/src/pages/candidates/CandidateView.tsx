import React, { useState } from 'react';

export default function CandidateView() {
  const [step, setStep] = useState(1);
  return (
    <div style={{ width: '100%', maxWidth: '620px', background: '#fff', borderRadius: '16px', boxShadow: '0 8px 30px rgba(20,23,31,0.09)', border: '1px solid var(--hairline)', padding: '36px' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '9px', justifyContent: 'center', marginBottom: '24px' }}>
        <div style={{ width: '28px', height: '28px', borderRadius: '6px', background: 'linear-gradient(135deg, var(--gold), #8C6A22)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'Fraunces', fontWeight: 700, fontSize: '15px', color: '#1a1200' }}>S</div>
        <div style={{ fontFamily: 'Fraunces', fontWeight: 600, fontSize: '18px', color: 'var(--indigo-dark)' }}>SYS AI</div>
      </div>

      <div style={{ textAlign: 'center', marginBottom: '32px' }}>
        <h1 style={{ fontSize: '24px', color: 'var(--ink)' }}>Senior Frontend Developer</h1>
        <p style={{ color: 'var(--slate)', fontSize: '14px', marginTop: '4px' }}>AI-Powered Screening & Assessment</p>
      </div>

      <div className="stepper" style={{ justifyContent: 'center' }}>
        <div className={`step ${step >= 1 ? 'active' : ''}`}><div className="step-num">1</div>Upload Resume</div>
        <div className="step-line"></div>
        <div className={`step ${step >= 2 ? 'active' : ''}`}><div className="step-num">2</div>System Check</div>
        <div className="step-line"></div>
        <div className={`step ${step >= 3 ? 'active' : ''}`}><div className="step-num">3</div>Live Exam</div>
      </div>

      {step === 1 && (
        <div className="mt-24">
          <div style={{ border: '2px dashed rgba(99, 102, 241, 0.25)', borderRadius: 'var(--radius)', padding: '48px 32px', textAlign: 'center', background: 'rgba(99, 102, 241, 0.03)', cursor: 'pointer' }}>
            <div style={{ fontSize: '24px', marginBottom: '12px' }}>📄</div>
            <div style={{ fontWeight: 600, color: 'var(--indigo-dark)', marginBottom: '4px' }}>Drag & drop your resume here</div>
            <div style={{ fontSize: '12px', color: 'var(--slate)' }}>PDF, DOCX up to 10MB</div>
            <button className="btn btn-primary mt-16" onClick={() => setStep(2)}>Browse Files</button>
          </div>

          <div className="alert alert-indigo mt-16">
            <div className="alert-icon">✨</div>
            <div><b>AI Review Active.</b> Your resume will be instantly analyzed against the job requirements using our Resume Agent.</div>
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="mt-24">
          <div className="card p-20">
            <div className="check-row">
              <div className="font-bold text-sm">Camera & Microphone</div>
              <span className="badge badge-green">✓ Ready</span>
            </div>
            <div className="check-row">
              <div className="font-bold text-sm">Face Verification</div>
              <span className="badge badge-amber">Action Required</span>
            </div>
            <div className="check-row">
              <div className="font-bold text-sm">Screen Sharing Permission</div>
              <span className="badge badge-green">✓ Ready</span>
            </div>
          </div>
          <button className="btn btn-primary w-full mt-24" style={{ justifyContent: 'center' }} onClick={() => setStep(3)}>Start Exam</button>
        </div>
      )}

      {step === 3 && (
        <div className="mt-24 text-center">
          <h2 style={{ color: 'var(--indigo-dark)' }}>Live Assessment Environment</h2>
          <p className="text-slate mt-12 mb-24">You are now entering the secure proctored environment.</p>
          <button className="btn btn-gold w-full" style={{ justifyContent: 'center' }} onClick={() => alert("Launching Secure Browser...")}>Launch Exam Sandbox</button>
        </div>
      )}
    </div>
  );
}
