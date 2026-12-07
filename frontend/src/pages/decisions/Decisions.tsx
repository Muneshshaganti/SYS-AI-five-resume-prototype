import React, { useEffect, useState } from 'react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

interface CandidateRecord {
  id: string;
  application_id?: string;
  full_name?: string;
  name?: string;
  email?: string;
  status?: string;
  ats_score?: number | { total_score?: number };
  applications?: Array<{
    id?: string;
    status?: string;
    ats_score?: number | { total_score?: number };
    assessment_score?: number;
    final_score?: number;
  }>;
  assessment_score?: number;
  final_score?: number;
}

const readCandidates = (data: any): CandidateRecord[] =>
  Array.isArray(data) ? data : Array.isArray(data?.candidates) ? data.candidates : Array.isArray(data?.items) ? data.items : [];
const applicationIdOf = (candidate: CandidateRecord) => candidate.application_id || candidate.applications?.[0]?.id || '';
const statusOf = (candidate: CandidateRecord) => String(candidate.status || candidate.applications?.[0]?.status || 'PENDING').toUpperCase();
const numericScore = (value: any): number | null => {
  const raw = typeof value === 'object' && value !== null ? value.total_score : value;
  const parsed = Number(raw);
  return raw == null || !Number.isFinite(parsed) ? null : parsed;
};

export default function Decisions() {
  const [candidates, setCandidates] = useState<CandidateRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [loadingIds, setLoadingIds] = useState<string[]>([]);

  useEffect(() => {
    let active = true;
    const fetchCandidates = async () => {
      setLoading(true);
      setError('');
      try {
        const response = await api.get('/candidates/');
        if (active) setCandidates(readCandidates(response.data));
      } catch (requestError) {
        console.error('Failed to load decision candidates', requestError);
        if (active) setError('Candidate decision records could not be loaded. No decision actions are available.');
      } finally {
        if (active) setLoading(false);
      }
    };
    void fetchCandidates();
    return () => { active = false; };
  }, []);

  const handleDecision = async (candidate: CandidateRecord, decision: 'SELECTED' | 'HOLD' | 'REJECTED') => {
    const applicationId = applicationIdOf(candidate);
    const id = String(candidate.id);
    if (!applicationId) {
      toast.error('This candidate has no application ID. The decision API requires an application ID.');
      return;
    }
    setLoadingIds((current) => [...current, id]);
    try {
      await api.post(`/candidates/applications/${encodeURIComponent(applicationId)}/decision`, {
        decision,
        reason: 'Decision recorded by HR from the Final Decisions screen.',
      });
      setCandidates((current) => current.map((item) =>
        String(item.id) === id
          ? { ...item, status: decision, applications: item.applications?.map((app, index) => index === 0 ? { ...app, status: decision } : app) }
          : item,
      ));
      toast.success(`${decision} decision saved for ${candidate.full_name || candidate.name || 'candidate'}.`);
    } catch (requestError: any) {
      console.error('Failed to save HR decision', requestError);
      toast.error(requestError?.response?.data?.detail || 'Decision was not saved. Please retry.');
    } finally {
      setLoadingIds((current) => current.filter((value) => value !== id));
    }
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div><h1>Final HR Decisions</h1><div className="sub">Record the final decision against a real application record.</div></div>
        <button className="btn btn-outline" onClick={() => window.location.reload()} disabled={loading}>Refresh</button>
      </div>
      <div className="alert alert-amber mb-20"><span className="alert-icon">⚠️</span><span><b>HR owns the final decision.</b> AI scores are decision support only. Review available evidence before selecting, holding or rejecting.</span></div>
      {error && <div className="alert alert-amber mb-20" role="alert"><span className="alert-icon">⚠️</span><span>{error}</span></div>}
      <div className="card card-pad">
        <div className="section-title">Candidate Decision Queue</div>
        {loading ? <div className="text-sm text-slate p-16" role="status">Loading candidate records…</div> : candidates.length === 0 ? <div className="text-sm text-slate p-16">{error ? 'Candidate data is unavailable.' : 'No candidate records returned by the API.'}</div> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Candidate</th><th>ATS Score</th><th>Assessment</th><th>Final Score</th><th>Status</th><th>HR Decision</th></tr></thead>
              <tbody>{candidates.map((candidate) => {
                const id = String(candidate.id);
                const app = candidate.applications?.[0];
                const appId = applicationIdOf(candidate);
                const status = statusOf(candidate);
                const finalized = ['SELECTED', 'REJECTED', 'HIRED'].includes(status);
                const ats = numericScore(candidate.ats_score ?? app?.ats_score);
                const assessment = numericScore(candidate.assessment_score ?? app?.assessment_score);
                const finalScore = numericScore(candidate.final_score ?? app?.final_score);
                const name = candidate.full_name || candidate.name || 'Unnamed candidate';
                return (
                  <tr key={id}>
                    <td><b>{name}</b><div className="text-xs text-slate">{candidate.email || '—'}</div></td>
                    <td className="mono">{ats === null ? '—' : `${ats}/100`}</td>
                    <td className="mono">{assessment === null ? '—' : `${assessment}/100`}</td>
                    <td className="mono">{finalScore === null ? '—' : `${finalScore}/100`}</td>
                    <td><span className="badge badge-gray">{status}</span></td>
                    <td>{finalized ? <span className="text-xs text-slate">Decision recorded</span> : (
                      <div className="flex gap-6" style={{flexWrap: 'wrap'}}>
                        <button className="btn btn-danger-o btn-sm" disabled={!appId || loadingIds.includes(id)} onClick={() => void handleDecision(candidate, 'REJECTED')}>Reject</button>
                        <button className="btn btn-amber btn-sm" disabled={!appId || loadingIds.includes(id)} onClick={() => void handleDecision(candidate, 'HOLD')}>Hold</button>
                        <button className="btn btn-green btn-sm" disabled={!appId || loadingIds.includes(id)} onClick={() => void handleDecision(candidate, 'SELECTED')}>{loadingIds.includes(id) ? 'Saving…' : 'Select'}</button>
                      </div>
                    )}{!appId && !finalized && <div className="text-xs text-slate mt-6">Application ID missing; actions disabled.</div>}</td>
                  </tr>
                );
              })}</tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
