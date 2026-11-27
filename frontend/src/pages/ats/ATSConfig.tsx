import React, { useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

const DEFAULT_WEIGHTS = {
  'Skills Match': 30,
  Experience: 25,
  Education: 20,
  Location: 15,
  'AI Semantic Match': 10,
};

type WeightKey = keyof typeof DEFAULT_WEIGHTS;

export default function ATSConfig() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const jobId = searchParams.get('jobId');
  const [weights, setWeights] = useState<Record<WeightKey, number>>({ ...DEFAULT_WEIGHTS });
  const [minimumScore, setMinimumScore] = useState(60);
  const [loading, setLoading] = useState(false);

  const totalWeight = useMemo(
    () => Object.values(weights).reduce((total, value) => total + Number(value || 0), 0),
    [weights],
  );
  const isValid = Object.values(weights).every((value) => Number.isFinite(value) && value >= 0 && value <= 100)
    && totalWeight === 100
    && minimumScore >= 0
    && minimumScore <= 100;

  const updateWeight = (key: WeightKey, value: string) => {
    const parsed = Number(value);
    setWeights((current) => ({ ...current, [key]: Number.isFinite(parsed) ? parsed : 0 }));
  };

  const handleReset = () => {
    setWeights({ ...DEFAULT_WEIGHTS });
    setMinimumScore(60);
  };

  const handleSave = async () => {
    if (!jobId) {
      toast.error('Create or select a job before saving ATS configuration.');
      return;
    }
    if (!isValid) {
      toast.error('ATS weights must total exactly 100%.');
      return;
    }

    setLoading(true);
    try {
      await api.post(`/jobs/${encodeURIComponent(jobId)}/ats-config`, {
        job_id: jobId,
        weights,
        thresholds: { minimum_score: minimumScore },
      });
      toast.success('ATS configuration saved.');
    } catch (error: any) {
      console.error('Failed to save ATS configuration', error);
      toast.error(error?.response?.data?.detail || 'ATS configuration was not saved. Check the API and try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>ATS Configuration</h1>
          <div className="sub">Configure role-specific scoring weights. The total must equal 100%.</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" onClick={handleReset} disabled={loading}>Reset Defaults</button>
          <button className="btn btn-primary" onClick={handleSave} disabled={loading || !jobId || !isValid}>
            {loading ? 'Saving…' : 'Save Configuration'}
          </button>
        </div>
      </div>

      {!jobId && (
        <div className="alert alert-amber mb-20">
          <span className="alert-icon">⚠️</span>
          <span>
            No job is selected. <Link to="/jobs/new" style={{fontWeight: 700, textDecoration: 'underline'}}>Create a job first</Link>, then return here to configure its ATS weights.
          </span>
        </div>
      )}

      <div className="stepper">
        <div className="step done"><div className="step-num">1</div>Job Details</div>
        <div className="step-line"></div>
        <div className="step active"><div className="step-num">2</div>ATS Configuration</div>
        <div className="step-line"></div>
        <div className="step"><div className="step-num">3</div>Screening</div>
        <div className="step-line"></div>
        <div className="step"><div className="step-num">4</div>Assessment</div>
      </div>

      <div className="grid-2">
        <div className="card card-pad">
          <div className="section-title">Scoring Criteria</div>
          {(Object.keys(DEFAULT_WEIGHTS) as WeightKey[]).map((key) => (
            <div key={key} className="field">
              <div className="flex justify-between items-center">
                <label htmlFor={`weight-${key}`}>{key}</label>
                <b className="mono">{weights[key]}%</b>
              </div>
              <input
                id={`weight-${key}`}
                type="range"
                min="0"
                max="100"
                step="1"
                value={weights[key]}
                onChange={(event) => updateWeight(key, event.target.value)}
              />
            </div>
          ))}
          <div className="divider"></div>
          <div className="flex justify-between items-center">
            <b>Total Weight</b>
            <b className="mono" style={{color: totalWeight === 100 ? 'var(--green)' : 'var(--red)'}}>{totalWeight}%</b>
          </div>
          <div className="text-xs text-slate mt-6" role="status">
            {totalWeight === 100 ? 'Weights are balanced and ready to save.' : 'Adjust the criteria so the total equals exactly 100%.'}
          </div>
        </div>

        <div>
          <div className="card card-pad mb-16">
            <div className="section-title">Minimum Screening Score</div>
            <div className="flex justify-between items-center">
              <label htmlFor="minimum-score">Threshold</label>
              <b className="mono">{minimumScore}/100</b>
            </div>
            <input id="minimum-score" type="range" min="0" max="100" value={minimumScore} onChange={(event) => setMinimumScore(Number(event.target.value))} />
            <p className="text-xs text-slate mt-8">This threshold is a screening aid. HR must review candidate evidence before making a decision.</p>
          </div>
          <div className="card card-pad">
            <div className="section-title">Candidate Data Requirements</div>
            <div className="alert alert-amber">
              <span className="alert-icon">⚠️</span>
              <span>Resume (PDF/DOCX) and reference photo (JPG/PNG) are required for the current candidate verification flow.</span>
            </div>
            <p className="text-sm text-slate mt-12">Confirm the photo collection purpose, consent wording, access permissions and retention period with the organisation before enabling biometric verification in production.</p>
          </div>
        </div>
      </div>

      <div className="flex gap-8 justify-end mt-20">
        <button className="btn btn-outline" onClick={() => navigate('/jobs')}>Back to Jobs</button>
        <button className="btn btn-primary" onClick={handleSave} disabled={loading || !jobId || !isValid}>
          {loading ? 'Saving…' : 'Save ATS Configuration'}
        </button>
      </div>
    </div>
  );
}
