import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import toast from 'react-hot-toast';
import { api } from '../../lib/api';

type ATSCategory = {
  evidence_status?: string;
  explanation?: string;
};
type ATSResult = {
  total_score: number | null;
  screening_status?: string;
  coverage_weight_pct?: number;
  matched_skills?: string[];
  missing_skills?: string[];
  explanation?: string;
  breakdown?: Record<string, ATSCategory>;
};

type CandidateApplication = {
  id: number;
  application_id: number;
  job_id: number;
  job_title: string;
  job_code?: string | null;
  full_name: string;
  email: string;
  phone?: string | null;
  location?: string | null;
  status: string;
  processing_status: string;
  created_at: string;
  ats_score: ATSResult | null;
};

type JobOption = { id: number; title: string; status?: string };

const STATUS_OPTIONS = ['APPLIED', 'SHORTLISTED', 'HOLD', 'REJECTED', 'SELECTED', 'INVITED'];
const SCREENING_OPTIONS = ['STRONG_MATCH', 'REVIEW_REQUIRED', 'BELOW_THRESHOLD', 'PENDING_EVIDENCE', 'MANUAL_REVIEW'];
const PROCESSING_OPTIONS = ['PENDING', 'PROCESSING', 'COMPLETED', 'PENDING_EVIDENCE', 'MANUAL_REVIEW', 'FAILED'];

function scoreLabel(result: ATSResult | null | undefined, processingStatus: string) {
  if (result?.screening_status === 'MANUAL_REVIEW') return 'Manual Review';
  if (result && result.total_score != null) return result.total_score.toFixed(1) + '/100';
  if (processingStatus === 'FAILED') return 'Failed';
  if (processingStatus === 'PROCESSING') return 'Processing';
  if (processingStatus === 'PENDING_EVIDENCE') return 'Pending Evidence';
  return 'Not scored';
}

function screeningHint(result: ATSResult | null | undefined, processingStatus: string) {
  const status = result?.screening_status;
  if (status === 'STRONG_MATCH') return 'Meets the configured strong-match threshold. HR review is still required.';
  if (status === 'REVIEW_REQUIRED') return 'Scored in the review band: at or above the minimum threshold, but below the strong-match threshold.';
  if (status === 'BELOW_THRESHOLD') return 'Below the configured minimum score. This is not an automatic rejection; HR makes the decision.';
  if (status === 'PENDING_EVIDENCE') return result?.explanation || 'The required evidence coverage was not reached, so no score was published.';
  if (status === 'MANUAL_REVIEW') {
    const reasons = Object.values(result?.breakdown || {})
      .filter((item) => ['INVALID_EVIDENCE', 'MANUAL_REVIEW'].includes((item.evidence_status || '').toUpperCase()))
      .map((item) => item.explanation)
      .filter(Boolean);
    return reasons.length ? reasons.join(' ') : (result?.explanation || 'Evidence needs manual verification before a score can be published.');
  }
  if (processingStatus === 'PROCESSING') return 'Resume extraction and ATS evaluation are running.';
  if (processingStatus === 'FAILED') return 'Screening failed. Open candidate details and check the Processing History for the failure stage.';
  if (processingStatus === 'PENDING') return 'Resume uploaded; waiting for the screening worker to start.';
  if (processingStatus === 'COMPLETED') return 'Processing is marked complete, but no ATS result is attached. Check the processing history.';
  return 'No ATS screening result is available yet.';
}

