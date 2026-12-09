import React from 'react';

export default function ProctoringReview() {
  return <div className="w-full">
    <div className="page-header"><div><h1>Proctoring Review</h1><div className="sub">Review of verified monitoring records.</div></div></div>
    <section className="card card-pad">
      <span className="badge badge-gray">UNAVAILABLE</span>
      <h2 className="mt-12">No proctoring event API is connected</h2>
      <p className="text-sm text-slate mt-8">The current backend does not create or persist webcam, browser-telemetry or proctoring events. The candidate exam flow explicitly states that live proctoring is not enabled. Confirming or dismissing invented event records would be unsafe, so review actions are disabled until a real evidence and event pipeline is implemented.</p>
    </section>
  </div>;
}
