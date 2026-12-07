import React from 'react';

export default function Invitations() {
  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Assessment Invitations</h1>
          <div className="sub">Invitation creation and delivery status for selected candidates.</div>
        </div>
      </div>

      <div className="alert alert-amber mb-20" role="status">
        <span className="alert-icon">⚠️</span>
        <span>
          Invitation delivery is not connected to the backend in this build. The notification,
          secure-token, expiry, and delivery-receipt APIs are not available, so this action is
          disabled rather than reporting a false success.
        </span>
      </div>

      <div className="card card-pad">
        <div className="section-title">Integration status</div>
        <p className="text-sm text-slate">
          Candidate applications can be reviewed in the Candidates module. Assessment invitations
          should only be enabled after the backend can create a unique candidate invitation, issue a
          time-limited secure token, persist its status, and confirm the delivery provider response.
        </p>
        <button className="btn btn-outline mt-16" disabled title="Notification API is not implemented">
          Invitation sending unavailable
        </button>
      </div>
    </div>
  );
}
