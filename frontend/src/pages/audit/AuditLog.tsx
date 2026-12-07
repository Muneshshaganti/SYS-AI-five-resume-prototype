import React from 'react';

export default function AuditLog() {
  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>System Audit Log</h1>
          <div className="sub">Traceable records of HR actions, candidate processing, and system events.</div>
        </div>
      </div>

      <div className="alert alert-amber mb-20" role="status">
        <span className="alert-icon">⚠️</span>
        <span>
          The audit-log read API and audit-event persistence are not connected in this build.
          No events are displayed or inferred, and this page must not be treated as an immutable
          production audit trail.
        </span>
      </div>

      <div className="card card-pad">
        <div className="section-title">Integration requirements</div>
        <ul className="text-sm text-slate" style={{ paddingLeft: '18px', lineHeight: 1.9 }}>
          <li>Persist authenticated actor, action, entity, timestamp, and request correlation ID.</li>
          <li>Record access to candidate personal data and document previews.</li>
          <li>Protect audit events from modification by normal HR users.</li>
          <li>Expose paginated, role-restricted audit queries with retention controls.</li>
        </ul>
      </div>
    </div>
  );
}
