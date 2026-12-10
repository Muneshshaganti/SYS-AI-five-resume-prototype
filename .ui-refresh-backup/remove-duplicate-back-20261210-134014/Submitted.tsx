import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../../lib/api';

type Receipt = {
  application_id: number;
  candidate_name?: string | null;
  job_title?: string | null;
  application_submitted_at?: string | null;
};

type AssessmentResult = {
  status?: string;
  score?: number | null;
};

export default function Submitted() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const type = params.get('type') || (sessionStorage.getItem('sysai_assessment_submitted') ? 'assessment' : 'application');
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [result, setResult] = useState<AssessmentResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const fallbackApplicationId = sessionStorage.getItem('sysai_application_id');

  const refresh = useCallback(async () => {
    setError('');
    try {
      if (type === 'assessment') {
        const token = sessionStorage.getItem('sysai_assessment_token') || '';
        if (!token) throw new Error('Assessment confirmation is unavailable in this browser session.');
        const response = await api.get('/candidate-assessments/invitation/result', {
          headers: { 'X-Assessment-Token': token },
        });
        setResult(response.data);
      } else {
        const token = sessionStorage.getItem('sysai_application_receipt') || '';
        if (!token) throw new Error('Your application was submitted, but confirmation details could not be loaded.');
        const response = await api.get('/candidates/applications/receipt', {
          headers: { 'X-Application-Receipt': token },
        });
        setReceipt(response.data);
      }
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || requestError.message || 'Confirmation details could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, [type]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const goBack = () => {
    if (window.history.length > 1) {
      navigate(-1);
    } else {
      navigate('/candidate-view');
    }
  };

  const submittedAt = receipt?.application_submitted_at
    ? new Date(receipt.application_submitted_at).toLocaleString('en-IN', {
        day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
      })
    : null;

  return (
    <div className="cand-shell">
      <div className="cand-card" style={{ textAlign: 'center', maxWidth: '680px', width: '100%', margin: '32px auto' }}>
        <div style={{ display: 'flex', justifyContent: 'flex-start', marginBottom: '24px' }}>
          <button type="button" className="btn btn-outline" onClick={goBack} aria-label="Go back to the previous page">
            ← Go Back
          </button>
        </div>

        {type === 'assessment' ? (
          <>
            <div aria-hidden="true" style={{ width: '64px', height: '64px', borderRadius: '50%', background: '#E8F7EE', color: '#16804A', display: 'grid', placeItems: 'center', fontSize: '34px', margin: '0 auto 16px' }}>✓</div>
            <h1 style={{ fontSize: '25px', marginBottom: '8px' }}>Assessment submitted successfully</h1>
            <p className="text-sm text-slate mb-16">Your answers have been submitted and saved. Thank you for completing the assessment.</p>
            {loading && <p className="text-sm text-slate">Loading your confirmation…</p>}
            {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
            {result && (
              <div className="card card-pad mb-16">
                <div><b>Assessment status:</b> {result.status || 'Submitted'}</div>
                {result.score !== null && result.score !== undefined && <div className="mt-8"><strong style={{ fontSize: '30px' }}>{result.score}%</strong></div>}
                {result.status === 'pending_hr_review' && <p className="text-sm text-slate mt-8">Your written or coding answers are waiting for review by the recruitment team.</p>}
              </div>
            )}
            <button type="button" className="btn btn-primary" onClick={() => navigate('/candidate-view')}>Return to Candidate Experience</button>
          </>
        ) : (
          <>
            <div aria-hidden="true" style={{ width: '72px', height: '72px', borderRadius: '50%', background: '#E8F7EE', color: '#16804A', display: 'grid', placeItems: 'center', fontSize: '40px', margin: '0 auto 18px' }}>✓</div>
            <h1 style={{ fontSize: '26px', marginBottom: '8px', color: 'var(--sys-navy, #17365D)' }}>Application submitted successfully!</h1>
            <p className="text-sm text-slate mb-16" style={{ maxWidth: '520px', marginLeft: 'auto', marginRight: 'auto', lineHeight: 1.6 }}>
              Thank you for applying. SysIntelli has received your application and resume. Your application is now with our recruitment team for review.
            </p>

            <div className="card card-pad text-left mb-16" style={{ background: '#F8FAFC', border: '1px solid #E2E8F0' }}>
              <div style={{ fontSize: '12px', color: '#64748B', marginBottom: '5px' }}>APPLICATION REFERENCE</div>
              <div style={{ fontSize: '24px', fontWeight: 800, color: 'var(--sys-navy, #17365D)' }}>
                #{receipt?.application_id ?? fallbackApplicationId ?? 'Submitted'}
              </div>
              {receipt?.job_title && <div style={{ marginTop: '12px' }}><span className="text-xs text-slate">Position</span><div><b>{receipt.job_title}</b></div></div>}
              {receipt?.candidate_name && <div style={{ marginTop: '8px' }}><span className="text-xs text-slate">Applicant</span><div><b>{receipt.candidate_name}</b></div></div>}
              {submittedAt && <div style={{ marginTop: '8px' }}><span className="text-xs text-slate">Submitted on</span><div><b>{submittedAt}</b></div></div>}
              {loading && <p className="text-xs text-slate mt-8">Loading your application reference details…</p>}
              {error && <p className="text-xs text-slate mt-8" role="status">Your submission is recorded. Some confirmation details are temporarily unavailable.</p>}
            </div>

            <div className="text-left mb-16" style={{ background: '#EFF6FF', border: '1px solid #BFDBFE', borderRadius: '10px', padding: '16px' }}>
              <b style={{ color: '#1E40AF' }}>What happens next?</b>
              <p className="text-sm" style={{ color: '#334155', lineHeight: 1.6, marginTop: '6px' }}>
                Our recruitment team will review your application. If your profile is selected for the next stage, we will contact you using the details you provided. You do not need to take any further action right now.
              </p>
            </div>

            <div className="flex gap-8 justify-center flex-wrap">
              <button type="button" className="btn btn-outline" onClick={goBack}>← Go Back</button>
              <button type="button" className="btn btn-primary" onClick={() => navigate('/candidate-view')}>Apply for Another Position</button>
            </div>
            <p className="text-xs text-slate mt-16">Please keep your application reference for future communication.</p>
          </>
        )}
      </div>
    </div>
  );
}
