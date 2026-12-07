
import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';

interface JobRecord {
  id: string;
  title: string;
  department?: string;
  location?: string;
  status?: string;
  applicant_count?: number;
  applications_count?: number;
  created_at?: string;
}

function readJobs(payload: any): JobRecord[] {
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.jobs)) return payload.jobs;
  if (Array.isArray(payload?.items)) return payload.items;
  return [];
}

const OPEN_STATUSES = ['APPROVED', 'OPEN', 'ACTIVE', 'PUBLISHED'];

export default function Jobs() {
  const navigate = useNavigate();

  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const [approvingJobId, setApprovingJobId] = useState<string | null>(null);

  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  const loadJobs = async () => {
    setLoading(true);
    setError('');

    try {
      const response = await api.get('/jobs');
      setJobs(readJobs(response.data));
    } catch (requestError) {
      console.error('Failed to load jobs', requestError);
      setError('Could not load jobs. Check the API connection and try again.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadJobs();
  }, []);

  const handleApproveJob = async (job: JobRecord) => {
    const confirmed = window.confirm(
      `Are you sure you want to approve "${job.title}"?`
    );

    if (!confirmed) return;

    setApprovingJobId(String(job.id));
    setActionError('');
    setSuccessMessage('');

    try {
      const response = await api.post(`/jobs/${job.id}/approve`);

      console.log('Job approval response:', response.data);

      setSuccessMessage(`${job.title} approved successfully.`);

      await loadJobs();
    } catch (requestError: any) {
      console.error('Job approval failed:', requestError);

      setActionError(
        requestError?.response?.data?.detail ||
        'Unable to approve the job. Please try again.'
      );
    } finally {
      setApprovingJobId(null);
    }
  };

  const filteredJobs = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();

    return jobs.filter((job) => {
      const matchesQuery = !normalizedQuery || [
        job.title,
        job.department,
        job.location,
      ].some((value) =>
        value?.toLowerCase().includes(normalizedQuery)
      );

      const normalizedStatus = (job.status || 'UNKNOWN').toUpperCase();

      const matchesStatus =
        statusFilter === 'ALL' ||
        (statusFilter === 'OPEN' &&
          OPEN_STATUSES.includes(normalizedStatus)) ||
        (statusFilter === 'APPROVED' &&
          normalizedStatus === 'APPROVED') ||
        (statusFilter === 'CLOSED' &&
          ['CLOSED', 'ARCHIVED', 'INACTIVE'].includes(normalizedStatus)) ||
        (statusFilter === 'DRAFT' &&
          normalizedStatus === 'DRAFT');

      return matchesQuery && matchesStatus;
    });
  }, [jobs, query, statusFilter]);

  const openJobsCount = jobs.filter((job) =>
    OPEN_STATUSES.includes((job.status || '').toUpperCase())
  ).length;

  const applicantsCount = jobs.reduce(
    (total, job) =>
      total + Number(job.applicant_count ?? job.applications_count ?? 0),
    0
  );

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Job Management</h1>
          <div className="sub">
            Create openings, track applicants and manage recruitment pipelines.
          </div>
        </div>

        <button
          className="btn btn-primary"
          onClick={() => navigate('/jobs/new')}
        >
          + Create Job
        </button>
      </div>

      <div className="grid-3 mb-20">
        <div className="card card-pad stripe-indigo">
          <div className="val mono" style={{ fontSize: '22px' }}>
            {jobs.length}
          </div>
          <div className="lbl">Total Jobs</div>
        </div>

        <div className="card card-pad stripe-green">
          <div className="val mono" style={{ fontSize: '22px' }}>
            {openJobsCount}
          </div>
          <div className="lbl">Open Jobs</div>
        </div>

        <div className="card card-pad stripe-amber">
          <div className="val mono" style={{ fontSize: '22px' }}>
            {applicantsCount}
          </div>
          <div className="lbl">Applicants Across Jobs</div>
        </div>
      </div>

      <div className="card card-pad">
        <div
          className="flex justify-between items-center gap-12 mb-16"
          style={{ flexWrap: 'wrap' }}
        >
          <div className="field" style={{ flex: '1 1 260px', margin: 0 }}>
            <label htmlFor="job-search">Search jobs</label>

            <input
              id="job-search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search by title, department or location"
            />
          </div>

          <div className="field" style={{ width: '180px', margin: 0 }}>
            <label htmlFor="job-status">Status</label>

            <select
              id="job-status"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
            >
              <option value="ALL">All statuses</option>
              <option value="OPEN">Open</option>
              <option value="APPROVED">Approved</option>
              <option value="DRAFT">Draft</option>
              <option value="CLOSED">Closed</option>
            </select>
          </div>
        </div>

        {actionError && (
          <div className="alert alert-amber mb-16" role="alert">
            <span className="alert-icon">⚠️</span>
            <span>{actionError}</span>
          </div>
        )}

        {successMessage && (
          <div className="alert mb-16" role="status">
            <span>{successMessage}</span>
          </div>
        )}

        {loading ? (
          <div className="text-sm text-slate p-20" role="status">
            Loading job openings…
          </div>
        ) : error ? (
          <div className="alert alert-amber" role="alert">
            <span className="alert-icon">⚠️</span>
            <span>{error}</span>
            <button
              className="btn btn-ghost btn-sm"
              onClick={() => void loadJobs()}
            >
              Retry
            </button>
          </div>
        ) : filteredJobs.length === 0 ? (
          <div className="text-center p-24">
            <h3 style={{ fontSize: '16px', marginBottom: '6px' }}>
              {jobs.length === 0
                ? 'No job openings yet'
                : 'No jobs match these filters'}
            </h3>

            <p className="text-sm text-slate mb-16">
              {jobs.length === 0
                ? 'Create your first opening to start the recruitment workflow.'
                : 'Change the search term or status filter.'}
            </p>

            {jobs.length === 0 && (
              <button
                className="btn btn-primary"
                onClick={() => navigate('/jobs/new')}
              >
                Create your first job
              </button>
            )}
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Job Title</th>
                  <th>Department</th>
                  <th>Location</th>
                  <th>Applicants</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {filteredJobs.map((job) => {
                  const status = (job.status || 'Unknown').toUpperCase();

                  const statusClass = OPEN_STATUSES.includes(status)
                    ? 'badge-green'
                    : status === 'DRAFT'
                      ? 'badge-amber'
                      : 'badge-gray';

                  const isApproving =
                    approvingJobId === String(job.id);

                  return (
                    <tr key={job.id}>
                      <td>
                        <b>{job.title || 'Untitled role'}</b>
                      </td>

                      <td>{job.department || '—'}</td>

                      <td>{job.location || '—'}</td>

                      <td className="mono">
                        {job.applicant_count ?? job.applications_count ?? 0}
                      </td>

                      <td>
                        <span className={`badge ${statusClass}`}>
                          {job.status || 'Unknown'}
                        </span>
                      </td>

                      <td>
                        {job.created_at
                          ? new Date(job.created_at).toLocaleDateString()
                          : '—'}
                      </td>

                      <td>
                        <div
                          className="flex gap-6"
                          style={{ flexWrap: 'wrap' }}
                        >
                          <button
                            className="btn btn-ghost btn-sm"
                            onClick={() =>
                              navigate(
                                `/ats-config?jobId=${encodeURIComponent(job.id)}`
                              )
                            }
                          >
                            Configure ATS
                          </button>

                          <button
                            className="btn btn-ghost btn-sm"
                            onClick={() => navigate('/candidates')}
                          >
                            View candidates →
                          </button>

                          {status === 'DRAFT' && (
                            <button
                              className="btn btn-primary btn-sm"
                              disabled={approvingJobId !== null}
                              onClick={() => void handleApproveJob(job)}
                            >
                              {isApproving ? 'Approving...' : 'Approve'}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
