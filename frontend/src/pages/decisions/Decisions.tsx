import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import './Decisions.css';
import { api } from '../../lib/api';

type ATSResult = {
  total_score?: number | null;
  screening_status?: string | null;
  coverage_weight_pct?: number | null;
  explanation?: string | null;
  recommendation?: string | null;
};

type ApplicationRow = {
  id: number;
  application_id: number;
  job_id: number;
  job_title: string;
  job_code?: string | null;
  full_name: string;
  email: string;
  status: string;
  processing_status: string;
  created_at: string;
  ats_score: ATSResult | null;
};

type Decision = 'SHORTLISTED' | 'HOLD' | 'REJECTED' | 'SELECTED';

const PAGE_SIZE = 25;

function statusLabel(value?: string | null) {
  return (value || 'UNKNOWN').replaceAll('_', ' ').toLowerCase()
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function scoreValue(result: ATSResult | null | undefined): string {
  const value = result?.total_score;
  return value == null || !Number.isFinite(Number(value))
    ? '—'
    : Number(value).toFixed(1) + '/100';
}

function screeningTone(status?: string | null): string {
  switch ((status || '').toUpperCase()) {
    case 'STRONG_MATCH': return 'badge badge-green';
    case 'REVIEW_REQUIRED': return 'badge badge-amber';
    case 'BELOW_THRESHOLD': return 'badge badge-red';
    case 'PENDING_EVIDENCE':
    case 'MANUAL_REVIEW': return 'badge badge-amber';
    default: return 'badge badge-gray';
  }
}

function processingTone(status?: string | null): string {
  switch ((status || '').toUpperCase()) {
    case 'COMPLETED': return 'badge badge-green';
    case 'PROCESSING': return 'badge badge-blue';
    case 'FAILED': return 'badge badge-red';
    default: return 'badge badge-gray';
  }
}

function decisionTone(status?: string | null): string {
  switch ((status || '').toUpperCase()) {
    case 'SELECTED': return 'badge badge-green';
    case 'REJECTED': return 'badge badge-red';
    case 'HOLD': return 'badge badge-amber';
    case 'SHORTLISTED': return 'badge badge-blue';
    default: return 'badge badge-gray';
  }
}

export default function Decisions() {
  const [rows, setRows] = useState<ApplicationRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [savingIds, setSavingIds] = useState<number[]>([]);
  const [reasons, setReasons] = useState<Record<number, string>>({});
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);

  const loadApplications = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = await api.get('/candidates/', {
        params: {
          search: search.trim() || undefined,
          status: statusFilter || undefined,
          page,
          page_size: PAGE_SIZE,
          sort_by: 'created_at',
          sort_order: 'desc',
        },
      });
      setRows(response.data?.candidates || []);
      setTotal(Number(response.data?.total || 0));
    } catch (requestError: any) {
      console.error('Failed to load HR decision applications', requestError);
      setError(requestError?.response?.data?.detail || 'Application decision records could not be loaded.');
      setRows([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter]);

  useEffect(() => { void loadApplications(); }, [loadApplications]);

  const saveDecision = async (row: ApplicationRow, decision: Decision) => {
    const reason = (reasons[row.application_id] || '').trim();
    if (reason.length < 3) {
      toast.error('Enter an evidence-based HR reason (at least 3 characters).');
      return;
    }

    setSavingIds((current) => [...current, row.application_id]);
    try {
      await api.post('/candidates/applications/' + encodeURIComponent(row.application_id) + '/decision', {
        decision,
        reason,
      });
      setRows((current) => current.map((item) =>
        item.application_id === row.application_id ? { ...item, status: decision } : item,
      ));
      setReasons((current) => ({ ...current, [row.application_id]: '' }));
      toast.success(statusLabel(decision) + ' decision saved for application #' + row.application_id + '.');
    } catch (requestError: any) {
      console.error('Failed to save HR application decision', requestError);
      toast.error(requestError?.response?.data?.detail || 'Decision was not saved. Please retry.');
    } finally {
      setSavingIds((current) => current.filter((id) => id !== row.application_id));
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Final HR Decisions</h1>
          <div className="sub">Review each application separately and record a traceable HR decision.</div>
        </div>
        <button className="btn btn-outline" type="button" onClick={() => void loadApplications()} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      <div className="alert alert-amber mb-16" role="note">
        <b>HR owns the final decision.</b> ATS results are decision support only. Review the resume evidence and job requirements before recording a decision. A decision is recorded against the application, not the candidate profile.
      </div>

      <section className="card card-pad mb-16">
        <div className="grid-2" style={{ gap: 12 }}>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="decision-search">Search applications</label>
            <input
              id="decision-search"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter') {
                  setPage(1);
                  setSearch(searchInput.trim());
                }
              }}
              placeholder="Candidate, email, job title or job code"
            />
          </div>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="decision-status">Application status</label>
            <select id="decision-status" value={statusFilter} onChange={(event) => {
              setStatusFilter(event.target.value);
              setPage(1);
            }}>
              <option value="">All statuses</option>
              <option value="APPLIED">Applied</option>
              <option value="SHORTLISTED">Shortlisted</option>
              <option value="HOLD">Hold</option>
              <option value="SELECTED">Selected</option>
              <option value="REJECTED">Rejected</option>
            </select>
          </div>
        </div>
        <div className="flex justify-between items-center gap-8 flex-wrap mt-12">
          <button className="btn btn-outline btn-sm" type="button" onClick={() => {
            setSearchInput('');
            setSearch('');
            setStatusFilter('');
            setPage(1);
          }}>Clear filters</button>
          <button className="btn btn-primary btn-sm" type="button" onClick={() => {
            setSearch(searchInput.trim());
            setPage(1);
          }}>Apply search</button>
        </div>
      </section>

      {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}

      <section className="card card-pad">
        <div className="flex justify-between items-center gap-8 flex-wrap mb-12">
          <div className="section-title">Application decision queue</div>
          <span className="text-xs text-slate">{total.toLocaleString('en-IN')} application(s)</span>
        </div>

        {loading ? (
          <div className="text-sm text-slate p-16" role="status">Loading application records…</div>
        ) : rows.length === 0 ? (
          <div className="text-sm text-slate p-16">
            {error ? 'Application data is unavailable.' : 'No applications match these filters.'}
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Candidate / application</th>
                  <th>Job</th>
                  <th>ATS result</th>
                  <th>Worker state</th>
                  <th>Application status</th>
                  <th>HR decision</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const finalized = ['SELECTED', 'REJECTED'].includes((row.status || '').toUpperCase());
                  const saving = savingIds.includes(row.application_id);
                  return (
                    <tr key={row.application_id}>
                      <td>
                        <b>{row.full_name}</b>
                        <div className="text-xs text-slate">{row.email}</div>
                        <div className="text-xs text-slate">Application #{row.application_id}</div>
                        <Link
                          className="text-xs underline"
                          to={'/candidates/' + row.id + '?applicationId=' + row.application_id}
                        >Review candidate evidence</Link>
                      </td>
                      <td>
                        <b>{row.job_title}</b>
                        <div className="text-xs text-slate">{row.job_code || 'Job #' + row.job_id}</div>
                      </td>
                      <td>
                        <b className="mono">{scoreValue(row.ats_score)}</b>
                        <div className="mt-4">
                          <span className={screeningTone(row.ats_score?.screening_status)}>
                            {statusLabel(row.ats_score?.screening_status || 'NOT_SCORED')}
                          </span>
                        </div>
                        <div className="text-xs text-slate mt-4">
                          {row.ats_score?.coverage_weight_pct == null
                            ? 'Evidence coverage unavailable'
                            : 'Evidence ' + Number(row.ats_score.coverage_weight_pct).toFixed(1) + '%'}
                        </div>
                      </td>
                      <td>
                        <span className={processingTone(row.processing_status)}>{statusLabel(row.processing_status)}</span>
                      </td>
                      <td><span className={decisionTone(row.status)}>{statusLabel(row.status)}</span></td>
                      <td>
                        {finalized ? (
                          <span className="text-xs text-slate">Decision recorded</span>
                        ) : (
                          <details className="decision-action">
                            <summary className="btn btn-outline btn-sm">Record decision</summary>
                            <div className="decision-action__panel mt-8">
                              <label htmlFor={'decision-reason-' + row.application_id}>HR reason</label>
                              <textarea
                                id={'decision-reason-' + row.application_id}
                                rows={3}
                                maxLength={1000}
                                value={reasons[row.application_id] || ''}
                                onChange={(event) => setReasons((current) => ({
                                  ...current,
                                  [row.application_id]: event.target.value,
                                }))}
                                placeholder="Record the evidence-based reason for this decision…"
                                disabled={saving}
                              />
                              <div className="flex gap-6 flex-wrap mt-8">
                                <button className="btn btn-outline btn-sm" type="button" disabled={saving} onClick={() => void saveDecision(row, 'SHORTLISTED')}>Shortlist</button>
                                <button className="btn btn-amber btn-sm" type="button" disabled={saving} onClick={() => void saveDecision(row, 'HOLD')}>Hold</button>
                                <button className="btn btn-green btn-sm" type="button" disabled={saving} onClick={() => void saveDecision(row, 'SELECTED')}>Select</button>
                                <button className="btn btn-danger-o btn-sm" type="button" disabled={saving} onClick={() => void saveDecision(row, 'REJECTED')}>Reject</button>
                              </div>
                              {saving && <div className="text-xs text-slate mt-6" role="status">Saving decision…</div>}
                            </div>
                          </details>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="flex justify-between items-center flex-wrap gap-8 mt-16 text-sm text-slate">
        <span>Showing {rows.length ? (page - 1) * PAGE_SIZE + 1 : 0}–{Math.min(page * PAGE_SIZE, total)} of {total} applications</span>
        <div className="flex items-center gap-8">
          <button className="btn btn-outline btn-sm" type="button" onClick={() => setPage((current) => Math.max(1, current - 1))} disabled={page <= 1 || loading}>Previous</button>
          <span>Page {page} of {totalPages}</span>
          <button className="btn btn-outline btn-sm" type="button" onClick={() => setPage((current) => Math.min(totalPages, current + 1))} disabled={page >= totalPages || loading}>Next</button>
        </div>
      </div>
    </div>
  );
}
