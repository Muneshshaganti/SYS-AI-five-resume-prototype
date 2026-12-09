import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Clock3, FileText, MapPin, Mail, Phone, ShieldAlert, UserRound } from 'lucide-react';
import toast from 'react-hot-toast';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';

type EvidenceQuote = {
  source?: string;
  text?: string;
  page?: number | null;
  section?: string | null;
};

type ExtractedExperiencePosition = {
  role_title: string;
  company?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  summary?: string;
  evidence?: EvidenceQuote[];
};

type ExtractedEducationRecord = {
  qualification: string;
  field_of_study?: string | null;
  institution?: string | null;
  graduation_year?: number | null;
  evidence?: EvidenceQuote[];
};

type CandidateEvidence = {
  skills: Array<{ name: string; evidence: EvidenceQuote[] }> | null;
  experience: {
    years: number | null;
    evidence: EvidenceQuote[];
    positions: ExtractedExperiencePosition[];
  } | null;
  education: {
    qualification: string;
    field_of_study?: string | null;
    evidence: EvidenceQuote[];
    records: ExtractedEducationRecord[];
  } | null;
  projects: Array<{ title: string; summary: string; evidence: EvidenceQuote[] }> | null;
  certifications: Array<{ name: string; evidence: EvidenceQuote[] }> | null;
  location: { location: string; evidence: EvidenceQuote[] } | null;
};

type CategoryScore = {
  score: number | null;
  weight: number;
  weighted_points: number | null;
  evidence_status: string;
  explanation: string;
  evidence: EvidenceQuote[];
};

type ATSResult = {
  id: number;
  total_score: number | null;
  screening_status: string;
  coverage_weight_pct: number;
  breakdown: Record<string, CategoryScore>;
  matched_skills: string[];
  missing_skills: string[];
  evidence: Record<string, unknown>;
  candidate_evidence?: CandidateEvidence | null;
  explanation: string;
  scoring_version: string;
  config_version: number;
  applicable_weight_pct?: number | null;
  human_review_required?: boolean;
  recommendation?: string | null;
  created_at: string;
};

type HistoryEvent = {
  id: number;
  event_type: string;
  status?: string | null;
  message: string;
  details?: Record<string, unknown>;
  created_at: string;
};

type Application = {
  id: number;
  job_id: number;
  job_title: string;
  job_code?: string | null;
  job_status?: string;
  status: string;
  processing_status: string;
  resume_file_name?: string | null;
  resume_preview_available?: boolean;
  candidate_reported_experience?: string | null;
  created_at: string;
  updated_at: string;
  ats_score: ATSResult | null;
  ats_history?: ATSResult[];
  processing_history?: HistoryEvent[];
};

type Candidate = {
  id: number;
  full_name: string;
  email: string;
  phone?: string | null;
  location?: string | null;
  created_at: string;
  applications: Application[];
  unavailable_sections?: Record<string, string>;
};

const CATEGORIES: Array<{ key: string; label: string }> = [
  { key: 'skills', label: 'Technical skills' },
  { key: 'experience', label: 'Relevant experience' },
  { key: 'education', label: 'Education' },
  { key: 'projects', label: 'Projects' },
  { key: 'certifications', label: 'Certifications' },
  { key: 'location', label: 'Location' },
];

const formatStatus = (value?: string | null) =>
  (value || 'Not available').replaceAll('_', ' ').toLowerCase().replace(/\b\w/g, (part) => part.toUpperCase());

const scoreText = (score?: number | null, status?: string | null) => {
  if (status === 'NOT_APPLICABLE') return 'Not scored';
  if (status === 'MANUAL_REVIEW' || status === 'INVALID_EVIDENCE') return 'Manual Review';
  return score === null || score === undefined ? 'Pending' : score.toFixed(1) + ' / 100';
};

