import React from 'react';

export default function HRInterviews() {
  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>HR & Technical Interviews</h1>
          <div className="sub">Candidate interview scheduling and interview records.</div>
        </div>
      </div>

      <div className="alert alert-amber mb-20" role="status">
        <span className="alert-icon">⚠️</span>
        <span>
          Interview scheduling is not connected to the backend in this build. The interview
          list, schedule, update, and persistence endpoints are not available, so scheduling
          is disabled.
        </span>
      </div>

      <div className="card card-pad">
        <div className="section-title">Integration requirements</div>
        <ul className="text-sm text-slate" style={{ paddingLeft: '18px', lineHeight: 1.9 }}>
          <li>Persist interview records against a real candidate and interviewer ID.</li>
          <li>Validate future dates, time zones, duration, and scheduling conflicts.</li>
          <li>Return the saved interview record and status from the API.</li>
          <li>Connect calendar and meeting-link providers before displaying those as active.</li>
          <li>Persist interview scorecards before including them in final hiring decisions.</li>
        </ul>
        <button className="btn btn-outline mt-16" disabled title="Interview persistence API is not implemented">
          Interview scheduling unavailable
        </button>
      </div>
    </div>
  );
}
