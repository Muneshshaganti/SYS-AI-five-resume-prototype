import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

export default function Consent() {
  const navigate = useNavigate();
  const [c1, setC1] = useState(false);
  const [c2, setC2] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleStart = async () => {
    if (!c1 || !c2) {
      toast.error('Please check both consent boxes to proceed.');
      return;
    }

    setLoading(true);
    try {
      // In a real app, the candidate has an exam token in URL or auth state
      const mockToken = "exam_token_12345";

      const response = await api.post('/exam/start', { token: mockToken });
      // The response gives us an attempt_id. We'd save this to state or pass via state
      const attemptId = response.data.attempt_id;

      navigate('/candidate-view/exam', { state: { attemptId } });
    } catch (err) {
      console.warn("Exam start API failed (mock token missing), proceeding visually", err);
      // Fallback for visual fidelity
      navigate('/candidate-view/exam', { state: { attemptId: 'mock-attempt-123' } });
    } finally {
      if (document.documentElement.requestFullscreen) {
        document.documentElement.requestFullscreen().catch(() => {});
      }
      setLoading(false);
    }
  };

  return (
    <div className="cand-shell">
      <div className="cand-card">
        <h2 style={{fontSize: '20px', textAlign: 'center', marginBottom: '6px'}}>Consent & Agreement</h2>
        <p style={{color: 'var(--slate)', fontSize: '13px', textAlign: 'center', marginBottom: '24px'}}>Please read and agree to proceed with the proctored exam</p>

        <div style={{background: 'var(--paper)', border: '1px solid var(--hairline)', borderRadius: '8px', padding: '16px', maxHeight: '220px', overflowY: 'auto', fontSize: '12.5px', lineHeight: 1.8, marginBottom: '16px'}}>
          <b>Proctoring Consent & Terms</b><br/><br/>
          By proceeding, you consent to:<br/>
          1. <b>Webcam Recording:</b> Your video will be monitored and recorded throughout the exam.<br/>
          2. <b>Screen Capture:</b> Your screen activity will be tracked. Tab switching is not permitted.<br/>
          3. <b>Face Verification:</b> Your face will be compared to your application photo at 5-minute intervals.<br/>
          4. <b>Data Storage:</b> All proctoring data is securely stored for 90 days for HR review.<br/>
          5. <b>Violation Policy:</b> Multiple violations may lead to disqualification from the recruitment process.<br/>
          6. <b>Exam Integrity:</b> Any attempt to use external resources, communicate with others, or have someone else take the exam will result in immediate disqualification.<br/><br/>
          Your data will not be shared with third parties and will be deleted after the recruitment cycle closes.
        </div>

        <label style={{display: 'flex', alignItems: 'flex-start', gap: '10px', fontSize: '13px', cursor: 'pointer', marginBottom: '10px'}}>
          <input
            type="checkbox"
            style={{marginTop: '3px', accentColor: 'var(--indigo)', width: '16px', height: '16px'}}
            checked={c1}
            onChange={e => setC1(e.target.checked)}
          />
          <span>I consent to webcam monitoring and face verification during this exam</span>
        </label>

        <label style={{display: 'flex', alignItems: 'flex-start', gap: '10px', fontSize: '13px', cursor: 'pointer', marginBottom: '20px'}}>
          <input
            type="checkbox"
            style={{marginTop: '3px', accentColor: 'var(--indigo)', width: '16px', height: '16px'}}
            checked={c2}
            onChange={e => setC2(e.target.checked)}
          />
          <span>I agree to the exam rules and understand that violations may lead to disqualification</span>
        </label>

        <button
          className="btn btn-primary w-full"
          style={{justifyContent: 'center', padding: '12px'}}
          onClick={handleStart}
          disabled={loading}
        >
          {loading ? 'Starting Exam...' : 'I Agree — Start Exam →'}
        </button>
      </div>
    </div>
  );
}