function EvidenceQuotes({ quotes }: { quotes?: EvidenceQuote[] }) {
  if (!quotes?.length) return <p className="text-xs text-slate mt-4">No source excerpt recorded.</p>;
  return (
    <ul className="list-disc pl-20 mt-6 space-y-4">
      {quotes.map((quote, index) => (
        <li key={index} className="text-xs text-slate">
          <q>{quote.text}</q>
          <span> — {quote.source || 'Resume'}{quote.page ? ', page ' + quote.page : ''}{quote.section ? ', ' + quote.section : ''}</span>
        </li>
      ))}
    </ul>
  );
}

const dateText = (value?: string) =>
  value ? new Date(value).toLocaleString('en-IN') : 'Not available';

export default function CandidateDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const applicationId = searchParams.get('applicationId');
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [decisionSaving, setDecisionSaving] = useState(false);
  const [decisionReason, setDecisionReason] = useState('');
  const [resumePreviewUrl, setResumePreviewUrl] = useState('');
  const [resumePreviewLoading, setResumePreviewLoading] = useState(false);
  const { user } = useAuth();
  const canDecide = user?.role === 'HR Admin' || user?.role === 'Recruiter';

  const loadCandidate = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setLoadError('');
    try {
      const response = await api.get('/candidates/' + encodeURIComponent(id));
      const data = response.data as Candidate;
      setCandidate(data);
      if (!applicationId && data.applications?.length) {
        setSearchParams({ applicationId: String(data.applications[0].id) }, { replace: true });
      }
    } catch (error: any) {
      console.error('Failed to load candidate details', error);
      setLoadError(error?.response?.data?.detail || 'Candidate details could not be loaded.');
      setCandidate(null);
    } finally {
      setLoading(false);
    }
  }, [id, applicationId, setSearchParams]);

  useEffect(() => {
    void loadCandidate();
  }, [loadCandidate]);

  const activeApplication = useMemo(() => {
    if (!candidate?.applications?.length) return null;
    return candidate.applications.find((item) => String(item.id) === applicationId)
      || candidate.applications[0];
  }, [candidate, applicationId]);

  const selectApplication = (nextId: number) => {
    setResumePreviewUrl('');
    setSearchParams({ applicationId: String(nextId) });
  };

  const loadResumePreview = async () => {
    if (!activeApplication) return;
    setResumePreviewLoading(true);
    try {
      const response = await api.get(`/candidates/applications/${activeApplication.id}/resume-preview`);
      setResumePreviewUrl(response.data?.url || '');
      if (!response.data?.url) toast.error('The API did not return a resume preview link.');
    } catch (error: any) {
      toast.error(error?.response?.data?.detail || 'Secure resume preview is unavailable.');
    } finally {
      setResumePreviewLoading(false);
    }
  };

  const updateDecision = async (decision: 'SHORTLISTED' | 'HOLD' | 'REJECTED' | 'SELECTED') => {
    if (!activeApplication) return;
    setDecisionSaving(true);
    try {
      await api.post('/candidates/applications/' + activeApplication.id + '/decision', {
        decision,
        reason: decisionReason.trim() || null,
      });
      toast.success('Application decision updated.');
      await loadCandidate();
    } catch (error: any) {
      console.error('Failed to update application decision', error);
      toast.error(error?.response?.data?.detail || 'Could not update the application decision.');
    } finally {
      setDecisionSaving(false);
    }
  };

  if (loading) {
    return <div className="card card-pad" role="status">Loading candidate details…</div>;
  }

  if (!candidate) {
    return (
      <div className="card card-pad">
        <p className="mb-12">{loadError || 'Candidate not found.'}</p>
        <button className="btn btn-outline" onClick={() => navigate('/candidates')}>
          <ArrowLeft size={16} /> Back to candidates
        </button>
      </div>
    );
  }

  const result = activeApplication?.ats_score;
  const breakdown = result?.breakdown || {};

  return (
    <div className="w-full space-y-16">
      <div className="page-header">
        <div>
          <button className="btn btn-ghost btn-sm mb-8" onClick={() => navigate('/candidates')}>
            <ArrowLeft size={16} /> Back to candidates
          </button>
          <h1>{candidate.full_name}</h1>
          <div className="sub">Candidate profile · ID {candidate.id}</div>
        </div>
        <span className="badge badge-indigo">{activeApplication ? formatStatus(activeApplication.status) : 'No application'}</span>
      </div>

      <div className="grid-3">
        <section className="card card-pad">
          <div className="flex items-center gap-8 mb-12"><UserRound size={17} /><b>Personal information</b></div>
          <div className="text-sm flex items-center gap-8 mb-8"><Mail size={15} /> {candidate.email}</div>
          <div className="text-sm flex items-center gap-8 mb-8"><Phone size={15} /> {candidate.phone || 'Not provided'}</div>
          <div className="text-sm flex items-center gap-8 mb-8"><MapPin size={15} /> {candidate.location || 'Not provided'}</div>
          <div className="text-xs text-slate mt-12">Candidate since {dateText(candidate.created_at)}</div>
        </section>

        <section className="card card-pad">
          <div className="flex items-center gap-8 mb-12"><FileText size={17} /><b>Resume</b></div>
          {activeApplication?.resume_file_name ? (
            <p className="text-sm mb-8">{activeApplication.resume_file_name}</p>
          ) : (
            <p className="text-sm text-slate mb-8">No resume file is attached to this application.</p>
          )}
          <span className="badge badge-gray">Preview: {activeApplication?.resume_preview_available ? 'Available' : 'Not available'}</span>
          {activeApplication?.resume_preview_available && (
            <div className="mt-8">
              {resumePreviewUrl ? (
                <a className="btn btn-outline btn-sm" href={resumePreviewUrl} target="_blank" rel="noreferrer">Open secure preview</a>
              ) : (
                <button className="btn btn-outline btn-sm" onClick={() => void loadResumePreview()} disabled={resumePreviewLoading}>
                  {resumePreviewLoading ? 'Preparing preview…' : 'Prepare secure preview'}
                </button>
              )}
            </div>
          )}
          <p className="text-xs text-slate mt-8">{candidate.unavailable_sections?.resume_preview || 'The preview link is time-limited and requires an HR role.'}</p>
        </section>

        <section className="card card-pad">
          <div className="flex items-center gap-8 mb-12"><Clock3 size={17} /><b>Application overview</b></div>
          <div className="text-sm mb-8">Applications: <b>{candidate.applications.length}</b></div>
          <div className="text-sm mb-8">Job: <b>{activeApplication?.job_title || 'Not selected'}</b></div>
          <div className="text-sm mb-8">Processing: <b>{formatStatus(activeApplication?.processing_status)}</b></div>
          <div className="text-sm mb-8">Reported experience: <b>{activeApplication?.candidate_reported_experience || 'Not provided'}</b></div>
          <div className="text-sm">Applied: <b>{dateText(activeApplication?.created_at)}</b></div>
        </section>
      </div>

      {candidate.applications.length > 1 && (
        <section className="card card-pad">
          <div className="section-title">Applications by job</div>
          <div className="flex flex-wrap gap-8">
            {candidate.applications.map((application) => (
              <button
                key={application.id}
                className={String(application.id) === String(activeApplication?.id) ? 'btn btn-primary btn-sm' : 'btn btn-outline btn-sm'}
                onClick={() => selectApplication(application.id)}
              >
                {application.job_title} · #{application.id}
              </button>
            ))}
          </div>
        </section>
      )}

      <section className="card card-pad">
        <div className="flex justify-between items-center flex-wrap gap-8 mb-16">
          <div>
            <div className="section-title">ATS screening result</div>
            <div className="text-xs text-slate">Scoring is calculated by backend Python logic from validated resume evidence.</div>
          </div>
          <div className="text-right">
            <div className="text-2xl font-bold mono">{scoreText(result?.total_score, result?.screening_status)}</div>
            <span className="badge badge-indigo">{formatStatus(result?.screening_status || 'PENDING')}</span>
          </div>
        </div>

        {!result ? (
          <div className="alert alert-amber" role="status">ATS screening result is pending. No score has been recorded for this application.</div>
        ) : (
          <>
            <div className="grid-3 mb-16">
              <div className="card card-pad"><div className="text-xs text-slate">Evidence coverage</div><div className="text-xl font-bold mono">{result.coverage_weight_pct.toFixed(1)}%</div></div>
              <div className="card card-pad"><div className="text-xs text-slate">Scoring version</div><div className="text-sm font-semibold">{result.scoring_version}</div></div>
              <div className="card card-pad"><div className="text-xs text-slate">Configuration version</div><div className="text-sm font-semibold">{result.config_version}</div></div>
              {result.applicable_weight_pct != null && <div className="card card-pad"><div className="text-xs text-slate">Applicable weight</div><div className="text-sm font-semibold">{result.applicable_weight_pct.toFixed(1)}%</div></div>}
            </div>

            {result.candidate_evidence && (
              <section className="card card-pad mb-16">
                <div className="section-title">Gemini-extracted resume profile</div>
                <p className="text-xs text-slate mb-12">
                  Structured information extracted from the resume. Each available item includes source excerpts for HR verification. Categories with 0% scoring weight are still extracted and displayed.
                </p>
                <div className="grid-2 gap-12">
                  <div className="border rounded-lg p-12">
                    <b>Technical skills</b>
                    {result.candidate_evidence.skills === null ? (
                      <p className="text-sm text-slate mt-6">Skills could not be extracted from this resume.</p>
                    ) : result.candidate_evidence.skills.length ? (
                      <ul className="mt-6 space-y-8">
                        {result.candidate_evidence.skills.map((item, index) => (
                          <li key={index}>
                            <span className="badge badge-gray">{item.name}</span>
                            <EvidenceQuotes quotes={item.evidence} />
                          </li>
                        ))}
                      </ul>
                    ) : <p className="text-sm text-slate mt-6">No technical skills were found.</p>}
                  </div>

                  <div className="border rounded-lg p-12">
                    <b>Relevant experience</b>
                    {!result.candidate_evidence.experience ? (
                      <p className="text-sm text-slate mt-6">Experience details could not be extracted.</p>
                    ) : (
                      <>
                        <p className="text-sm mt-6">
                          Total experience stated: <b>{result.candidate_evidence.experience.years == null ? 'Not explicitly stated' : result.candidate_evidence.experience.years + ' years'}</b>
                        </p>
                        <EvidenceQuotes quotes={result.candidate_evidence.experience.evidence} />
                        {result.candidate_evidence.experience.positions?.length ? (
                          <div className="mt-10 space-y-8">
                            {result.candidate_evidence.(experience.positions || []).map((position, index) => (
                              <div key={index} className="border-t pt-8">
                                <b className="text-sm">{position.role_title}</b>
                                {position.company && <span className="text-sm"> · {position.company}</span>}
                                <p className="text-xs text-slate mt-4">
                                  {[position.start_date, position.end_date].filter(Boolean).join(' – ') || 'Dates not stated'}
                                </p>
                                {position.summary && <p className="text-sm mt-4">{position.summary}</p>}
                                <EvidenceQuotes quotes={position.evidence} />
                              </div>
                            ))}
                          </div>
                        ) : <p className="text-xs text-slate mt-6">No individual employment entries were identified.</p>}
                      </>
                    )}
                  </div>

                  <div className="border rounded-lg p-12">
                    <b>Education</b>
                    {!result.candidate_evidence.education ? (
                      <p className="text-sm text-slate mt-6">Education details could not be extracted.</p>
                    ) : (
                      <>
                        <p className="text-sm mt-6">
                          {result.candidate_evidence.education.qualification}
                          {result.candidate_evidence.education.field_of_study ? ' · ' + result.candidate_evidence.education.field_of_study : ''}
                        </p>
                        <EvidenceQuotes quotes={result.candidate_evidence.education.evidence} />
                        {result.candidate_evidence.education.records?.length ? (
                          <div className="mt-10 space-y-8">
                            {result.candidate_evidence.(education.records || []).map((record, index) => (
                              <div key={index} className="border-t pt-8">
                                <b className="text-sm">{record.qualification}</b>
                                {record.field_of_study && <span className="text-sm"> · {record.field_of_study}</span>}
                                <p className="text-xs text-slate mt-4">
                                  {[record.institution, record.graduation_year].filter(Boolean).join(' · ') || 'Institution/year not stated'}
                                </p>
                                <EvidenceQuotes quotes={record.evidence} />
                              </div>
                            ))}
                          </div>
                        ) : <p className="text-xs text-slate mt-6">No additional education records were identified.</p>}
                      </>
                    )}
                  </div>

                  <div className="border rounded-lg p-12">
                    <b>Projects</b>
                    {result.candidate_evidence.projects === null ? (
                      <p className="text-sm text-slate mt-6">Project details could not be extracted.</p>
                    ) : result.candidate_evidence.projects.length ? (
                      <div className="mt-6 space-y-8">
                        {result.candidate_evidence.projects.map((project, index) => (
                          <div key={index}>
                            <b className="text-sm">{project.title}</b>
                            {project.summary && <p className="text-sm mt-4">{project.summary}</p>}
                            <EvidenceQuotes quotes={project.evidence} />
                          </div>
                        ))}
                      </div>
                    ) : <p className="text-sm text-slate mt-6">No projects were found.</p>}
                  </div>

                  <div className="border rounded-lg p-12">
                    <b>Certifications</b>
                    {result.candidate_evidence.certifications === null ? (
                      <p className="text-sm text-slate mt-6">Certification details could not be extracted.</p>
                    ) : result.candidate_evidence.certifications.length ? (
                      <ul className="mt-6 space-y-8">
                        {result.candidate_evidence.certifications.map((item, index) => (
                          <li key={index}>
                            <b className="text-sm">{item.name}</b>
                            <EvidenceQuotes quotes={item.evidence} />
                          </li>
                        ))}
                      </ul>
                    ) : <p className="text-sm text-slate mt-6">No earned certifications were found.</p>}
                  </div>

                  <div className="border rounded-lg p-12">
                    <b>Location</b>
                    {result.candidate_evidence.location ? (
                      <>
                        <p className="text-sm mt-6">{result.candidate_evidence.location.location}</p>
                        <EvidenceQuotes quotes={result.candidate_evidence.location.evidence} />
                      </>
                    ) : <p className="text-sm text-slate mt-6">No explicit candidate location was extracted.</p>}
                  </div>
                </div>
              </section>
            )}

            <div className="space-y-12">
              {CATEGORIES.map(({ key, label }) => {
                const category = breakdown[key];
                return (
                  <div key={key} className="border rounded-lg p-12">
                    <div className="flex justify-between items-center gap-8 mb-8">
                      <b>{label}</b>
                      <span className="mono font-semibold">{scoreText(category?.score, category?.evidence_status)}{category ? ' · Weight ' + category.weight + '%' : ''}</span>
                    </div>
                    <div className="w-full h-2 rounded bg-slate-100 overflow-hidden mb-8">
                      <div className="h-full bg-indigo-500" style={{ width: category?.score == null ? '0%' : Math.max(0, Math.min(100, category.score)) + '%' }} />
                    </div>
                    <p className="text-sm text-slate mb-8">{category?.explanation || 'Category result has not been recorded.'}</p>
                    <div className="flex flex-wrap gap-8 text-xs text-slate mb-8">
                      <span>Evidence status: {formatStatus(category?.evidence_status)}</span>
                      {category?.weighted_points != null && <span>Weighted points: {category.weighted_points.toFixed(2)}</span>}
                    </div>
                    {category?.evidence?.length ? (
                      <details>
                        <summary className="cursor-pointer text-sm">View supporting evidence ({category.evidence.length})</summary>
                        <ul className="list-disc pl-20 mt-8 space-y-6">
                          {category.evidence.map((quote, index) => (
                            <li key={index} className="text-sm">
                              <q>{quote.text}</q>
                              <span className="text-xs text-slate"> — {quote.source || 'Resume'}{quote.page ? ', page ' + quote.page : ''}{quote.section ? ', ' + quote.section : ''}</span>
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : <p className="text-xs text-slate">No supporting excerpt recorded.</p>}
                  </div>
                );
              })}
            </div>

            <div className="grid-2 mt-16">
              <div>
                <h3 className="font-semibold text-sm text-emerald-700 mb-8">Matched skills</h3>
                {result.matched_skills?.length ? <div className="flex flex-wrap gap-6">{result.matched_skills.map((skill) => <span key={skill} className="badge badge-green">{skill}</span>)}</div> : <p className="text-sm text-slate">None recorded</p>}
              </div>
              <div>
                <h3 className="font-semibold text-sm text-amber-700 mb-8">Missing skills</h3>
                {result.missing_skills?.length ? <div className="flex flex-wrap gap-6">{result.missing_skills.map((skill) => <span key={skill} className="badge badge-amber">{skill}</span>)}</div> : <p className="text-sm text-slate">None recorded</p>}
              </div>
            </div>
            <p className="text-sm mt-16">{result.explanation}</p>
            {result.recommendation && <p className="text-sm mt-8">Recommendation: <b>{result.recommendation}</b></p>}
            <p className="text-xs text-slate mt-8">ATS output supports HR review. It does not make an automatic hiring decision.</p>
          </>
        )}
      </section>

      {canDecide && <section className="card card-pad">
        <div className="section-title">HR decision</div>
        <div className="field">
          <label htmlFor="decision-reason">Decision notes (optional)</label>
          <textarea id="decision-reason" rows={2} value={decisionReason} onChange={(event) => setDecisionReason(event.target.value)} placeholder="Record the reason for this decision" />
        </div>
        <div className="flex flex-wrap gap-8">
          <button className="btn btn-outline" disabled={!activeApplication || decisionSaving} onClick={() => void updateDecision('SHORTLISTED')}>Shortlist</button>
          <button className="btn btn-outline" disabled={!activeApplication || decisionSaving} onClick={() => void updateDecision('HOLD')}>Hold</button>
          <button className="btn btn-outline" disabled={!activeApplication || decisionSaving} onClick={() => void updateDecision('REJECTED')}>Reject</button>
          <button className="btn btn-primary" disabled={!activeApplication || decisionSaving} onClick={() => void updateDecision('SELECTED')}>{decisionSaving ? 'Saving…' : 'Select candidate'}</button>
        </div>
      </section>}

      <section className="card card-pad">
        <div className="section-title">Processing and HR history</div>
        {activeApplication?.processing_history?.length ? (
          <div className="space-y-12">
            {activeApplication.processing_history.map((event) => (
              <div key={event.id} className="border-l-2 pl-12">
                <div className="flex flex-wrap justify-between gap-8">
                  <b className="text-sm">{formatStatus(event.event_type)}</b>
                  <span className="text-xs text-slate">{dateText(event.created_at)}</span>
                </div>
                <p className="text-sm mt-4">{event.message}</p>
                {event.status && <span className="badge badge-gray mt-6">{formatStatus(event.status)}</span>}
              </div>
            ))}
          </div>
        ) : <p className="text-sm text-slate">No processing or HR history has been recorded yet.</p>}

        {activeApplication?.ats_history?.length ? (
          <div className="mt-16">
            <h3 className="font-semibold text-sm mb-8">Previous ATS evaluations</h3>
            {activeApplication.ats_history.map((item) => (
              <div key={item.id} className="flex justify-between items-center py-6 border-b">
                <span className="text-sm">{dateText(item.created_at)} · {formatStatus(item.screening_status)}</span>
                <b className="mono text-sm">{scoreText(item.total_score, item.screening_status)}</b>
              </div>
            ))}
          </div>
        ) : null}
      </section>

      <section className="card card-pad">
        <div className="flex items-center gap-8 mb-12"><ShieldAlert size={17} /><b>Assessments, interviews and proctoring</b></div>
        <p className="text-sm text-slate mb-8">{candidate.unavailable_sections?.assessment || 'Assessment information is not connected.'}</p>
        <p className="text-sm text-slate mb-8">{candidate.unavailable_sections?.interviews || 'Interview information is not connected.'}</p>
        <p className="text-sm text-slate">{candidate.unavailable_sections?.proctoring || 'Proctoring review information is not connected.'}</p>
      </section>
    </div>
  );
}