function statusLabel(value: string) {
  return value.replaceAll('_', ' ').toLowerCase().replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export default function CandidatesList() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [rows, setRows] = useState<CandidateApplication[]>([]);
  const [jobs, setJobs] = useState<JobOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [bulkSaving, setBulkSaving] = useState(false);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [jobId, setJobId] = useState(() => searchParams.get('jobId') || '');
  const [applicationStatus, setApplicationStatus] = useState('');
  const [screeningStatus, setScreeningStatus] = useState('');
  const [processingStatus, setProcessingStatus] = useState('');
  const [sortBy, setSortBy] = useState<'created_at' | 'name' | 'score'>('created_at');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [total, setTotal] = useState(0);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [bulkDecision, setBulkDecision] = useState('SHORTLISTED');

  const loadJobs = useCallback(async () => {
    try {
      const response = await api.get('/jobs/');
      setJobs(response.data?.jobs || []);
    } catch (requestError) {
      console.error('Unable to load jobs for candidate filters', requestError);
    }
  }, []);

  const loadCandidates = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = await api.get('/candidates/', {
        params: {
          search: search.trim() || undefined,
          job_id: jobId || undefined,
          status: applicationStatus || undefined,
          screening_status: screeningStatus || undefined,
          processing_status: processingStatus || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: pageSize,
        },
      });
      setRows(response.data?.candidates || []);
      setTotal(Number(response.data?.total || 0));
      setSelectedIds([]);
    } catch (requestError: any) {
      console.error('Unable to load candidates', requestError);
      setRows([]);
      setTotal(0);
      setError(requestError?.response?.data?.detail || 'Candidate applications could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, [search, jobId, applicationStatus, screeningStatus, processingStatus, sortBy, sortOrder, page, pageSize]);

  useEffect(() => { void loadJobs(); }, [loadJobs]);
  useEffect(() => { void loadCandidates(); }, [loadCandidates]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const selectedOnPage = useMemo(
    () => rows.length > 0 && rows.every((row) => selectedIds.includes(row.application_id)),
    [rows, selectedIds],
  );

  const toggleSelected = (applicationId: number) => {
    setSelectedIds((previous) => previous.includes(applicationId)
      ? previous.filter((id) => id !== applicationId)
      : [...previous, applicationId]);
  };

  const toggleAllOnPage = () => {
    const visible = rows.map((row) => row.application_id);
    setSelectedIds((previous) => selectedOnPage
      ? previous.filter((id) => !visible.includes(id))
      : Array.from(new Set([...previous, ...visible])));
  };

  const exportCsv = async () => {
    setExporting(true);
    try {
      const response = await api.get('/candidates/export.csv', {
        params: {
          search: search.trim() || undefined,
          job_id: jobId || undefined,
          status: applicationStatus || undefined,
          screening_status: screeningStatus || undefined,
          processing_status: processingStatus || undefined,
        },
        responseType: 'blob',
      });
      const url = URL.createObjectURL(new Blob([response.data], { type: 'text/csv;charset=utf-8;' }));
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = 'candidate-pipeline.csv';
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (requestError) {
      console.error('Candidate export failed', requestError);
      toast.error('Candidate export failed. Check your permissions and try again.');
    } finally {
      setExporting(false);
    }
  };

  const applyBulkDecision = async () => {
    if (!selectedIds.length) return;
    setBulkSaving(true);
    try {
      await api.post('/candidates/applications/bulk-decision', {
        application_ids: selectedIds,
        decision: bulkDecision,
        reason: 'Bulk decision recorded from Candidate Management.',
      });
      toast.success(selectedIds.length + ' application(s) updated.');
      await loadCandidates();
    } catch (requestError: any) {
      console.error('Bulk candidate decision failed', requestError);
      toast.error(requestError?.response?.data?.detail || 'Bulk decision could not be saved.');
    } finally {
      setBulkSaving(false);
    }
  };

  const resetFilters = () => {
    setSearch('');
    setJobId('');
    setApplicationStatus('');
    setScreeningStatus('');
    setProcessingStatus('');
    setSortBy('created_at');
    setSortOrder('desc');
    setPage(1);
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Candidate Management</h1>
          <div className="sub">{total.toLocaleString()} application record(s) · Search, screen and review candidates by job</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" onClick={() => void exportCsv()} disabled={exporting || loading}>
            {exporting ? 'Exporting…' : 'Export CSV'}
          </button>
          <button className="btn btn-primary" onClick={() => navigate('/assessment')}>Assessment Setup</button>
        </div>
      </div>

      <div className="alert alert-amber mb-16" role="note">
        <b>How to read ATS results:</b> Review Required means a score was calculated but needs HR review. Pending Evidence means the evidence coverage rule was not met. Manual Review means one or more categories need evidence verification. Below Threshold is not an automatic rejection.
      </div>

      <div className="card card-pad mb-16">
        <div className="grid-2" style={{ gap: '12px' }}>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="candidate-search">Search candidate / job</label>
            <input
              id="candidate-search"
              className="search-input"
              placeholder="Name, email, phone, location, job title or code"
              value={search}
              onChange={(event) => { setSearch(event.target.value); setPage(1); }}
            />
          </div>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="candidate-job">Job opening</label>
            <select id="candidate-job" value={jobId} onChange={(event) => { setJobId(event.target.value); setPage(1); }}>
              <option value="">All jobs</option>
              {jobs.map((job) => <option key={job.id} value={String(job.id)}>{job.title}</option>)}
            </select>
          </div>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="application-status">Application status</label>
            <select id="application-status" value={applicationStatus} onChange={(event) => { setApplicationStatus(event.target.value); setPage(1); }}>
              <option value="">All application statuses</option>
              {STATUS_OPTIONS.map((value) => <option key={value} value={value}>{statusLabel(value)}</option>)}
            </select>
          </div>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="screening-status">ATS screening status</label>
            <select id="screening-status" value={screeningStatus} onChange={(event) => { setScreeningStatus(event.target.value); setPage(1); }}>
              <option value="">All screening statuses</option>
              {SCREENING_OPTIONS.map((value) => <option key={value} value={value}>{statusLabel(value)}</option>)}
            </select>
          </div>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="processing-status">Processing status</label>
            <select id="processing-status" value={processingStatus} onChange={(event) => { setProcessingStatus(event.target.value); setPage(1); }}>
              <option value="">All processing stages</option>
              {PROCESSING_OPTIONS.map((value) => <option key={value} value={value}>{statusLabel(value)}</option>)}
            </select>
          </div>
        </div>
        <div className="flex items-center justify-between flex-wrap gap-8 mt-12">
          <button className="btn btn-ghost btn-sm" onClick={resetFilters}>Clear filters</button>
          <div className="flex items-center gap-8">
            <label htmlFor="candidate-sort" className="text-sm">Sort by</label>
            <select id="candidate-sort" value={sortBy} onChange={(event) => { setSortBy(event.target.value as typeof sortBy); setPage(1); }}>
              <option value="created_at">Application date</option>
              <option value="name">Candidate name</option>
              <option value="score">ATS score</option>
            </select>
            <select aria-label="Sort order" value={sortOrder} onChange={(event) => { setSortOrder(event.target.value as typeof sortOrder); setPage(1); }}>
              <option value="desc">Descending</option>
              <option value="asc">Ascending</option>
            </select>
          </div>
        </div>
      </div>

      {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}

      <div className="card card-pad mb-16">
        <div className="flex items-center justify-between flex-wrap gap-8">
          <div className="text-sm"><b>{selectedIds.length}</b> application(s) selected</div>
          <div className="flex items-center gap-8 flex-wrap">
            <select aria-label="Bulk decision" value={bulkDecision} onChange={(event) => setBulkDecision(event.target.value)}>
              <option value="SHORTLISTED">Shortlist</option>
              <option value="HOLD">Put on hold</option>
              <option value="REJECTED">Reject</option>
              <option value="SELECTED">Select</option>
            </select>
            <button className="btn btn-outline btn-sm" onClick={() => void applyBulkDecision()} disabled={!selectedIds.length || bulkSaving}>
              {bulkSaving ? 'Saving…' : 'Apply to selected'}
            </button>
          </div>
        </div>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th><input aria-label="Select all applications on this page" type="checkbox" checked={selectedOnPage} onChange={toggleAllOnPage} /></th>
              <th>Candidate</th>
              <th>Job</th>
              <th>ATS Score</th>
              <th>Screening</th>
              <th>Application Status</th>
              <th>Processing</th>
              <th>Applied</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={9}>Loading candidate applications…</td></tr>
            ) : rows.length === 0 ? (
              <tr><td colSpan={9}>{error ? 'Candidate data is unavailable.' : 'No candidate applications match these filters.'}</td></tr>
            ) : rows.map((row) => {
              return (
                <tr key={row.application_id}>
                  <td>
                    <input
                      aria-label={'Select application ' + row.application_id}
                      type="checkbox"
                      checked={selectedIds.includes(row.application_id)}
                      onChange={() => toggleSelected(row.application_id)}
                    />
                  </td>
                  <td>
                    <div className="name-cell">
                      <div className="mini-avatar">{row.full_name.split(' ').map((part) => part[0]).join('').slice(0, 2).toUpperCase()}</div>
                      <div>
                        <div style={{ fontWeight: 600 }}>{row.full_name}</div>
                        <div className="text-xs text-slate">{row.email}</div>
                      </div>
                    </div>
                  </td>
                  <td>
                    <div>{row.job_title}</div>
                    <div className="text-xs text-slate">{row.job_code || 'Job ID ' + row.job_id}</div>
                  </td>
                  <td className="mono">
                    <b>{scoreLabel(row.ats_score, row.processing_status)}</b>
                    {row.ats_score?.total_score != null && <div className="text-xs text-slate mt-4">Evidence: {(row.ats_score.coverage_weight_pct ?? 0).toFixed(1)}%</div>}
                  </td>
                  <td>
                    <span className="badge badge-indigo">{statusLabel(row.ats_score?.screening_status || row.processing_status)}</span>
                    <div className="text-xs text-slate mt-4" style={{ maxWidth: 260, lineHeight: 1.4 }}>
                      {screeningHint(row.ats_score, row.processing_status)}
                    </div>
                  </td>
                  <td>{statusLabel(row.status)}</td>
                  <td>{statusLabel(row.processing_status)}</td>
                  <td>{new Date(row.created_at).toLocaleDateString('en-IN')}</td>
                  <td>
                    <button
                      className="btn btn-outline btn-sm"
                      onClick={() => navigate('/candidates/' + row.id + '?applicationId=' + row.application_id)}
                    >
                      View details
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between flex-wrap gap-8 mt-16 text-sm text-slate">
        <span>Showing {rows.length ? (page - 1) * pageSize + 1 : 0}–{Math.min(page * pageSize, total)} of {total} applications</span>
        <div className="flex items-center gap-8">
          <label htmlFor="candidate-page-size">Rows per page</label>
          <select id="candidate-page-size" value={pageSize} onChange={(event) => { setPageSize(Number(event.target.value)); setPage(1); }}>
            <option value={10}>10</option>
            <option value={25}>25</option>
            <option value={50}>50</option>
            <option value={100}>100</option>
          </select>
          <button className="btn btn-outline btn-sm" onClick={() => setPage((current) => Math.max(1, current - 1))} disabled={page <= 1 || loading}>Previous</button>
          <span>Page {page} of {totalPages}</span>
          <button className="btn btn-outline btn-sm" onClick={() => setPage((current) => Math.min(totalPages, current + 1))} disabled={page >= totalPages || loading}>Next</button>
        </div>
      </div>
    </div>
  );
}
