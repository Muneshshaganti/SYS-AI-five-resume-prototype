import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { api } from '../../lib/api';

type Capability = { status: string; detail: string };
type CapabilityResponse = { services: Record<string, Capability>; features: Record<string, string> };

const STATUS = {
  ready: new Set(['CONFIGURED', 'AVAILABLE', 'HEALTHY']),
  action: new Set(['MANUAL', 'DEGRADED', 'PARTIAL']),
  unavailable: new Set(['NOT_CONFIGURED', 'NOT_IMPLEMENTED', 'UNAVAILABLE', 'DISCONNECTED', 'FAILED', 'ERROR']),
};

function statusClass(status: string) {
  const value = (status || 'UNKNOWN').toUpperCase();
  if (STATUS.ready.has(value)) return 'badge badge-green';
  if (STATUS.action.has(value)) return 'badge badge-amber';
  if (STATUS.unavailable.has(value)) return 'badge badge-red';
  return 'badge badge-gray';
}

function statusLabel(status: string) {
  return (status || 'UNKNOWN').replaceAll('_', ' ').toLowerCase()
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

const SERVICE_GROUPS: Array<{ title: string; description: string; keys: string[] }> = [
  {
    title: 'Core infrastructure',
    description: 'Runtime dependencies and private resume storage.',
    keys: ['database', 'resume_storage'],
  },
  {
    title: 'AI and candidate assessment',
    description: 'AI generation, proctoring and code-execution capabilities.',
    keys: ['assessment_ai', 'proctoring', 'code_execution'],
  },
  {
    title: 'Candidate communications',
    description: 'Outbound invitation providers. Configuration does not prove message delivery.',
    keys: ['email', 'whatsapp'],
  },
  {
    title: 'Interview collaboration',
    description: 'Calendar and meeting-link integrations.',
    keys: ['calendar', 'meeting_links'],
  },
];

export default function PlatformSettings() {
  const [data, setData] = useState<CapabilityResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [checkedAt, setCheckedAt] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = await api.get('/platform/capabilities');
      const payload = response.data as CapabilityResponse;
      setData(payload);
      setCheckedAt(new Date().toISOString());
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Platform capability status could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const serviceGroups = useMemo(() => {
    const services = data?.services || {};
    const known = new Set(SERVICE_GROUPS.flatMap((group) => group.keys));
    const groups: Array<{ title: string; description: string; rows: ReadonlyArray<readonly [string, Capability]> }> = SERVICE_GROUPS.map((group) => ({
      ...group,
      rows: group.keys.filter((key) => services[key]).map((key) => [key, services[key]] as const),
    })).filter((group) => group.rows.length > 0);
    const other = Object.entries(services).filter(([key]) => !known.has(key));
    if (other.length) groups.push({
      title: 'Other services',
      description: 'Additional runtime capability checks.',
      rows: other,
    });
    return groups;
  }, [data]);

  const summary = useMemo(() => {
    const values = Object.values(data?.services || {}).map((item) => item.status.toUpperCase());
    return {
      ready: values.filter((value) => STATUS.ready.has(value)).length,
      action: values.filter((value) => STATUS.action.has(value)).length,
      unavailable: values.filter((value) => STATUS.unavailable.has(value)).length,
      total: values.length,
    };
  }, [data]);

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Platform Settings & Integrations</h1>
          <div className="sub">Operational capability health and integration readiness.</div>
        </div>
        <button className="btn btn-outline" type="button" onClick={() => void load()} disabled={loading}>
          {loading ? 'Checking…' : 'Refresh status'}
        </button>
      </div>

      {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}

      {loading && !data ? (
        <div className="card card-pad" role="status">Checking platform capabilities…</div>
      ) : data ? (
        <>
          <div className="alert alert-indigo mb-16">
            This page reads runtime capability configuration. It does not expose or change secrets. A CONFIGURED status means the required settings exist; it does not replace an end-to-end connectivity or delivery test.
          </div>

          <div className="grid-3 mb-16">
            <div className="card card-pad stripe-green">
              <div className="val mono">{summary.ready}</div>
              <div className="lbl">Available / configured</div>
            </div>
            <div className="card card-pad stripe-amber">
              <div className="val mono">{summary.action}</div>
              <div className="lbl">Manual / partial action</div>
            </div>
            <div className="card card-pad stripe-amber">
              <div className="val mono">{summary.unavailable}</div>
              <div className="lbl">Unavailable / not configured</div>
            </div>
          </div>

          <section className="card card-pad mb-16">
            <div className="flex items-center justify-between gap-8 flex-wrap mb-12">
              <div className="section-title">Service readiness</div>
              <span className="text-xs text-slate">
                {summary.total} service checks · Last checked {checkedAt ? new Date(checkedAt).toLocaleString('en-IN') : 'unknown'}
              </span>
            </div>
            <div className="flex gap-8 flex-wrap text-xs text-slate mb-12">
              <span><span className="badge badge-green">Ready</span> Configured or available</span>
              <span><span className="badge badge-amber">Action</span> Manual or partial</span>
              <span><span className="badge badge-red">Unavailable</span> Missing or unimplemented</span>
            </div>
            <div className="flex flex-col gap-16">
              {serviceGroups.map((group) => (
                <div key={group.title}>
                  <div className="section-title">{group.title}</div>
                  <p className="text-xs text-slate mb-8">{group.description}</p>
                  <div className="grid-2">
                    {group.rows.map(([name, item]) => (
                      <article key={name} className="check-row">
                        <div className="flex justify-between items-start gap-8">
                          <b>{name.replaceAll('_', ' ')}</b>
                          <span className={statusClass(item.status)}>{statusLabel(item.status)}</span>
                        </div>
                        <p className="text-xs text-slate mt-6">{item.detail}</p>
                      </article>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="card card-pad">
            <div className="section-title">Application feature availability</div>
            <div className="grid-2">
              {Object.entries(data.features || {}).map(([name, status]) => (
                <div key={name} className="check-row flex justify-between items-center gap-8">
                  <span className="text-sm">{name.replaceAll('_', ' ')}</span>
                  <span className={statusClass(status)}>{statusLabel(status)}</span>
                </div>
              ))}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}
