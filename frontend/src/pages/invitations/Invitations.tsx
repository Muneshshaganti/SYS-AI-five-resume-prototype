import React, { useEffect, useMemo, useState } from 'react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

type Job = { id: number; title: string; department?: string };
type Blueprint = { id: number; job_id: number; title: string; status: string };
type Application = {
  id: number; job_id: number; status: string;
  candidate: { full_name: string; email: string; phone?: string | null };
  job_title: string;
};
type Delivery = { channel: string; status: string; provider: string; summary?: string };
type Invitation = {
  id: number; application_id: number; candidate_name: string; candidate_email: string;
  assessment_title: string; status: string; expires_at: string;
  attempt_status?: string | null;
  deliveries: { id: number; channel: string; provider: string; status: string; attempt_count: number; summary: string }[];
};

export default function Invitations() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [jobId, setJobId] = useState('');
  const [blueprints, setBlueprints] = useState<Blueprint[]>([]);
  const [blueprintId, setBlueprintId] = useState('');
  const [applications, setApplications] = useState<Application[]>([]);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [providerStatus, setProviderStatus] = useState<Record<string, string>>({});
  const [channels, setChannels] = useState<string[]>([]);
  const [expiresInHours, setExpiresInHours] = useState(72);
  const [createdLinks, setCreatedLinks] = useState<{ application_id: number; candidate_invitation_url: string; deliveries: Delivery[] }[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const eligibleApplications = useMemo(
    () => applications.filter((item) => String(item.job_id) === jobId && !['REJECTED', 'WITHDRAWN'].includes(item.status)),
    [applications, jobId],
  );

  const loadInvitations = async () => {
    const response = await api.get('/assessments/invitations', { params: { blueprint_id: blueprintId || undefined } });
    setInvitations(response.data?.invitations || []);
  };

  const loadPageData = async () => {
    setLoading(true);
    setError('');
    const results = await Promise.allSettled([
      api.get('/jobs/'),
      api.get('/candidates/applications'),
      api.get('/assessments/provider-status'),
      api.get('/assessments/invitations'),
    ]);
    const failures: string[] = [];

    if (results[0].status === 'fulfilled') {
      const jobItems = results[0].value.data?.jobs || [];
      setJobs(jobItems);
      setJobId((current) => current || (jobItems[0] ? String(jobItems[0].id) : ''));
    } else failures.push('Jobs');

    if (results[1].status === 'fulfilled') {
      setApplications(results[1].value.data?.applications || []);
    } else failures.push('Applications');

    if (results[2].status === 'fulfilled') {
      const status = results[2].value.data || {};
      setProviderStatus(status);
      setChannels(['EMAIL', 'WHATSAPP'].filter((channel) =>
        status[channel.toLowerCase()] === 'CONFIGURED',
      ));
    } else failures.push('Provider status');

    if (results[3].status === 'fulfilled') {
      setInvitations(results[3].value.data?.invitations || []);
    } else failures.push('Issued invitations');

    if (failures.length) {
      setError('Some invitation data could not be loaded: ' + failures.join(', ') + '. Use Refresh to retry.');
    }
    setLoading(false);
  };

  useEffect(() => { void loadPageData(); }, []);

  useEffect(() => {
    if (!jobId) { setBlueprints([]); setBlueprintId(''); return; }
    api.get('/assessments/', { params: { job_id: jobId } })
      .then((response) => {
        const items = (response.data?.assessments || []).filter((item: Blueprint) => item.status === 'PUBLISHED');
        setBlueprints(items);
        setBlueprintId((current) => items.some((item: Blueprint) => String(item.id) === current) ? current : (items[0] ? String(items[0].id) : ''));
      })
      .catch((requestError: any) => setError(requestError?.response?.data?.detail || 'Published assessments could not be loaded.'));
  }, [jobId]);

  const providerConfigured = (channel: string) =>
    providerStatus[channel.toLowerCase()] === 'CONFIGURED';

  const toggleChannel = (channel: string, enabled: boolean) => {
    setChannels((current) => enabled
      ? Array.from(new Set([...current, channel]))
      : current.filter((item) => item !== channel));
  };

  const issueInvitations = async () => {
    if (!blueprintId || selectedIds.length === 0) { toast.error('Select a published assessment and at least one candidate.'); return; }
    setBusy(true); setError(''); setCreatedLinks([]);
    try {
      const response = await api.post('/assessments/invitations', {
        blueprint_id: Number(blueprintId), application_ids: selectedIds,
        expires_in_hours: expiresInHours, channels,
      });
      setCreatedLinks(response.data?.invitations || []);
      setSelectedIds([]);
      await loadInvitations();
      toast.success(String(response.data?.total || 0) + ' invitation(s) created. Check each provider status.');
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Invitations could not be issued.');
    } finally { setBusy(false); }
  };

  const retryDelivery = async (invitationId: number, channel: string) => {
    setBusy(true);
    try {
      const response = await api.post('/assessments/invitations/' + invitationId + '/retry', null, { params: { channel } });
      if (response.data?.candidate_invitation_url) {
        const invitation = invitations.find((item) => item.id === invitationId);
        setCreatedLinks((items) => [{
          application_id: invitation?.application_id || 0,
          candidate_invitation_url: response.data.candidate_invitation_url,
          deliveries: response.data.deliveries || [response.data.delivery],
        }, ...items]);
      }
      await loadInvitations();
      toast.success('Provider status: ' + (response.data?.status || 'recorded'));
    } catch (requestError: any) { toast.error(requestError?.response?.data?.detail || 'Retry failed.'); }
    finally { setBusy(false); }
  };

  const revokeInvitation = async (id: number) => {
    if (!window.confirm('Revoke this invitation? Its token will no longer be usable.')) return;
    setBusy(true);
    try { await api.post('/assessments/invitations/' + id + '/revoke'); await loadInvitations(); toast.success('Invitation revoked.'); }
    catch (requestError: any) { toast.error(requestError?.response?.data?.detail || 'Invitation could not be revoked.'); }
    finally { setBusy(false); }
  };

  if (loading) return <div className="card card-pad">Loading invitation data…</div>;

  return <div className="w-full">
    <div className="page-header">
      <div><h1>Assessment Invitations</h1><div className="sub">Issue unique candidate links and inspect provider acceptance, expiry, attempts and review status.</div></div>
      <button className="btn btn-outline" type="button" onClick={() => void loadPageData()} disabled={loading}>
        {loading ? 'Refreshing…' : 'Refresh'}
      </button>
    </div>
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    <div className="card card-pad mb-16">
      <div className="section-title">Provider configuration</div>
      <div className="flex gap-16 flex-wrap text-sm">
        <span>Email: <b className={providerConfigured('EMAIL') ? 'text-green-700' : 'text-amber-700'}>{providerStatus.email || 'UNKNOWN'}</b></span>
        <span>WhatsApp: <b className={providerConfigured('WHATSAPP') ? 'text-green-700' : 'text-amber-700'}>{providerStatus.whatsapp || 'UNKNOWN'}</b></span>
        <span>Assessment AI: <b>{providerStatus.assessment_ai || 'UNKNOWN'}</b></span>
      </div>
      <p className="text-xs text-slate mt-8">ACCEPTED means the provider accepted the request; it does not confirm recipient delivery. NOT_CONFIGURED means no message was sent. When neither delivery provider is configured, you can still create an invitation and securely share its candidate link manually.</p>
    </div>
    <div className="card card-pad mb-16">
      <div className="section-title">Create candidate invitations</div>
      <div className="grid-2">
        <div className="field"><label>Job</label><select value={jobId} onChange={(event) => { setJobId(event.target.value); setSelectedIds([]); }}>
          <option value="">Select a job</option>{jobs.map((job) => <option key={job.id} value={String(job.id)}>{job.title}</option>)}
        </select></div>
        <div className="field"><label>Published assessment</label><select value={blueprintId} onChange={(event) => setBlueprintId(event.target.value)}>
          <option value="">Select published assessment</option>{blueprints.map((item) => <option key={item.id} value={String(item.id)}>{item.title}</option>)}
        </select></div>
        <div className="field"><label>Invitation expiry (hours)</label><input type="number" min={1} max={720} value={expiresInHours} onChange={(event) => setExpiresInHours(Number(event.target.value))} /></div>
        <div className="field"><label>Delivery channels</label><div className="flex gap-16 mt-8">
          {['EMAIL', 'WHATSAPP'].map((channel) => <label key={channel} className="flex items-center gap-8" title={providerConfigured(channel) ? 'Send through configured provider' : channel + ' provider is not configured'}>
            <input type="checkbox" checked={channels.includes(channel)} disabled={!providerConfigured(channel)}
              onChange={(event) => toggleChannel(channel, event.target.checked)} />
            {channel} {!providerConfigured(channel) && <span className="text-xs text-slate">(not configured)</span>}
          </label>)}
        </div>
        <p className="text-xs text-slate mt-8">{channels.length ? 'Selected delivery channels: ' + channels.join(', ') : 'No delivery channel selected. The invitation will still be created; HR can share the generated candidate link manually.'}</p>
        </div>
      </div>
      <div className="section-title mt-16">Eligible applications for the selected job</div>
      <div className="text-xs text-slate mb-8">{eligibleApplications.length} eligible application(s)</div>
      <div className="table-wrap"><table><thead><tr><th></th><th>Candidate</th><th>Email</th><th>Application</th></tr></thead><tbody>
        {eligibleApplications.map((item) => <tr key={item.id}>
          <td><input type="checkbox" checked={selectedIds.includes(item.id)} onChange={(event) => setSelectedIds((ids) => event.target.checked ? [...ids, item.id] : ids.filter((id) => id !== item.id))} /></td>
          <td>{item.candidate.full_name}</td><td>{item.candidate.email}</td><td>{item.status}</td>
        </tr>)}
        {eligibleApplications.length === 0 && <tr><td colSpan={4}>No eligible applications for this job.</td></tr>}
      </tbody></table></div>
      <button className="btn btn-primary mt-16" disabled={busy || !blueprintId || !selectedIds.length} onClick={() => void issueInvitations()}>{busy ? 'Processing…' : 'Issue ' + selectedIds.length + ' invitation(s)'}</button>
    </div>
    {createdLinks.length > 0 && <div className="card card-pad mb-16">
      <div className="section-title">Invitation link details</div>
      <p className="text-xs text-slate mb-8">Candidate links contain one-time access tokens. Share them only with the intended candidate using an approved secure channel. Retrying delivery rotates the token and invalidates earlier links.</p>
      {createdLinks.map((item, index) => <div key={index} className="border-b py-8">
        <div className="text-sm">Application #{item.application_id} · {item.deliveries.map((delivery) => delivery.channel + ': ' + delivery.status).join(' · ')}</div>
        <div className="flex gap-8 mt-8 flex-wrap"><code className="text-xs break-all">{item.candidate_invitation_url}</code><button className="btn btn-outline btn-sm" onClick={() => { void navigator.clipboard.writeText(item.candidate_invitation_url); toast.success('Invitation link copied.'); }}>Copy link</button></div>
      </div>)}
    </div>}
    <div className="card card-pad">
      <div className="section-title">Issued invitations</div>
      <div className="table-wrap"><table><thead><tr><th>Candidate</th><th>Assessment</th><th>Status</th><th>Expiry</th><th>Attempt</th><th>Delivery</th><th>Actions</th></tr></thead><tbody>
        {invitations.map((item) => <tr key={item.id}>
          <td>{item.candidate_name}<div className="text-xs text-slate">{item.candidate_email}</div></td>
          <td>{item.assessment_title}</td><td>{item.status}</td><td>{new Date(item.expires_at).toLocaleString()}</td><td>{item.attempt_status || 'NOT_STARTED'}</td>
          <td>{item.deliveries.map((delivery) => <div key={delivery.id} className="text-xs">{delivery.channel}: {delivery.status} ({delivery.provider})</div>)}</td>
          <td><div className="flex gap-4 flex-wrap">
            {['EMAIL', 'WHATSAPP'].map((channel) => <button key={channel} className="btn btn-ghost btn-sm"
              disabled={busy || !providerConfigured(channel) || ['SUBMITTED','REVOKED','EXPIRED','DECLINED'].includes(item.status)}
              title={!providerConfigured(channel) ? channel + ' provider is not configured' : 'Retry delivery and rotate the invitation token'}
              onClick={() => void retryDelivery(item.id, channel)}>Retry {channel}</button>)}
            <button className="btn btn-ghost btn-sm" disabled={busy || ['SUBMITTED','REVOKED'].includes(item.status)} onClick={() => void revokeInvitation(item.id)}>Revoke</button>
          </div></td>
        </tr>)}
        {invitations.length === 0 && <tr><td colSpan={7}>No invitations have been issued yet.</td></tr>}
      </tbody></table></div>
    </div>
  </div>;
}
