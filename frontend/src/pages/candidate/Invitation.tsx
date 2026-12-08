import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';

type InvitationInfo = {
  status: string;
  expires_at: string;
  candidate_name: string;
  job_title: string;
  assessment_title: string;
  duration_minutes: number;
  attempt_status?: string | null;
};

const TOKEN_KEY = 'sysai_assessment_token';

export default function Invitation() {
  const navigate = useNavigate();
  const [invitation, setInvitation] = useState<InvitationInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fragmentToken = new URLSearchParams(window.location.hash.replace(/^#/, '')).get('token') || '';
    const storedToken = fragmentToken || sessionStorage.getItem(TOKEN_KEY) || '';
    if (!storedToken) {
      setError('This invitation link is missing its access token. Ask the recruitment team to issue a new invitation.');
      setLoading(false);
      return;
    }
    sessionStorage.setItem(TOKEN_KEY, storedToken);
    window.history.replaceState(null, '', window.location.pathname);
    api.get('/candidate-assessments/invitation', { headers: { 'X-Assessment-Token': storedToken } })
      .then((response) => setInvitation(response.data))
      .catch((requestError: any) => setError(requestError?.response?.data?.detail || 'Invitation could not be validated.'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="cand-shell"><div className="cand-card">Validating your assessment invitation…</div></div>;

  return (
    <div className="cand-shell">
      <div className="cand-card">
        <h2 style={{ fontSize: '22px', textAlign: 'center', marginBottom: '12px' }}>Assessment Invitation</h2>
        {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
        {invitation && (
          <>
            <div className="card card-pad mb-16">
              <div className="text-sm text-slate mb-8">Candidate</div><b>{invitation.candidate_name}</b>
              <div className="text-sm text-slate mt-12">Position</div><b>{invitation.job_title}</b>
              <div className="text-sm text-slate mt-12">Assessment</div><b>{invitation.assessment_title}</b>
              <div className="text-sm text-slate mt-12">Duration</div><b>{invitation.duration_minutes} minutes</b>
              <div className="text-sm text-slate mt-12">Expires</div><b>{new Date(invitation.expires_at).toLocaleString('en-IN')}</b>
              <div className="text-sm text-slate mt-12">Status</div><b>{invitation.attempt_status || invitation.status}</b>
            </div>
            <p className="text-sm text-slate mb-16">This secure link is personal to your application. Do not share it. Webcam monitoring and code execution are not enabled in this build.</p>
            <button className="btn btn-primary w-full" onClick={() => navigate('/candidate-view/consent')} style={{ justifyContent: 'center' }}>Continue to assessment consent</button>
          </>
        )}
        {!invitation && <button className="btn btn-outline w-full mt-16" onClick={() => navigate('/candidate-view')}>Return to Candidate Portal</button>}
      </div>
    </div>
  );
}
