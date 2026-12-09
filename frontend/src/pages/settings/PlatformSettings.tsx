import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';

type Capability = { status: string; detail: string };
type CapabilityResponse = { services: Record<string, Capability>; features: Record<string, string> };

const statusClass = (status: string) => {
  if (['CONFIGURED', 'AVAILABLE'].includes(status)) return 'badge badge-green';
  if (['MANUAL'].includes(status)) return 'badge badge-amber';
  return 'badge badge-gray';
};

export default function PlatformSettings() {
  const [data, setData] = useState<CapabilityResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const response = await api.get('/platform/capabilities');
      setData(response.data);
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Platform capability status could not be loaded.');
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  return <div className="w-full">
    <div className="page-header"><div><h1>Platform Settings & Integrations</h1><div className="sub">Runtime capability status reported by the backend configuration.</div></div><button className="btn btn-outline" onClick={() => void load()} disabled={loading}>Refresh status</button></div>
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    {loading ? <div className="card card-pad">Checking platform capabilities…</div> : data && <>
      <div className="alert alert-indigo mb-20">This page reports configuration and implemented capabilities. It does not display secret values or modify environment credentials.</div>
      <section className="card card-pad mb-20"><div className="section-title">External services</div>
        <div className="grid-2">{Object.entries(data.services).map(([name, item]) => <div key={name} className="check-row">
          <div className="flex justify-between items-center gap-8"><b>{name.replaceAll('_', ' ')}</b><span className={statusClass(item.status)}>{item.status.replaceAll('_', ' ')}</span></div>
          <p className="text-xs text-slate mt-6">{item.detail}</p>
        </div>)}</div>
      </section>
      <section className="card card-pad"><div className="section-title">Application feature availability</div>
        <div className="grid-2">{Object.entries(data.features).map(([name, status]) => <div key={name} className="check-row flex justify-between items-center gap-8"><span className="text-sm">{name.replaceAll('_', ' ')}</span><span className={statusClass(status)}>{status}</span></div>)}</div>
      </section>
    </>}
  </div>;
}
