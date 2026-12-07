import React from 'react';

export default function Analytics() {
  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Recruitment Analytics</h1>
          <div className="sub">Live reporting from persisted recruitment, screening, assessment, and interview records.</div>
        </div>
      </div>

      <div className="alert alert-amber mb-20" role="status">
        <span className="alert-icon">ℹ️</span>
        <span>
          Advanced analytics are not connected to a reporting API in this build. The previous
          sample charts and candidate counts were static examples and have been removed so they
          cannot be mistaken for live company data.
        </span>
      </div>

      <div className="card card-pad">
        <div className="section-title">Available live metrics</div>
        <p className="text-sm text-slate">
          Open the Dashboard for current metrics returned by the backend. More detailed recruitment
          funnels, source attribution, time-to-hire, assessment trends, and interviewer analytics
          require dedicated reporting queries and persisted records.
        </p>
      </div>
    </div>
  );
}
