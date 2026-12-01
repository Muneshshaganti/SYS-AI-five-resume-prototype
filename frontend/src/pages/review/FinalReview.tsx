import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';

interface CandidateRecord {
  id: string;
  full_name?: string;
  name?: string;
  email?: string;
  status?: string;
  ats_score?: number | { total_score?: number };
  assessment_score?: number;
  final_score?: number;
  proctoring_risk?: string;
  risk_level?: string;
  ai_recommendation?: string;
  applications?: Array<{
    ats_score?: number | { total_score?: number };
    assessment_score?: number;
    final_score?: number;
    status?: string;
    proctoring_risk?: string;
    ai_recommendation?: string;
  }>;
}

const readCandidates = (data: any): CandidateRecord[] =>
  Array.isArray(data) ? data : Array.isArray(data?.candidates) ? data.candidates : Array.isArray(data?.items) ? data.items : [];
const score = (value: any): number | null => {
  const raw = typeof value === 'object' && value !== null ? value.total_score : value;
  const parsed = Number(raw);
  return raw == null || !Number.isFinite(parsed) ? null : parsed;
};
const statusOf = (candidate: CandidateRecord) => String(candidate.status || candidate.applications?.[0]?.status || '—');

export default function FinalReview() {
  const navigate = useNavigate();
  const [candidates, setCandidates] = useState<CandidateRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const response = await api.get('/candidates');
        if (active) setCandidates(readCandidates(response.data));
      } catch (requestError) {
        console.error('Failed to load final review candidates', requestError);
        if (active) setError('Candidate scores could not be loaded. Check the candidate API and try again.');
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => { active = false; };
  }, []);

  const exportCsv = () => {
    const rows = [
      ['Candidate', 'Email', 'ATS Score', 'Assessment Score', 'Final Score', 'Proctoring Risk', 'AI Recommendation', 'HR Status'],
      ...candidates.map((candidate) => {
        const app = candidate.applications?.[0];
        return [
          candidate.full_name || candidate.name || '',
          candidate.email || '',
          score(candidate.ats_score ?? app?.ats_score) ?? '',
          score(candidate.assessment_score ?? app?.assessment_score) ?? '',
          score(candidate.final_score ?? app?.final_score) ?? '',
          candidate.proctoring_risk || app?.proctoring_risk || '',
          candidate.ai_recommendation || app?.ai_recommendation || '',
          statusOf(candidate),
        ];
      }),
    ];
    const csv = rows.map((row) => row.map((value) => '"' + String(value).replace(/"/g, '""') + '"').join(',')).join('\n');
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'candidate-final-review.csv';
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div><h1>Final Candidate Review</h1><div className="sub">Review scoring outputs and evidence actually returned by the recruitment API before HR makes a final decision.</div></div>
        <div className="flex gap-8">
          <button className="btn btn-outline" onClick={exportCsv} disabled={!candidates.length}>Export Report</button>
          <button className="btn btn-primary" onClick={() => navigate('/decisions')}>Proceed to Decisions →</button>
        </div>
      </div>

      <div className="alert alert-indigo mb-20">
        <span className="alert-icon">ℹ️</span>
        <span>Final-score formula, assessment marks, interview scores and proctoring risk are shown only when the backend provides those fields. No score is calculated or inferred in this screen. HR remains responsible for the final decision.</span>
      </div>

      {error && <div className="alert alert-amber mb-20" role="alert"><span className="alert-icon">⚠️</span><span>{error}</span></div>}

      <div className="card card-pad">
        <div className="section-title">Final Review Queue</div>
        {loading ? <div className="text-sm text-slate p-16" role="status">Loading candidate scores…</div> : candidates.length === 0 ? <div className="text-sm text-slate p-16">{error ? 'Review data unavailable.' : 'No candidates returned by the API.'}</div> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Candidate</th><th>ATS Score</th><th>Assessment</th><th>Final Score</th><th>Proctoring Risk</th><th>AI Recommendation</th><th>HR Status</th><th></th></tr></thead>
              <tbody>{candidates.map((candidate) => {
                const app = candidate.applications?.[0];
                const ats = score(candidate.ats_score ?? app?.ats_score);
                const assessment = score(candidate.assessment_score ?? app?.assessment_score);
                const final = score(candidate.final_score ?? app?.final_score);
                const risk = candidate.proctoring_risk || app?.proctoring_risk;
                const recommendation = candidate.ai_recommendation || app?.ai_recommendation;
                return (
                  <tr key={candidate.id}>
                    <td><b>{candidate.full_name || candidate.name || 'Unnamed candidate'}</b><div className="text-xs text-slate">{candidate.email || '—'}</div></td>
                    <td className="mono">{ats === null ? '—' : `${ats}/100`}</td>
                    <td className="mono">{assessment === null ? '—' : `${assessment}/100`}</td>
                    <td className="mono">{final === null ? 'Pending' : `${final}/100`}</td>
                    <td>{risk ? <span className="badge badge-gray">{risk}</span> : '—'}</td>
                    <td>{recommendation ? <span className="badge badge-indigo">{recommendation}</span> : '—'}</td>
                    <td>{statusOf(candidate)}</td>
                    <td><button className="btn btn-ghost btn-sm" onClick={() => navigate('/candidates')}>Open candidate list →</button></td>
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
