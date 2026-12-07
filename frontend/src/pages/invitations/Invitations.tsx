import React, { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

interface CandidateOption {
  id: string;
  full_name?: string;
  name?: string;
  email?: string;
  ats_score?: number | { total_score?: number };
  status?: string;
}

const getRows = (payload: any): CandidateOption[] => {
  if (Array.isArray(payload)) return payload;
  return payload?.candidates || payload?.items || [];
};

const getScore = (candidate: CandidateOption) => {
  const raw = typeof candidate.ats_score === 'number' ? candidate.ats_score : candidate.ats_score?.total_score;
  const score = Number(raw);
  return raw != null && Number.isFinite(score) ? score : null;
};

export default function Invitations() {
  const [searchParams] = useSearchParams();
  const candidateId = searchParams.get('candidateId');
  const [candidates, setCandidates] = useState<CandidateOption[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>(candidateId ? [candidateId] : []);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [search, setSearch] = useState('');
  const [deliveryResults, setDeliveryResults] = useState<Array<{ id: string; name: string; success: boolean; message: string }>>([]);

  useEffect(() => {
    let active = true;
    const loadCandidates = async () => {
      setLoading(true);
      setLoadError('');
      try {
        const response = await api.get('/candidates/');
        const rows = getRows(response.data);
        if (active) {
          setCandidates(rows);
          if (candidateId && rows.some((candidate) => String(candidate.id) === candidateId)) {
            setSelectedIds([candidateId]);
          } else if (candidateId) {
            setSelectedIds([]);
            setLoadError('The selected candidate was not found in the current candidate response.');
          }
        }
      } catch (error) {
        console.error('Failed to load candidates for invitations', error);
        if (active) setLoadError('Candidates could not be loaded. No invitation has been sent.');
      } finally {
        if (active) setLoading(false);
      }
    };
    void loadCandidates();
    return () => { active = false; };
  }, [candidateId]);

  const filteredCandidates = useMemo(() => {
    const term = search.trim().toLowerCase();
    return candidates.filter((candidate) => {
      const name = candidate.full_name || candidate.name || '';
      return !term || name.toLowerCase().includes(term) || (candidate.email || '').toLowerCase().includes(term);
    });
  }, [candidates, search]);

  const toggleCandidate = (id: string) => {
    setSelectedIds((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id]);
  };

  const handleSend = async () => {
    const selected = candidates.filter((candidate) => selectedIds.includes(String(candidate.id)));
    if (selected.length === 0) {
      toast.error('Select at least one candidate.');
      return;
    }

    setSending(true);
    setDeliveryResults([]);
    const results = await Promise.all(selected.map(async (candidate) => {
      const name = candidate.full_name || candidate.name || 'Candidate';
      try {
        await api.post('/notifications/send', {
          template_name: 'assessment_invitation',
          candidate_id: candidate.id,
          channel: 'EMAIL',
        });
        return { id: String(candidate.id), name, success: true, message: 'Email request accepted by API' };
      } catch (error: any) {
        console.error(`Invitation failed for ${name}`, error);
        return {
          id: String(candidate.id),
          name,
          success: false,
          message: error?.response?.data?.detail || 'API request failed',
        };
      }
    }));

    setDeliveryResults(results);
    const succeeded = results.filter((result) => result.success).length;
    const failed = results.length - succeeded;
    if (succeeded) toast.success(`${succeeded} email invitation request(s) accepted.`);
    if (failed) toast.error(`${failed} invitation request(s) failed. Review the delivery results below.`);
    setSending(false);
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Assessment Invitations</h1>
          <div className="sub">Select candidate records and submit email invitation requests through the notification API.</div>
        </div>
        <button className="btn btn-primary" onClick={handleSend} disabled={sending || loading || selectedIds.length === 0}>
          {sending ? 'Sending…' : `Send Email to Selected (${selectedIds.length})`}
        </button>
      </div>

      <div className="alert alert-indigo mb-20">
        <span className="alert-icon">ℹ️</span>
        <span>This screen currently requests the EMAIL channel only. WhatsApp delivery, secure token creation, expiry management and delivery receipts must be confirmed in the backend before they are represented as active features.</span>
      </div>

      {loadError && <div className="alert alert-amber mb-20" role="alert"><span className="alert-icon">⚠️</span><span>{loadError}</span></div>}

      <div className="grid-2-eq mb-20">
        <div className="card card-pad stripe-indigo">
          <div className="section-title">Email Template Preview</div>
          <div style={{background: 'var(--paper)', borderRadius: '8px', padding: '16px', fontSize: '12.5px', lineHeight: 1.8}}>
            <b>Subject:</b> Your assessment invitation<br/><br/>
            Dear <b>[Candidate Name]</b>,<br/><br/>
            You have been invited to complete an assessment for the role you applied to.<br/><br/>
            <b>Assessment details and secure access link</b> will be supplied by the backend invitation service after a successful request.
          </div>
        </div>
        <div className="card card-pad">
          <div className="section-title">Dispatch Controls</div>
          <div className="text-sm text-slate">Selected candidates: <b>{selectedIds.length}</b></div>
          <div className="text-sm text-slate mt-8">Candidate records loaded: <b>{loading ? 'Loading…' : candidates.length}</b></div>
          <div className="text-sm text-slate mt-8">Channel: <b>Email</b></div>
          <div className="text-sm text-slate mt-8">Delivery status: <b>Shown per request below</b></div>
        </div>
      </div>

      <div className="card card-pad">
        <div className="flex justify-between items-center gap-12 mb-16" style={{flexWrap: 'wrap'}}>
          <div className="section-title" style={{margin: 0}}>Candidates to Invite</div>
          <div className="flex gap-8 items-center">
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search candidates…" aria-label="Search candidates" />
            <button className="btn btn-outline btn-sm" onClick={() => setSelectedIds(filteredCandidates.map((candidate) => String(candidate.id)))} disabled={loading || filteredCandidates.length === 0}>Select filtered</button>
            <button className="btn btn-ghost btn-sm" onClick={() => setSelectedIds([])} disabled={selectedIds.length === 0}>Clear</button>
          </div>
        </div>

        {loading ? <div className="text-sm text-slate">Loading candidate records…</div> : candidates.length === 0 ? <div className="text-sm text-slate">No candidates are available to invite.</div> : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th><input type="checkbox" aria-label="Select all filtered candidates" checked={filteredCandidates.length > 0 && filteredCandidates.every((candidate) => selectedIds.includes(String(candidate.id)))} onChange={(event) => setSelectedIds(event.target.checked ? filteredCandidates.map((candidate) => String(candidate.id)) : [])} /></th>
                  <th>Candidate</th><th>ATS Score</th><th>Email</th><th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filteredCandidates.map((candidate) => {
                  const id = String(candidate.id);
                  const score = getScore(candidate);
                  return (
                    <tr key={id}>
                      <td><input type="checkbox" checked={selectedIds.includes(id)} onChange={() => toggleCandidate(id)} aria-label={`Select ${candidate.full_name || candidate.name || id}`} /></td>
                      <td><b>{candidate.full_name || candidate.name || 'Unnamed candidate'}</b></td>
                      <td className="mono">{score === null ? 'Pending' : `${score}/100`}</td>
                      <td>{candidate.email || '—'}</td>
                      <td><span className="badge badge-gray">{candidate.status || 'Unknown'}</span></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {deliveryResults.length > 0 && (
        <div className="card card-pad mt-20">
          <div className="section-title">Invitation Request Results</div>
          <div className="text-xs text-slate mb-12">A successful API response confirms request acceptance only. It does not independently confirm inbox delivery.</div>
          {deliveryResults.map((result) => (
            <div key={result.id} className="check-row flex justify-between items-center gap-12">
              <b className="text-sm">{result.name}</b>
              <span className={`badge ${result.success ? 'badge-green' : 'badge-red'}`}>{result.success ? 'Accepted' : 'Failed'}</span>
              <span className="text-xs text-slate">{result.message}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
