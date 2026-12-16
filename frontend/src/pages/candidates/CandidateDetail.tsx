import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  Activity,
  ArrowLeft,
  Award,
  BriefcaseBusiness,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  CircleAlert,
  ClipboardCheck,
  Clock3,
  FileText,
  GraduationCap,
  History,
  MapPin,
  Mail,
  Phone,
  ShieldAlert,
  Sparkles,
  UserRound,
  XCircle,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import './CandidateDetail.css';

type EvidenceQuote = {
  source?: string;
  text?: string;
  page?: number | null;
  section?: string | null;
};

type ExtractedExperiencePosition = {
  role_title: string;
  experience_type?: string;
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
  relevance_assessments?: Array<{
    category: 'skills' | 'projects' | 'experience';
    requirement: string;
    match_level: 'MATCH' | 'PARTIAL' | 'NO_MATCH' | 'INSUFFICIENT_EVIDENCE';
    subject?: string | null;
    reason: string;
    evidence: EvidenceQuote[];
  }>;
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
  work_preferences?: {
    current_location?: string | null;
    willing_to_relocate?: boolean | null;
    preferred_locations?: string[];
  } | null;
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

type TabKey = 'overview' | 'screening' | 'resume' | 'history' | 'assessments';
type Decision = 'SHORTLISTED' | 'HOLD' | 'REJECTED' | 'SELECTED';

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

const formatScore = (score?: number | null) =>
  score === null || score === undefined ? 'Not scored' : `${score.toFixed(1)} / 100`;

const dateText = (value?: string) =>
  value ? new Date(value).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : 'Not available';

const initialsFor = (value: string) => value.split(' ').filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase();

const statusTone = (value?: string | null) => {
  const normalized = (value || '').toUpperCase();
  if (['STRONG_MATCH', 'COMPLETED', 'SHORTLISTED', 'SELECTED', 'APPLIED', 'SCORED'].includes(normalized)) return 'success';
  if (['BELOW_THRESHOLD', 'REJECTED', 'FAILED', 'INVALID_EVIDENCE'].includes(normalized)) return 'danger';
  if (['PENDING', 'PENDING_EVIDENCE', 'PROCESSING', 'HOLD', 'REVIEW_REQUIRED', 'MANUAL_REVIEW'].includes(normalized)) return 'warning';
  return 'neutral';
};

function StatusPill({ value }: { value?: string | null }) {
  return <span className={`cp-pill cp-pill--${statusTone(value)}`}>{formatStatus(value)}</span>;
}

function EvidenceQuotes({ quotes }: { quotes?: EvidenceQuote[] | null }) {
  if (!quotes?.length) return <p className="cp-muted cp-small">No source excerpt was recorded.</p>;
  return (
    <ul className="cp-evidence-list">
      {quotes.map((quote, index) => (
        <li key={`${quote.source || 'resume'}-${quote.page || 0}-${index}`}>
          <q>{quote.text}</q>
          <span className="cp-evidence-source">
            {quote.source || 'Resume'}{quote.page ? ` · Page ${quote.page}` : ''}{quote.section ? ` · ${quote.section}` : ''}
          </span>
        </li>
      ))}
    </ul>
  );
}

function SectionHeading({ icon, title, description, action }: {
  icon: React.ReactNode;
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="cp-section-heading">
      <div className="cp-section-heading__title">
        <span className="cp-section-icon">{icon}</span>
        <div>
          <h2>{title}</h2>
          {description && <p>{description}</p>}
        </div>
      </div>
      {action}
    </div>
  );
}

function Metric({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="cp-metric">
      <span>{label}</span>
      <strong>{value}</strong>
      {hint && <small>{hint}</small>}
    </div>
  );
}

function EvidenceCategory({ title, count, children, emptyText }: {
  title: string;
  count?: number;
  children: React.ReactNode;
  emptyText?: string;
}) {
  return (
    <details className="cp-evidence-card">
      <summary>
        <span className="cp-evidence-card__name">{title}</span>
        <span className="cp-evidence-card__meta">{count === undefined ? 'Review' : `${count} item${count === 1 ? '' : 's'}`}</span>
        <ChevronDown size={16} aria-hidden="true" />
      </summary>
      <div className="cp-evidence-card__body">
        {children || <p className="cp-muted cp-small">{emptyText || 'No information was extracted.'}</p>}
      </div>
    </details>
  );
}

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
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const { user } = useAuth();
  const canDecide = user?.role === 'HR Admin' || user?.role === 'Recruiter';

  const loadCandidate = useCallback(async (options?: { silent?: boolean }) => {
    if (!id) return;
    const silent = options?.silent === true;
    if (!silent) {
      setLoading(true);
      setLoadError('');
    }
    try {
      const response = await api.get('/candidates/' + encodeURIComponent(id));
      const data = response.data as Candidate;
      setCandidate(data);
      if (!applicationId && data.applications?.length) {
        setSearchParams({ applicationId: String(data.applications[0].id) }, { replace: true });
      }
    } catch (error: any) {
      console.error('Failed to load candidate details', error);
      if (!silent) {
        setLoadError(error?.response?.data?.detail || 'Candidate details could not be loaded.');
        setCandidate(null);
      }
    } finally {
      if (!silent) setLoading(false);
    }
  }, [id, applicationId, setSearchParams]);

  useEffect(() => {
    void loadCandidate();
  }, [loadCandidate]);

  const activeApplication = useMemo(() => {
    if (!candidate?.applications?.length) return null;
    return candidate.applications.find((item) => String(item.id) === applicationId) || candidate.applications[0];
  }, [candidate, applicationId]);

  // Refresh only while the screening pipeline is pending or in flight.
  // Silent refreshes keep the candidate profile visible instead of flashing
  // the full-page loading state every few seconds.
  const activeApplicationId = activeApplication?.id;
  const activeProcessingStatus = (activeApplication?.processing_status || '').toUpperCase();

  useEffect(() => {
    if (!activeApplicationId || !['PENDING', 'PROCESSING'].includes(activeProcessingStatus)) {
      return undefined;
    }
    const timer = window.setInterval(() => {
      void loadCandidate({ silent: true });
    }, 5000);
    return () => window.clearInterval(timer);
  }, [activeApplicationId, activeProcessingStatus, loadCandidate]);

  const result = activeApplication?.ats_score || null;
  const breakdown = result?.breakdown || {};
  const evidence = result?.candidate_evidence || null;
  const currentScore = result?.total_score;
  const provisionalScore = result?.total_score != null
    && result.screening_status === 'MANUAL_REVIEW';
  const normalizedScore = currentScore == null ? 0 : Math.max(0, Math.min(100, currentScore));
  const latestProcessingEvent = activeApplication?.processing_history?.slice(-1)[0];
  const latestProcessingDetails = latestProcessingEvent?.details || {};
  const processingStatus = (activeApplication?.processing_status || 'PENDING').toUpperCase();
  const processingStatusMessage = processingStatus === 'PROCESSING'
    ? 'Resume extraction and ATS evaluation are in progress.'
    : processingStatus === 'FAILED'
      ? 'The screening worker reported a failure. Review the failure stage and code below.'
      : processingStatus === 'PENDING'
        ? 'The resume is uploaded and awaiting the screening worker.'
        : processingStatus === 'PENDING_EVIDENCE'
          ? 'Extraction and scoring ran, but the required evidence coverage was not reached.'
          : processingStatus === 'MANUAL_REVIEW'
            ? 'Extraction and scoring ran, but one or more evidence categories need manual verification.'
            : 'No validated ATS result is attached to this application.';

  const screeningGuidance = result?.screening_status === 'MANUAL_REVIEW'
    ? 'Manual Review means one or more extracted facts, resume citations, dates or qualification details could not be safely verified. It is not a rejection and does not mean the candidate is weak. HR should inspect the flagged category and original resume before making a decision.'
    : result?.screening_status === 'PENDING_EVIDENCE'
      ? 'Pending Evidence means the system could not verify enough of the HR-configured requirements to publish a reliable score. This is not a zero score; check the resume text, extraction quality and any missing evidence.'
      : result?.screening_status === 'REVIEW_REQUIRED'
        ? 'The score is valid and falls between the HR minimum and strong-match thresholds. Review the candidate’s evidence and gaps; this status is not an automatic rejection.'
        : result?.screening_status === 'BELOW_THRESHOLD'
          ? 'The verified score is below the HR minimum threshold. This is a screening signal only; HR may still review the application and record the final decision.'
          : result?.screening_status === 'STRONG_MATCH'
            ? 'The verified score meets the HR strong-match threshold. This is a strong screening signal, not an automatic selection; HR makes the final hiring decision.'
            : 'ATS supports the HR review and does not make the final hiring decision.';

  const selectApplication = (nextId: number) => {
    setResumePreviewUrl('');
    setActiveTab('overview');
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

  const updateDecision = async (decision: Decision) => {
    if (!activeApplication) return;
    setDecisionSaving(true);
    try {
      await api.post(`/candidates/applications/${activeApplication.id}/decision`, {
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
    return <div className="cp-loading" role="status"><span className="cp-loading__spinner" /> Loading candidate profile…</div>;
  }

  if (!candidate) {
    return (
      <div className="cp-empty-state">
        <CircleAlert size={28} />
        <h2>Candidate profile unavailable</h2>
        <p>{loadError || 'Candidate not found.'}</p>
        <button className="cp-button cp-button--secondary" onClick={() => navigate('/candidates')}>
          <ArrowLeft size={16} /> Back to candidates
        </button>
      </div>
    );
  }

  const tabs: Array<{ key: TabKey; label: string; icon: React.ReactNode }> = [
    { key: 'overview', label: 'Overview', icon: <UserRound size={16} /> },
    { key: 'screening', label: 'ATS screening', icon: <Activity size={16} /> },
    { key: 'resume', label: 'Resume profile', icon: <FileText size={16} /> },
    { key: 'history', label: 'History', icon: <History size={16} /> },
    { key: 'assessments', label: 'Assessments & interviews', icon: <ClipboardCheck size={16} /> },
  ];

  const renderScoreSummary = () => (
    <section className="cp-card cp-score-card">
      <SectionHeading
        icon={<Activity size={17} />}
        title="ATS screening result"
        description="Evidence-based screening calculated by deterministic Python scoring."
        action={result && <StatusPill value={result.screening_status} />}
      />
      {!result ? (
        <div className="cp-pending-state">
          <Clock3 size={22} />
          <div>
            <div className="flex items-center gap-8">
              <strong>ATS screening: {formatStatus(processingStatus)}</strong>
              <StatusPill value={processingStatus} />
            </div>
            <p>{processingStatusMessage}</p>
            {typeof latestProcessingDetails.failure_stage === 'string' && (
              <p className="cp-small cp-muted">
                Failure stage: {latestProcessingDetails.failure_stage}
                {typeof latestProcessingDetails.failure_code === 'string' ? ' · Code: ' + latestProcessingDetails.failure_code : ''}
                {typeof latestProcessingDetails.error_type === 'string' ? ' · Error: ' + latestProcessingDetails.error_type : ''}
              </p>
            )}
            {latestProcessingEvent && (
              <p className="cp-small cp-muted">Latest event: {formatStatus(latestProcessingEvent.event_type)} · {dateText(latestProcessingEvent.created_at)}</p>
            )}
            {processingStatus === 'PENDING' && (
              <p className="cp-small cp-muted">Check the S3 notification, SQS queue and Lambda event-source mapping if the application remains waiting.</p>
            )}
          </div>
        </div>
      ) : (
        <>
          <div className="cp-score-overview">
            <div
              className="cp-score-ring"
              style={{ background: `conic-gradient(from -90deg, var(--cp-score-color) ${normalizedScore * 3.6}deg, #e8edf4 ${normalizedScore * 3.6}deg 360deg)` }}
              aria-label={`ATS score ${currentScore?.toFixed(1)} out of 100`}
            >
              <div className="cp-score-ring__inner">
                <strong>{currentScore == null ? '—' : currentScore.toFixed(1)}</strong>
                <span>{provisionalScore ? 'Provisional / 100' : '/ 100'}</span>
              </div>
            </div>
            <div className="cp-score-facts">
              <div className="cp-score-facts__status">
                <StatusPill value={result.screening_status} />
                <span>{result.recommendation || 'Human review required'}</span>
              </div>
              <div className="cp-metric-grid">
                <Metric label="Evidence coverage" value={`${result.coverage_weight_pct.toFixed(1)}%`} />
                <Metric label="Applicable weight" value={`${(result.applicable_weight_pct ?? 0).toFixed(1)}%`} />
                <Metric label="Scoring version" value={result.scoring_version} />
                <Metric label="Configuration" value={`v${result.config_version}`} />
              </div>
            </div>
          </div>
          <div className="cp-recommendation-note">
            <ShieldAlert size={17} />
            <p>{provisionalScore
              ? `Provisional score calculated from ${result.coverage_weight_pct.toFixed(1)}% verified evidence coverage. ${screeningGuidance} Categories marked Invalid Evidence are excluded from the provisional score until HR verifies them.`
              : screeningGuidance}</p>
          </div>
          <p className="cp-muted cp-small mt-8">{result.explanation}</p>
        </>
      )}
    </section>
  );

  const renderCategoryScoring = () => (
    <section className="cp-card">
      <SectionHeading
        icon={<Award size={17} />}
        title="Category-wise scoring"
        description={provisionalScore
          ? 'Verified categories are scored below. Categories requiring verification are excluded from the provisional total.'
          : 'Each category shows its score, configured weight and evidence status.'}
      />
      {result ? (
        <div className="cp-score-table-wrap">
          <table className="cp-score-table">
            <thead>
              <tr><th>Category</th><th>Score</th><th>Weight</th><th>Weighted points</th><th>Evidence status</th><th>Reason</th></tr>
            </thead>
            <tbody>
              {CATEGORIES.map(({ key, label }) => {
                const category = breakdown[key];
                return (
                  <tr key={key}>
                    <td>{label}</td>
                    <td className="cp-score-table__number">
                      {category?.score != null
                        ? formatScore(category.score)
                        : category?.evidence_status === 'INVALID_EVIDENCE' || category?.evidence_status === 'MANUAL_REVIEW'
                          ? 'Verify evidence'
                          : category?.evidence_status === 'PENDING_EVIDENCE'
                            ? 'Awaiting evidence'
                            : formatScore(category?.score)}
                    </td>
                    <td>{category?.weight ?? 0}%</td>
                    <td>{category?.weighted_points == null ? '—' : category.weighted_points.toFixed(2)}</td>
                    <td><StatusPill value={category?.evidence_status} /></td>
                    <td className="cp-small">{category?.explanation || 'No category explanation was saved.'}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : <p className="cp-muted">Category scores will appear after resume processing completes.</p>}
    </section>
  );

  const renderSkillMatch = () => (
    <section className="cp-card">
      <SectionHeading icon={<Sparkles size={17} />} title="Skill match summary" description="Matched and missing skills from the approved screening criteria." />
      {result ? (
        <div className="cp-skill-groups">
          <div>
            <div className="cp-skill-group-heading cp-skill-group-heading--success"><CheckCircle2 size={16} /> Matched skills <b>{result.matched_skills?.length || 0}</b></div>
            <div className="cp-chip-list">
              {result.matched_skills?.length ? result.matched_skills.map((skill) => <span className="cp-chip cp-chip--success" key={skill}>{skill}</span>) : <span className="cp-muted cp-small">No matched skills recorded.</span>}
            </div>
          </div>
          <div>
            <div className="cp-skill-group-heading cp-skill-group-heading--danger"><XCircle size={16} /> Missing skills <b>{result.missing_skills?.length || 0}</b></div>
            <div className="cp-chip-list">
              {result.missing_skills?.length ? result.missing_skills.map((skill) => <span className="cp-chip cp-chip--danger" key={skill}>{skill}</span>) : <span className="cp-muted cp-small">No missing skills recorded.</span>}
            </div>
          </div>
        </div>
      ) : <p className="cp-muted">Skill comparison will appear after ATS screening.</p>}
    </section>
  );

  const renderCandidateSummary = () => {
    const resumeSkills = Array.from(new Set((evidence?.skills || []).map((item) => item.name).filter(Boolean)));
    const positions = evidence?.experience?.positions || [];
    const projects = evidence?.projects || [];
    const semanticAssessments = evidence?.relevance_assessments || [];
    const projectAssessments = semanticAssessments.filter((item) => item.category === 'projects');
    const experienceAssessments = semanticAssessments.filter((item) => item.category === 'experience');
    const strongestCategories = CATEGORIES
      .map((item) => ({ ...item, category: breakdown[item.key] }))
      .filter((item) => item.category?.weight > 0 && item.category?.score != null)
      .sort((left, right) => (right.category?.score ?? 0) - (left.category?.score ?? 0))
      .slice(0, 3);
    const reviewCategories = CATEGORIES.filter(({ key }) => {
      const status = breakdown[key]?.evidence_status;
      return status === 'INVALID_EVIDENCE' || status === 'MANUAL_REVIEW' || status === 'PENDING_EVIDENCE';
    });

    return (
      <section className="cp-card">
        <SectionHeading
          icon={<Sparkles size={17} />}
          title="Candidate capability summary"
          description="Gemini extracts the resume profile and assesses it against this job's HR-approved requirements. Each match is backed by source excerpts."
        />
        {!evidence ? (
          <div className="cp-pending-state">
            <Clock3 size={22} />
            <div><strong>Candidate summary is not available yet</strong><p>It appears after Gemini finishes reading the uploaded resume and the ATS evaluation is saved.</p></div>
          </div>
        ) : (
          <div className="cp-section-stack">
            <div>
              <div className="cp-skill-group-heading cp-skill-group-heading--success"><CheckCircle2 size={16} /> Technical skills found in resume <b>{resumeSkills.length}</b></div>
              <div className="cp-chip-list">
                {resumeSkills.length
                  ? resumeSkills.map((skill) => <span className="cp-chip cp-chip--success" key={skill}>{skill}</span>)
                  : <span className="cp-muted cp-small">No technical skills were extracted from the resume.</span>}
              </div>
            </div>

            {result && (
              <div>
                <div className="cp-skill-group-heading cp-skill-group-heading--success"><CheckCircle2 size={16} /> Skills matched or partly matched to this JD <b>{result.matched_skills?.length || 0}</b></div>
                <div className="cp-chip-list">
                  {result.matched_skills?.length
                    ? result.matched_skills.map((skill) => <span className="cp-chip cp-chip--success" key={skill}>{skill}</span>)
                    : <span className="cp-muted cp-small">No required skills have been confirmed as a match.</span>}
                </div>
                <div className="cp-skill-group-heading cp-skill-group-heading--danger mt-12"><XCircle size={16} /> Requirements not evidenced <b>{result.missing_skills?.length || 0}</b></div>
                <div className="cp-chip-list">
                  {result.missing_skills?.length
                    ? result.missing_skills.map((skill) => <span className="cp-chip cp-chip--danger" key={skill}>{skill}</span>)
                    : <span className="cp-muted cp-small">No required skill gaps were recorded.</span>}
                </div>
                <p className="cp-muted cp-small mt-8">“Not evidenced” means the uploaded resume did not provide enough supporting evidence. It does not prove the candidate cannot perform that skill.</p>
                {semanticAssessments.filter((item) => item.category === 'skills').length > 0 && (
                  <div className="cp-section-stack mt-12">
                    <div className="cp-skill-group-heading">Why Gemini assessed these skills this way</div>
                    {semanticAssessments.filter((item) => item.category === 'skills').map((item, index) => (
                      <div className="cp-resume-record__assessment" key={index}>
                        <span><b>{item.requirement}</b> · <StatusPill value={item.match_level} /></span>
                        <p>{item.reason}</p>
                        <EvidenceQuotes quotes={item.evidence} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {strongestCategories.length > 0 && (
              <div>
                <div className="cp-skill-group-heading">Strongest scored categories</div>
                <div className="cp-fact-list">
                  {strongestCategories.map((item) => (
                    <div key={item.key}><span>{item.label}</span><strong>{item.category?.score?.toFixed(1)} / 100</strong></div>
                  ))}
                </div>
              </div>
            )}

            <div>
              <div className="cp-skill-group-heading">Experience and internships found <b>{positions.length}</b></div>
              {positions.length ? positions.map((position, index) => (
                <div className="cp-resume-record" key={`${position.role_title}-${index}`}>
                  <strong>{position.role_title}{position.company ? ` · ${position.company}` : ''}</strong>
                  <span>{formatStatus(position.experience_type || 'unknown')} · {[position.start_date, position.end_date].filter(Boolean).join(' – ') || 'Dates not stated'}</span>
                  {position.summary && <p>{position.summary}</p>}
                  {experienceAssessments.filter((item) => (item.subject || '').toLowerCase() === position.role_title.toLowerCase()).map((item, assessmentIndex) => (
                    <div className="cp-resume-record__assessment" key={assessmentIndex}>
                      <span>JD relevance: <StatusPill value={item.match_level} /></span>
                      <p>{item.reason}</p>
                      <EvidenceQuotes quotes={item.evidence} />
                    </div>
                  ))}
                </div>
              )) : <p className="cp-muted cp-small">No employment, internship or other practical-role entries were extracted.</p>}
            </div>

            <div>
              <div className="cp-skill-group-heading">Projects identified <b>{projects.length}</b></div>
              {projects.length ? projects.map((project, index) => {
                const assessments = projectAssessments.filter((item) => (item.subject || '').toLowerCase() === project.title.toLowerCase());
                return (
                  <div className="cp-resume-record" key={`${project.title}-${index}`}>
                    <strong>{project.title}</strong>
                    {project.summary && <p>{project.summary}</p>}
                    {assessments.length ? assessments.map((item, assessmentIndex) => (
                      <div className="cp-resume-record__assessment" key={assessmentIndex}>
                        <span>Requirement: <b>{item.requirement}</b> · <StatusPill value={item.match_level} /></span>
                        <p>{item.reason}</p>
                        <EvidenceQuotes quotes={item.evidence} />
                      </div>
                    )) : <p className="cp-muted cp-small">Job relevance was not assessed in this saved evaluation. Reprocess the resume with the current Gemini assessment version.</p>}
                  </div>
                );
              }) : <p className="cp-muted cp-small">No projects were extracted from the resume.</p>}
            </div>

            {reviewCategories.length > 0 && (
              <div className="cp-recommendation-note">
                <ShieldAlert size={17} />
                <p>Evidence needs HR verification in: {reviewCategories.map((item) => item.label).join(', ')}. Open Category-wise scoring to see the exact reason and cited evidence.</p>
              </div>
            )}
          </div>
        )}
      </section>
    );
  };

  const renderResumeProfile = () => (
    <div className="cp-section-stack">
      <section className="cp-card">
        <SectionHeading
          icon={<Sparkles size={17} />}
          title="Gemini-extracted resume profile"
          description="Structured candidate facts with source excerpts. Expand a section to verify the original resume evidence."
        />
        {!evidence ? (
          <div className="cp-pending-state"><FileText size={22} /><div><strong>No extracted profile is available</strong><p>Resume evidence will appear here after screening finishes.</p></div></div>
        ) : (
          <div className="cp-evidence-grid">
            <EvidenceCategory title="Technical skills" count={evidence.skills?.length ?? 0}>
              {evidence.skills === null ? <p className="cp-muted cp-small">Skills could not be extracted from this resume.</p> : evidence.skills?.length ? (
                <div className="cp-evidence-items">
                  {evidence.skills.map((item, index) => (
                    <details className="cp-evidence-item" key={`${item.name}-${index}`}>
                      <summary><span>{item.name}</span><span>{item.evidence?.length || 0} source excerpts</span></summary>
                      <EvidenceQuotes quotes={item.evidence} />
                    </details>
                  ))}
                </div>
              ) : <p className="cp-muted cp-small">No technical skills were found.</p>}
            </EvidenceCategory>

            <EvidenceCategory title="Relevant experience" count={evidence.experience?.positions?.length ?? 0}>
              {!evidence.experience ? <p className="cp-muted cp-small">Experience details could not be extracted.</p> : (
                <>
                  <div className="cp-inline-fact"><span>Total experience explicitly stated</span><strong>{evidence.experience.years == null ? 'Not stated' : `${evidence.experience.years} years`}</strong></div>
                  <EvidenceQuotes quotes={evidence.experience.evidence} />
                  {evidence.experience.positions?.length ? evidence.experience.positions.map((position, index) => (
                    <div className="cp-resume-record" key={`${position.role_title}-${index}`}>
                      <strong>{position.role_title}{position.company ? ` · ${position.company}` : ''}</strong>
                      <span>{formatStatus(position.experience_type || 'unknown')} · {[position.start_date, position.end_date].filter(Boolean).join(' – ') || 'Dates not stated'}</span>
                      {position.summary && <p>{position.summary}</p>}
                      <EvidenceQuotes quotes={position.evidence} />
                    </div>
                  )) : <p className="cp-muted cp-small">No individual employment entries were identified.</p>}
                </>
              )}
            </EvidenceCategory>

            <EvidenceCategory title="Education" count={evidence.education?.records?.length ?? 0}>
              {!evidence.education ? <p className="cp-muted cp-small">Education details could not be extracted.</p> : (
                <>
                  <strong>{evidence.education.qualification}{evidence.education.field_of_study ? ` · ${evidence.education.field_of_study}` : ''}</strong>
                  <EvidenceQuotes quotes={evidence.education.evidence} />
                  {evidence.education.records?.map((record, index) => (
                    <div className="cp-resume-record" key={`${record.qualification}-${index}`}>
                      <strong>{record.qualification}{record.field_of_study ? ` · ${record.field_of_study}` : ''}</strong>
                      <span>{[record.institution, record.graduation_year].filter(Boolean).join(' · ') || 'Institution/year not stated'}</span>
                      <EvidenceQuotes quotes={record.evidence} />
                    </div>
                  ))}
                </>
              )}
            </EvidenceCategory>

            <EvidenceCategory title="Projects" count={evidence.projects?.length ?? 0}>
              {evidence.projects === null ? <p className="cp-muted cp-small">Project details could not be extracted.</p> : evidence.projects?.length ? evidence.projects.map((project, index) => (
                <div className="cp-resume-record" key={`${project.title}-${index}`}>
                  <strong>{project.title}</strong>
                  {project.summary && <p>{project.summary}</p>}
                  <EvidenceQuotes quotes={project.evidence} />
                </div>
              )) : <p className="cp-muted cp-small">No projects were found.</p>}
            </EvidenceCategory>

            <EvidenceCategory title="Certifications" count={evidence.certifications?.length ?? 0}>
              {evidence.certifications === null ? <p className="cp-muted cp-small">Certification details could not be extracted.</p> : evidence.certifications?.length ? evidence.certifications.map((item, index) => (
                <div className="cp-resume-record" key={`${item.name}-${index}`}>
                  <strong>{item.name}</strong>
                  <EvidenceQuotes quotes={item.evidence} />
                </div>
              )) : <p className="cp-muted cp-small">No earned certifications were found.</p>}
            </EvidenceCategory>

            <EvidenceCategory title="Location" count={evidence.location ? 1 : 0}>
              {evidence.location ? <><strong>{evidence.location.location}</strong><EvidenceQuotes quotes={evidence.location.evidence} /></> : <p className="cp-muted cp-small">No explicit candidate location was extracted.</p>}
            </EvidenceCategory>
          </div>
        )}
      </section>
    </div>
  );

  const renderHistory = () => (
    <div className="cp-section-stack">
      <section className="cp-card">
        <SectionHeading icon={<History size={17} />} title="Processing and HR history" description="An audit trail of application, screening and HR actions." />
        {activeApplication?.processing_history?.length ? (
          <ol className="cp-timeline">
            {activeApplication.processing_history.map((event) => (
              <li key={event.id}>
                <span className="cp-timeline__dot" />
                <div className="cp-timeline__content">
                  <div className="cp-timeline__heading"><strong>{formatStatus(event.event_type)}</strong><time>{dateText(event.created_at)}</time></div>
                  <p>{event.message}</p>
                  {event.status && <StatusPill value={event.status} />}
                  {event.details && Object.keys(event.details).length > 0 && (
                    <p className="cp-small cp-muted">
                      {[
                        typeof event.details.failure_stage === 'string' ? 'Stage: ' + event.details.failure_stage : '',
                        typeof event.details.failure_code === 'string' ? 'Code: ' + event.details.failure_code : '',
                        typeof event.details.error_type === 'string' ? 'Error: ' + event.details.error_type : '',
                        typeof event.details.jd_role === 'string' ? 'JD role: ' + event.details.jd_role : '',
                        typeof event.details.jd_version_number === 'number' ? 'JD version: ' + event.details.jd_version_number : '',
                      ].filter(Boolean).join(' · ')}
                    </p>
                  )}
                </div>
              </li>
            ))}
          </ol>
        ) : <p className="cp-muted">No processing or HR history has been recorded yet.</p>}
      </section>

      <section className="cp-card">
        <SectionHeading icon={<ClipboardCheck size={17} />} title="Previous ATS evaluations" description="Earlier evaluations remain available for audit and comparison." />
        {activeApplication?.ats_history?.length ? (
          <div className="cp-history-list">
            {activeApplication.ats_history.map((item) => (
              <div className="cp-history-row" key={item.id}>
                <div><strong>{dateText(item.created_at)}</strong><span>Evaluation #{item.id} · Scoring v{item.scoring_version}</span></div>
                <div className="cp-history-row__result"><strong>{formatScore(item.total_score)}</strong><StatusPill value={item.screening_status} /></div>
              </div>
            ))}
          </div>
        ) : <p className="cp-muted">No previous ATS evaluations.</p>}
      </section>
    </div>
  );

  const renderDecisionCard = () => canDecide ? (
    <section className="cp-card cp-decision-card">
      <SectionHeading icon={<ClipboardCheck size={17} />} title="HR decision" description="The ATS result supports review; the hiring decision remains with HR." />
      <label className="cp-field-label" htmlFor="decision-reason">Decision notes <span>Optional</span></label>
      <textarea
        id="decision-reason"
        className="cp-textarea"
        rows={3}
        value={decisionReason}
        onChange={(event) => setDecisionReason(event.target.value)}
        placeholder="Record the reason for this decision…"
      />
      <div className="cp-decision-actions">
        <button className="cp-button cp-button--success" disabled={!activeApplication || decisionSaving} onClick={() => void updateDecision('SHORTLISTED')}>Shortlist</button>
        <button className="cp-button cp-button--warning" disabled={!activeApplication || decisionSaving} onClick={() => void updateDecision('HOLD')}>Hold</button>
        <button className="cp-button cp-button--danger" disabled={!activeApplication || decisionSaving} onClick={() => void updateDecision('REJECTED')}>Reject</button>
        <button className="cp-button cp-button--primary cp-button--wide" disabled={!activeApplication || decisionSaving} onClick={() => void updateDecision('SELECTED')}>
          {decisionSaving ? 'Saving decision…' : 'Select candidate'}
        </button>
      </div>
    </section>
  ) : null;

  const renderOverview = () => (
    <div className="cp-overview-grid">
      <aside className="cp-sidebar-stack">
        <section className="cp-card">
          <SectionHeading icon={<UserRound size={17} />} title="Personal information" />
          <div className="cp-contact-list">
            <div><Mail size={15} /><span>{candidate.email}</span></div>
            <div><Phone size={15} /><span>{candidate.phone || 'Not provided'}</span></div>
            <div><MapPin size={15} /><span>{candidate.location || 'Not provided'}</span></div>
            <div><CalendarDays size={15} /><span>Candidate since {dateText(candidate.created_at)}</span></div>
          </div>
        </section>

        <section className="cp-card">
          <SectionHeading icon={<FileText size={17} />} title="Resume" />
          <div className="cp-file-row">
            <span className="cp-file-icon"><FileText size={20} /></span>
            <div><strong>{activeApplication?.resume_file_name || 'No resume attached'}</strong><span>{activeApplication?.resume_preview_available ? 'Private file · Preview available' : 'Preview unavailable'}</span></div>
          </div>
          {activeApplication?.resume_preview_available && (
            resumePreviewUrl ? (
              <a className="cp-button cp-button--secondary cp-button--wide" href={resumePreviewUrl} target="_blank" rel="noreferrer">Open secure preview</a>
            ) : (
              <button className="cp-button cp-button--secondary cp-button--wide" onClick={() => void loadResumePreview()} disabled={resumePreviewLoading}>
                {resumePreviewLoading ? 'Preparing secure preview…' : 'Prepare secure preview'}
              </button>
            )
          )}
          <p className="cp-helper">{candidate.unavailable_sections?.resume_preview || 'Preview links are short-lived and require an HR-authorized session.'}</p>
        </section>

        <section className="cp-card">
          <SectionHeading icon={<BriefcaseBusiness size={17} />} title="Application overview" />
          <div className="cp-fact-list">
            <div><span>Applications</span><strong>{candidate.applications.length}</strong></div>
            <div><span>Job opening</span><strong>{activeApplication?.job_title || 'Not selected'}</strong></div>
            <div><span>Application status</span><StatusPill value={activeApplication?.status} /></div>
            <div><span>Processing</span><StatusPill value={activeApplication?.processing_status} /></div>
            <div><span>Reported experience</span><strong>{activeApplication?.candidate_reported_experience || 'Not provided'}</strong></div>
            <div><span>Current work location</span><strong>{activeApplication?.work_preferences?.current_location || candidate.location || 'Not provided'}</strong></div>
            <div><span>Willing to relocate</span><strong>
              {activeApplication?.work_preferences?.willing_to_relocate === true ? 'Yes'
                : activeApplication?.work_preferences?.willing_to_relocate === false ? 'No' : 'Not specified'}
            </strong></div>
            <div><span>Preferred locations</span><strong>{activeApplication?.work_preferences?.preferred_locations?.join(', ') || 'Not provided'}</strong></div>
            <div><span>Applied</span><strong>{dateText(activeApplication?.created_at)}</strong></div>
          </div>
        </section>

        {renderDecisionCard()}
      </aside>

      <main className="cp-main-stack">
        {renderCandidateSummary()}
        {renderScoreSummary()}
        {renderCategoryScoring()}
        {renderSkillMatch()}
        {result?.explanation && <div className="cp-explanation"><Sparkles size={16} /><p>{result.explanation}</p></div>}
      </main>
    </div>
  );

  const renderAssessments = () => (
    <section className="cp-card">
      <SectionHeading icon={<ClipboardCheck size={17} />} title="Assessments, interviews and proctoring" description="Workflow records linked to this candidate." />
      <div className="cp-workflow-grid">
        <div className="cp-workflow-item"><GraduationCap size={20} /><div><strong>Assessments</strong><p>{candidate.unavailable_sections?.assessment || 'Assessment information is not connected.'}</p><StatusPill value="PENDING" /></div></div>
        <div className="cp-workflow-item"><CalendarDays size={20} /><div><strong>HR interviews</strong><p>{candidate.unavailable_sections?.interviews || 'Interview information is not connected.'}</p><StatusPill value="PENDING" /></div></div>
        <div className="cp-workflow-item"><ShieldAlert size={20} /><div><strong>Proctoring review</strong><p>{candidate.unavailable_sections?.proctoring || 'Proctoring review information is not connected.'}</p><StatusPill value="NOT_CONFIGURED" /></div></div>
      </div>
    </section>
  );

  return (
    <div className="cp-page">
      <div className="cp-page-header">
        <div className="cp-page-header__main">
          <button className="cp-back-link" onClick={() => navigate('/candidates')}><ArrowLeft size={16} /> Back to candidates</button>
          <div className="cp-identity-row">
            <div className="cp-avatar">{initialsFor(candidate.full_name)}</div>
            <div className="cp-identity-copy">
              <h1>{candidate.full_name}</h1>
              <div><span>Candidate ID {candidate.id}</span>{activeApplication?.job_code && <span>{activeApplication.job_code}</span>}<StatusPill value={activeApplication?.status || 'NO_APPLICATION'} /></div>
            </div>
          </div>
        </div>
        {candidate.applications.length > 1 && (
          <label className="cp-application-select">
            <span>Application</span>
            <select value={String(activeApplication?.id || '')} onChange={(event) => selectApplication(Number(event.target.value))}>
              {candidate.applications.map((application) => <option key={application.id} value={application.id}>{application.job_title} · #{application.id}</option>)}
            </select>
          </label>
        )}
      </div>

      <nav className="cp-tabs" aria-label="Candidate profile sections">
        {tabs.map((tab) => (
          <button key={tab.key} className={activeTab === tab.key ? 'cp-tab cp-tab--active' : 'cp-tab'} onClick={() => setActiveTab(tab.key)} aria-current={activeTab === tab.key ? 'page' : undefined}>
            {tab.icon}<span>{tab.label}</span>
          </button>
        ))}
      </nav>

      {activeTab === 'overview' && renderOverview()}
      {activeTab === 'screening' && <div className="cp-section-stack">{renderCandidateSummary()}{renderScoreSummary()}{renderCategoryScoring()}{renderSkillMatch()}</div>}
      {activeTab === 'resume' && renderResumeProfile()}
      {activeTab === 'history' && renderHistory()}
      {activeTab === 'assessments' && renderAssessments()}
    </div>
  );
}
