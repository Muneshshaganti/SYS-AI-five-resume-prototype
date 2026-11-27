import React from 'react';
import { Link } from 'react-router-dom';

export default function Jobs() {
  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Active Jobs</h1>
          <div className="sub">Manage your recruitment pipelines.</div>
        </div>
        <div className="flex gap-8">
          <Link to="/jobs/new" className="btn btn-primary">
            <span>＋</span> Create New Job
          </Link>
        </div>
      </div>
      <div className="card text-center p-4">
        <p>Your job pipelines will appear here.</p>
      </div>
    </div>
  );
}
