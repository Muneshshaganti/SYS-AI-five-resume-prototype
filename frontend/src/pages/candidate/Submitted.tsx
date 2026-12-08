import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../../lib/api';

type Receipt = {
  application_id: number;
  candidate_name: string;
  job_title: string;
  application_status: string;
  ats_processing_status: string;
  ats_screening_status?: string | null;
  assessment_invitation_status: string;
  assessment_expires_at?: string | null;
  exam_attempt_status: string;
  assessment_result_status?: string | null;
};

export default function Submitted() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const type = params.get('type') || (sessionStorage.getItem('sysai_assessment_submitted') ? 'assessment' : 'application');
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    setError('');
    try {
      if (type === 'assessment') {
        const token = sessionStorage.getItem('sysai_assessment_token') || '';
        if (!token) throw new Error('Assessment token is missing.');
        const response = await api.get('/candidate-assessments/invitation/result', { headers: { 'X-Assessment-Token': token } });
        setResult(response.data);
      } else {
        const token = sessionStorage.getItem('sysai_application_receipt') || '';
        if (!token) throw new Error('Secure application receipt is not available in this browser session.');
        const response = await api.get('/candidates/applications/receipt', { headers: { 'X-Application-Receipt': token } });
        setReceipt(response.data);
      }
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || requestError.message || 'Status could not be refreshed.');
    } finally { setLoading(false); }
  }, [type]);

  useEffect(() => { void refresh(); }, [refresh]);

  return <div className="cand-shell"><div className="cand-card" style={{ textAlign: 'center' }}>
    <div style={{ fontSize: '44px', marginBottom: '10px' }}>✓</div>
    <h2 style={{ fontSize: '22px', marginBottom: '8px' }}>{type === 'assessment' ? 'Assessment submitted' : 'Application received'}</h2>
    <p className="text-sm text-slate mb-16">{type === 'assessment' ? 'Your answers have been submitted and stored for assessment review.' : 'Your application was received. The details below show the latest processing status.'}</p>
    {loading && <p className="text-sm text-slate">Loading status…</p>}
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    {receipt && <div className="card card-pad text-left mb-16">
      <div><b>Application #{receipt.application_id}</b> · {receipt.candidate_name}</div>
      <p className="text-sm text-slate mt-8">{receipt.job_title}</p>
      <div className="grid-2 mt-12">
        <div><span className="text-xs text-slate">Application</span><div><b>{receipt.application_status}</b></div></div>
        <div><span className="text-xs text-slate">ATS processing</span><div><b>{receipt.ats_processing_status}</b></div></div>
        <div><span className="text-xs text-slate">ATS screening</span><div><b>{receipt.ats_screening_status || 'PENDING'}</b></div></div>
        <div><span className="text-xs text-slate">Assessment invitation</span><div><b>{receipt.assessment_invitation_status}</b></div></div>
      </div>
      <p className="text-xs text-slate mt-12">Assessment attempt: {receipt.exam_attempt_status}. Result status: {receipt.assessment_result_status || 'NOT_AVAILABLE'}.</p>
    </div>}
    {result && <div className="card card-pad mb-16">
      <div><b>Result status: {result.status}</b></div>
      {result.score !== null && result.score !== undefined && <div className="mt-8"><strong style={{ fontSize: '30px' }}>{result.score}%</strong></div>}
      {result.status === 'pending_hr_review' && <p className="text-sm text-slate mt-8">Your written or coding answers are waiting for HR review.</p>}
    </div>}
    <div className="flex gap-8 justify-center flex-wrap">
      <button className="btn btn-outline" onClick={() => void refresh()}>Refresh status</button>
      <button className="btn btn-primary" onClick={() => navigate('/candidate-view')}>Return to Candidate Portal</button>
    </div>
  </div></div>;
}
