import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

type Policy = { id: number; version: number; name: string; weights: { ats: number; assessment: number; interview: number }; status: string; approved_at?: string | null };
type ScoreComponent = { score: number | null; source_id: number | null };
type ApplicationScore = {
  application_id: number; candidate_name: string; job_title: string;
  components: { ats: ScoreComponent; assessment: ScoreComponent; interview: ScoreComponent };
  final_score: number | null; status: string; missing_components: string[];
};

export default function FinalScoring() {
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [applications, setApplications] = useState<ApplicationScore[]>([]);
  const [name, setName] = useState('');
  const [atsWeight, setAtsWeight] = useState('');
  const [assessmentWeight, setAssessmentWeight] = useState('');
  const [interviewWeight, setInterviewWeight] = useState('');
  const [createReason, setCreateReason] = useState('');
  const [approvalReasons, setApprovalReasons] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const totalWeight = useMemo(() => [atsWeight, assessmentWeight, interviewWeight].reduce((sum, value) => sum + (value.trim() === '' ? 0 : Number(value)), 0), [atsWeight, assessmentWeight, interviewWeight]);
  const weightsValid = [atsWeight, assessmentWeight, interviewWeight].every((value) => value.trim() !== '' && Number.isFinite(Number(value)) && Number(value) >= 0 && Number(value) <= 100) && Math.abs(totalWeight - 100) < 0.001;

  const load = useCallback(async () => {
    setError('');
    try {
      const [active, scoreRows] = await Promise.all([api.get('/final-scoring/policy'), api.get('/final-scoring/applications')]);
      setPolicy(active.data?.policy || null);
      setApplications(scoreRows.data?.applications || []);
      try {
        const list = await api.get('/final-scoring/policies');
        setPolicies(list.data?.policies || []);
      } catch { setPolicies([]); }
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Final scoring data could not be loaded.');
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const createPolicy = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!weightsValid) { toast.error('Enter weights that total exactly 100%.'); return; }
    setSaving(true);
    try {
      await api.post('/final-scoring/policies', {
        name: name.trim(), ats_weight: Number(atsWeight), assessment_weight: Number(assessmentWeight),
        interview_weight: Number(interviewWeight), reason: createReason.trim(),
      });
      toast.success('Draft policy created. HR Admin approval is required before it is used.');
      setName(''); setAtsWeight(''); setAssessmentWeight(''); setInterviewWeight(''); setCreateReason('');
      await load();
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || 'Policy creation failed. HR Admin permission may be required.');
    } finally { setSaving(false); }
  };

  const approvePolicy = async (policyId: number) => {
    const reason = (approvalReasons[policyId] || '').trim();
    if (reason.length < 5) { toast.error('Enter an approval reason of at least five characters.'); return; }
    setSaving(true);
    try {
      await api.post('/final-scoring/policies/' + policyId + '/approve', { reason });
      toast.success('Policy approved. The previous policy, if any, is retired.');
      setApprovalReasons((current) => ({ ...current, [policyId]: '' }));
      await load();
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || 'Approval failed. HR Admin permission may be required.');
    } finally { setSaving(false); }
  };

  return <div className="w-full">
    <div className="page-header"><div><h1>Combined Final Scoring</h1><div className="sub">Combine ATS, reviewed assessment and completed interview results under an HR-approved policy.</div></div><button className="btn btn-outline" onClick={() => { setLoading(true); void load(); }} disabled={loading}>Refresh</button></div>
    <div className="alert alert-amber mb-16" role="note">No default weighting is assumed. HR Admin must define and approve the policy. A final score is withheld when any positively weighted component is missing or awaiting review.</div>
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    <section className="card card-pad mb-16">
      <div className="section-title">Active approved policy</div>
      {policy ? <><b>{policy.name} · Version {policy.version}</b><div className="grid-3 mt-12"><div>ATS: <b>{policy.weights.ats}%</b></div><div>Assessment: <b>{policy.weights.assessment}%</b></div><div>Interview: <b>{policy.weights.interview}%</b></div></div><div className="text-xs text-slate mt-8">Approved {policy.approved_at ? new Date(policy.approved_at).toLocaleString('en-IN') : '—'}</div></> : <p className="text-sm text-slate mt-8">No scoring policy has been approved. Combined scores remain unavailable.</p>}
    </section>
    <section className="card card-pad mb-16">
      <div className="section-title">Create a draft scoring policy</div>
      <form onSubmit={(event) => void createPolicy(event)}>
        <div className="field"><label htmlFor="policy-name">Policy name</label><input id="policy-name" value={name} onChange={(event) => setName(event.target.value)} required minLength={3} maxLength={160} placeholder="e.g. Engineering hiring score policy" /></div>
        <div className="grid-3">
          <div className="field"><label htmlFor="ats-weight">ATS weight (%)</label><input id="ats-weight" type="number" min="0" max="100" step="0.5" value={atsWeight} onChange={(event) => setAtsWeight(event.target.value)} required /></div>
          <div className="field"><label htmlFor="assessment-weight">Assessment weight (%)</label><input id="assessment-weight" type="number" min="0" max="100" step="0.5" value={assessmentWeight} onChange={(event) => setAssessmentWeight(event.target.value)} required /></div>
          <div className="field"><label htmlFor="interview-weight">Interview weight (%)</label><input id="interview-weight" type="number" min="0" max="100" step="0.5" value={interviewWeight} onChange={(event) => setInterviewWeight(event.target.value)} required /></div>
        </div>
        <div className="text-xs text-slate mb-12">Current total: {totalWeight.toFixed(2)}% · Required total: 100%</div>
        <div className="field"><label htmlFor="policy-reason">Policy basis</label><textarea id="policy-reason" rows={2} value={createReason} onChange={(event) => setCreateReason(event.target.value)} minLength={5} required placeholder="Record the HR rationale for proposing these weights." /></div>
        <button className="btn btn-primary" type="submit" disabled={!weightsValid || saving || !name.trim() || createReason.trim().length < 5}>Save draft policy</button>
      </form>
    </section>
    {policies.some((item) => item.status === 'DRAFT') && <section className="card card-pad mb-16"><div className="section-title">Draft policies awaiting HR Admin approval</div>
      {policies.filter((item) => item.status === 'DRAFT').map((item) => <div key={item.id} className="border-b py-12">
        <b>{item.name} · Version {item.version}</b><div className="text-sm text-slate">ATS {item.weights.ats}% · Assessment {item.weights.assessment}% · Interview {item.weights.interview}%</div>
        <div className="field mt-8"><label htmlFor={'approval-' + item.id}>Approval reason</label><input id={'approval-' + item.id} value={approvalReasons[item.id] || ''} onChange={(event) => setApprovalReasons((current) => ({ ...current, [item.id]: event.target.value }))} placeholder="Document the approval decision." /></div>
        <button className="btn btn-outline btn-sm" disabled={saving || (approvalReasons[item.id] || '').trim().length < 5} onClick={() => void approvePolicy(item.id)}>Approve policy</button>
      </div>)}
    </section>}
    <section className="card card-pad">
      <div className="section-title">Application-level final scores</div>
      {loading ? <p className="text-sm text-slate">Loading scores…</p> : !applications.length ? <p className="text-sm text-slate">No applications are available for combined scoring.</p> : <div className="table-wrap"><table>
        <thead><tr><th>Candidate / role</th><th>ATS</th><th>Assessment</th><th>Interview</th><th>Final score</th><th>Status / missing items</th></tr></thead>
        <tbody>{applications.map((item) => <tr key={item.application_id}>
          <td><b>{item.candidate_name}</b><div className="text-xs text-slate">{item.job_title} · Application #{item.application_id}</div></td>
          <td>{item.components.ats.score == null ? 'Pending' : item.components.ats.score.toFixed(2) + '%'}</td>
          <td>{item.components.assessment.score == null ? 'Pending HR review' : item.components.assessment.score.toFixed(2) + '%'}</td>
          <td>{item.components.interview.score == null ? 'Pending scorecard' : item.components.interview.score.toFixed(2) + '%'}</td>
          <td><b>{item.final_score == null ? '—' : item.final_score.toFixed(2) + '%'}</b></td>
          <td><span className="badge">{item.status.replaceAll('_', ' ')}</span>{item.missing_components?.length > 0 && <div className="text-xs text-slate">{item.missing_components.join(', ')}</div>}</td>
        </tr>)}</tbody>
      </table></div>}
    </section>
  </div>;
}
