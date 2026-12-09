import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';

type Service = { status: string; detail: string };
export default function LiveMonitoring() {
  const [service, setService] = useState<Service | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const response = await api.get('/platform/capabilities');
      setService(response.data?.services?.proctoring || null);
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Platform capability status is unavailable.');
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  return <div className="w-full">
    <div className="page-header"><div><h1>Live Exam Monitoring</h1><div className="sub">Verified exam-session monitoring capability.</div></div><button className="btn btn-outline" onClick={() => void load()} disabled={loading}>Refresh</button></div>
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    <section className="card card-pad">
      {loading ? <p className="text-sm text-slate">Checking monitoring capability…</p> : <>
        <div className="flex justify-between items-center gap-8"><b>Proctoring service</b><span className="badge badge-gray">{service?.status || 'UNKNOWN'}</span></div>
        <p className="text-sm text-slate mt-12">{service?.detail || 'No capability status was returned.'}</p>
        <div className="divider mt-16 mb-16" />
        <p className="text-sm">The current candidate exam flow saves answers and enforces attempt expiry. Webcam capture, browser activity telemetry, real-time session tracking, warning actions and proctoring event storage are not implemented. No live sessions or event totals are fabricated here.</p>
      </>}
    </section>
  </div>;
}
