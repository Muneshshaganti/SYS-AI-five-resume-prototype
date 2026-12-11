
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

interface JobRecord {
  id: string | number;
  title: string;
  department?: string;
  location?: string;
  status?: string;
  ats_config_approved?: boolean;
  applicant_count?: number;
  applications_count?: number;
  created_at?: string;
}

function readJobs(payload: unknown): JobRecord[] {
  if (Array.isArray(payload)) return payload as JobRecord[];

  if (payload && typeof payload === 'object') {
    const data = payload as { jobs?: unknown; items?: unknown };

    if (Array.isArray(data.jobs)) return data.jobs as JobRecord[];
    if (Array.isArray(data.items)) return data.items as JobRecord[];
  }

  return [];
}

function apiErrorMessage(error: any): string {
  const status = error?.response?.status;
  const detail = error?.response?.data?.detail;

  if (typeof detail === 'string' && detail.trim()) return detail;
  if (status === 401) return 'Your HR session has expired. Sign out and sign in again.';
  if (status === 403) return 'Your account does not have permission to manage jobs.';
  if (!error?.response) {
    return 'The API could not be reached. Check that the backend is running on port 8001.';
  }

  return `Could not complete the request (HTTP ${status || 'unknown'}).`;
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
  const [publishingJobId, setPublishingJobId] = useState<string | null>(null);

  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  const loadJobs = useCallback(async () => {
    setLoading(true);
    setError('');

    try {
      const response = await api.get('/jobs/');
      setJobs(readJobs(response.data));
    } catch (requestError) {
      console.error('Failed to load jobs', requestError);
      setError(apiErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadJobs();
  }, [loadJobs]);

  const handleApproveJob = async (job: JobRecord) => {
    const confirmed = window.confirm(
      `Are you sure you want to approve "${job.title}"?`
    );

    if (!confirmed) return;

    setApprovingJobId(String(job.id));
    setActionError('');
    setSuccessMessage('');

    try {
      await api.post(`/jobs/${encodeURIComponent(String(job.id))}/approve`);

      setSuccessMessage(`${job.title} approved successfully.`);
      await loadJobs();
    } catch (requestError: any) {
      console.error('Job approval failed:', requestError);
      setActionError(apiErrorMessage(requestError));
    } finally {
      setApprovingJobId(null);
    }
  };

  const publishJob = async (jobId: string) => {
    if (
      !window.confirm(
        'Publish this job opening? It will become visible on the public candidate application page.'
      )
    ) {
      return;
    }

    setPublishingJobId(jobId);
    setActionError('');
    setSuccessMessage('');

    try {
      const response = await api.post(
        `/jobs/${encodeURIComponent(jobId)}/publish`
      );

      const publishedJob = response.data?.job as JobRecord | undefined;

      setJobs((current) =>
        current.map((job) =>
          String(job.id) === jobId
            ? {
                ...job,
                ...(publishedJob || {}),
                status: publishedJob?.status || 'open',
              }
            : job
        )
      );

      toast.success('Job published successfully.');
      await loadJobs();
    } catch (requestError) {
      console.error('Failed to publish job', requestError);
      toast.error(apiErrorMessage(requestError));
    } finally {
      setPublishingJobId(null);
    }
  };

  const filteredJobs = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();

    return jobs.filter((job) => {
      const matchesQuery =
        !normalizedQuery ||
        [job.title, job.department, job.location].some((value) =>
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
        (statusFilter === 'DRAFT' && normalizedStatus === 'DRAFT');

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

        <div className="flex gap-8">
          <button
            className="btn btn-outline"
            onClick={() => void loadJobs()}
            disabled={loading}
          >
            {loading ? 'Refreshing…' : 'Refresh'}
          </button>

          <button
            className="btn btn-primary"
            onClick={() => navigate('/jobs/new')}
          >
            + Create Job
          </button>
        </div>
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
                  <th>ATS Approval</th>
                  <th>Created</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {filteredJobs.map((job) => {
                  const jobId = String(job.id);
                  const status = (job.status || 'Unknown').toUpperCase();

                  const isOpen = OPEN_STATUSES.includes(status);
                  const statusClass = isOpen
                    ? 'badge-green'
                    : status === 'DRAFT'
                      ? 'badge-amber'
                      : 'badge-gray';

                  const isApproving = approvingJobId === jobId;
                  const isPublishing = publishingJobId === jobId;

                  return (
                    <tr key={jobId}>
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
                        <span
                          className={`badge ${
                            job.ats_config_approved
                              ? 'badge-green'
                              : 'badge-amber'
                          }`}
                        >
                          {job.ats_config_approved
                            ? 'HR approved'
                            : 'Not approved'}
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
                                `/ats-config?jobId=${encodeURIComponent(jobId)}`
                              )
                            }
                          >
                            Configure ATS
                          </button>

                          {status === 'DRAFT' && (
                            <>
                              <button
                                className="btn btn-primary btn-sm"
                                disabled={approvingJobId !== null}
                                onClick={() => void handleApproveJob(job)}
                              >
                                {isApproving ? 'Approving…' : 'Approve'}
                              </button>

                              <button
                                className="btn btn-primary btn-sm"
                                onClick={() => void publishJob(jobId)}
                                disabled={
                                  publishingJobId !== null ||
                                  !job.ats_config_approved
                                }
                                title={
                                  job.ats_config_approved
                                    ? 'Publish this HR-approved job'
                                    : 'Save and approve ATS configuration first'
                                }
                              >
                                {isPublishing ? 'Publishing…' : 'Publish Job'}
                              </button>
                            </>
                          )}

                          <button
                            className="btn btn-ghost btn-sm"
                            onClick={() => navigate('/candidates')}
                          >
                            View candidates →
                          </button>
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
