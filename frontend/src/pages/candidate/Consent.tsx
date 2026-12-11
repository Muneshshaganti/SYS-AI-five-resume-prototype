import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';

const TOKEN_KEY = 'sysai_assessment_token';

export default function Consent() {
  const navigate = useNavigate();
  const [consent, setConsent] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const continueToAssessment = async () => {
    const token = sessionStorage.getItem(TOKEN_KEY) || '';
    if (!token) {
      setError('Invitation token is missing. Reopen the original invitation link.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      await api.post('/candidate-assessments/invitation/consent', { consent }, {
        headers: { 'X-Assessment-Token': token },
      });
      navigate('/candidate-view/device-check');
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Consent could not be saved.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="cand-shell">
      <div className="cand-card">
        <h2 style={{ fontSize: '21px', textAlign: 'center', marginBottom: '12px' }}>Assessment Consent</h2>
        <p className="text-sm text-slate mb-16">Your consent records that you agree to take this assessment. Your answers and submission time will be stored for recruitment review. Objective questions may be automatically graded. Written, scenario, and coding answers require human review.</p>
        <div className="alert alert-amber mb-16" role="status">Camera access, face verification, screen recording, and live proctoring are not configured. This page does not request webcam or microphone access.</div>
        <label style={{ display: 'flex', alignItems: 'flex-start', gap: '10px', fontWeight: 500, marginBottom: '16px' }}>
          <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} style={{ marginTop: '3px' }} />
          <span>I agree to proceed with this assessment and understand that my answers and assessment activity will be saved for review.</span>
        </label>
        {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
        <button className="btn btn-primary w-full" disabled={!consent || saving} onClick={() => void continueToAssessment()} style={{ justifyContent: 'center' }}>{saving ? 'Saving consent…' : 'Agree and continue'}</button>
      </div>
    </div>
  );
}
