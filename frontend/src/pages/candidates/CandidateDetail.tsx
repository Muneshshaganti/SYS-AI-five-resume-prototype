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
};

type RequirementAssessment = {
  requirement: string;
  status: 'MATCH' | 'PARTIAL' | 'NO_MATCH' | 'INSUFFICIENT_EVIDENCE';
  rationale: string;
  evidence: EvidenceQuote[];
};

type JobFitAssessment = {
  skills: RequirementAssessment[];
  projects: RequirementAssessment[];
  certifications: RequirementAssessment[];
};

type CategoryScore = {
  score: number | null;
  weight: number;
  weighted_points: number | null;
  evidence_status: string;
  explanation: string;
  evidence: EvidenceQuote[];
};

type EvidenceValidationDiagnostic = {
  category: string;
  evidence_kind: 'candidate_evidence' | 'job_fit_assessment';
  requirement: string;
  quote_index?: number | null;
  reason_code: string;
  action: string;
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
  job_fit_assessment?: JobFitAssessment | null;
  evidence_validation_diagnostics?: EvidenceValidationDiagnostic[];
  explanation: string;
  scoring_version: string;
  config_version: number;
  applicable_weight_pct?: number | null;
  human_review_required?: boolean;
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

const PROJECT_DIMENSION_WEIGHTS: Record<string, number> = {
  'Role relevance': 25,
  'Individual contribution': 25,
  'Technical depth': 20,
  'Problem-solving': 15,
  Outcomes: 15,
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

const formatScore = (score?: number | null) =>
  score === null || score === undefined ? 'Not scored' : `${score.toFixed(1)} / 100`;

const dateText = (value?: string) =>
  value ? new Date(value).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : 'Not available';

const initialsFor = (value: string) => value.split(' ').filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase();

const statusTone = (value?: string | null) => {
  const normalized = (value || '').toUpperCase();
  if (['STRONG_MATCH', 'COMPLETED', 'SHORTLISTED', 'SELECTED', 'APPLIED', 'SCORED', 'MATCH'].includes(normalized)) return 'success';
  if (['BELOW_THRESHOLD', 'REJECTED', 'FAILED', 'INVALID_EVIDENCE', 'NO_MATCH'].includes(normalized)) return 'danger';
  if (['PENDING', 'PENDING_EVIDENCE', 'PROCESSING', 'HOLD', 'REVIEW_REQUIRED', 'MANUAL_REVIEW', 'PARTIAL', 'INSUFFICIENT_EVIDENCE'].includes(normalized)) return 'warning';
  return 'neutral';
};

const evidenceDiagnosticDescription = (diagnostic: EvidenceValidationDiagnostic) => {
  if (diagnostic.action === 'PAGE_CITATION_CORRECTED') {
    return 'The exact excerpt was found on one unique PDF page; Python corrected the page reference.';
  }
  const descriptions: Record<string, string> = {
    SOURCE_NOT_RESUME: 'The citation source was not labelled as the original resume.',
    QUOTE_NOT_FOUND_IN_RESUME: 'The quoted text could not be found in the extracted resume.',
    PAGE_OUT_OF_RANGE: 'The cited PDF page number is outside the document.',
    PAGE_REQUIRED_FOR_PDF: 'A physical PDF page number is required.',
    PAGE_NOT_ALLOWED_FOR_DOCX: 'DOCX citations cannot use unstable physical page numbers.',
    QUOTE_NOT_FOUND_ON_CITED_PAGE: 'The exact excerpt was not found on the cited PDF page.',
    PDF_PAGE_MATCH_AMBIGUOUS: 'The exact excerpt appears on multiple PDF pages, so Python did not guess which page was intended.',
    UNEXPECTED_EVIDENCE_FOR_NON_POSITIVE_ASSESSMENT: 'Evidence was removed because the assessment was not MATCH or PARTIAL.',
    PROJECT_QUOTE_NOT_LINKED_TO_EXTRACTED_PROJECT: 'The excerpt could not be linked to a separately extracted project record.',
    CERTIFICATION_QUOTE_NOT_LINKED_TO_EXTRACTED_CREDENTIAL: 'The excerpt could not be linked to a separately extracted certification record.',
    NO_VALID_SOURCE_CITATION: 'No supporting citation remained after validation; the requirement needs HR verification.',
    ROLE_DATES_NOT_SUPPORTED_BY_CITATION: 'A date was removed because the role citation did not support it.',
  };
  return descriptions[diagnostic.reason_code] || formatStatus(diagnostic.reason_code);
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
    && (result.screening_status === 'MANUAL_REVIEW' || result.coverage_weight_pct < 99.99);
  const fullyVerifiedCategories = Object.values(breakdown).filter(
    (category) => category?.evidence_status === 'SCORED',
  );
  const verifiedWeightedContribution = fullyVerifiedCategories.reduce(
    (total, category) => total + (category?.weighted_points ?? 0),
    0,
  );
  // Never turn a verified subtotal into a score-ring value. When coverage
  // is insufficient, the score remains visibly withheld.
  const normalizedScore = currentScore == null
    ? 0
    : Math.max(0, Math.min(100, currentScore));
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

  const extractedSkills = Array.from(new Set(
    (evidence?.skills || []).map((item) => item.name).filter(Boolean),
  ));
  const scoredCategories = CATEGORIES
    .map(({ key, label }) => ({ key, label, category: breakdown[key] }))
    .filter(({ category }) => (
      category?.weight > 0
      && category?.evidence_status === 'SCORED'
      && category.score !== null
      && category.score !== undefined
    ));
  const fitStrengths = [...scoredCategories]
    .sort((left, right) => (right.category?.score ?? -1) - (left.category?.score ?? -1))
    .slice(0, 2);
  const fitGaps = scoredCategories.filter(({ category }) => (category?.score ?? 100) < 60);
  const fitRequirements = [
    ...(result?.job_fit_assessment?.skills || []),
    ...(result?.job_fit_assessment?.projects || []),
    ...(result?.job_fit_assessment?.certifications || []),
  ];
  const fitRequirementCounts = {
    matched: fitRequirements.filter((item) => item.status === 'MATCH').length,
    partial: fitRequirements.filter((item) => item.status === 'PARTIAL').length,
    missing: fitRequirements.filter((item) => item.status === 'NO_MATCH').length,
    insufficient: fitRequirements.filter((item) => item.status === 'INSUFFICIENT_EVIDENCE').length,
  };
  const missingProjectRequirements = (result?.job_fit_assessment?.projects || [])
    .filter((item) => item.status === 'NO_MATCH');
  const incompleteRequirements = fitRequirements
    .filter((item) => item.status === 'PARTIAL' || item.status === 'INSUFFICIENT_EVIDENCE');
  const manualReviewCategories = CATEGORIES
    .map(({ key, label }) => ({ key, label, category: breakdown[key] }))
    .filter(({ category }) => ['INVALID_EVIDENCE', 'MANUAL_REVIEW'].includes(category?.evidence_status || ''));
  const pendingEvidenceCategories = CATEGORIES
    .map(({ key, label }) => ({ key, label, category: breakdown[key] }))
    .filter(({ category }) => category?.weight > 0 && category?.evidence_status === 'PENDING_EVIDENCE');
  const experienceProfiles = evidence?.experience?.positions || [];
  const projectProfiles = evidence?.projects || [];
  const educationProfiles = evidence?.education?.records || [];
  const certificationProfiles = evidence?.certifications || [];
  const resumeLocation = evidence?.location?.location || '';
  const extractionSnapshot = [
    evidence?.skills == null ? 'skills unverified' : `${evidence.skills.length} source-verified skills`,
    evidence?.experience == null ? 'experience unverified' : `${experienceProfiles.length} experience records`,
    evidence?.education == null ? 'education unverified' : `${educationProfiles.length || (evidence.education.qualification ? 1 : 0)} education records`,
    evidence?.projects == null ? 'projects unverified' : `${projectProfiles.length} projects`,
    evidence?.certifications == null ? 'certifications unverified' : `${certificationProfiles.length} earned certifications`,
    evidence?.location == null ? 'resume location unverified' : 'resume location stated',
  ].join(' · ');
  const resumeHighlights = [
    evidence?.skills?.length ? `Skills: ${extractedSkills.slice(0, 5).join(', ')}` : '',
    experienceProfiles.length ? `Experience: ${experienceProfiles.slice(0, 2).map((item) => item.role_title).join(', ')}` : '',
    projectProfiles.length ? `Projects: ${projectProfiles.slice(0, 2).map((item) => item.title).join(', ')}` : '',
    educationProfiles.length ? `Education: ${educationProfiles[0].qualification}${educationProfiles[0].field_of_study ? ` in ${educationProfiles[0].field_of_study}` : ''}` : evidence?.education?.qualification ? `Education: ${evidence.education.qualification}` : '',
    certificationProfiles.length ? `Certifications: ${certificationProfiles.slice(0, 2).map((item) => item.name).join(', ')}` : '',
  ].filter(Boolean).join(' · ');
  const fitSummary = !result
    ? ''
    : [
      `Resume profile: ${extractionSnapshot}.`,
      resumeHighlights ? `Resume highlights: ${resumeHighlights}.` : 'No source-verified profile highlights are available yet.',
      result.total_score == null
        ? `ATS score withheld; verified evidence covers ${result.coverage_weight_pct.toFixed(1)}% of applicable weight.`
        : `ATS score: ${result.total_score.toFixed(1)}/100 for ${activeApplication?.job_title || 'this role'} (${formatStatus(result.screening_status)}).`,
      fitRequirements.length
        ? `Requirement assessment: ${fitRequirementCounts.matched} full match(es), ${fitRequirementCounts.partial} partial, ${fitRequirementCounts.missing} no-match and ${fitRequirementCounts.insufficient} requiring verification.`
        : 'Requirement-level technical/project/certification assessment is unavailable.',
      manualReviewCategories.length || pendingEvidenceCategories.length
        ? `HR verification needed: ${[...manualReviewCategories, ...pendingEvidenceCategories].map(({ label }) => label).filter((label, index, all) => all.indexOf(label) === index).join(', ')}.`
        : result.missing_skills?.length || missingProjectRequirements.length || incompleteRequirements.length
          ? 'Review the unmatched and partial requirements before deciding.'
          : '',
      'ATS is decision support only; HR makes the final recruitment decision.',
    ].filter(Boolean).join(' ');

  // A role mismatch is shown only when the profile contains source-backed
  // skills, the technical category has a valid score, and every configured
  // technical requirement was assessed as NO_MATCH. Invalid/missing evidence
  // must never be interpreted as proof that the candidate is unsuitable.
  const skillFitAssessments = result?.job_fit_assessment?.skills || [];
  const verifiedProfileSkills = (evidence?.skills || [])
    .filter((item) => Boolean(item.name?.trim()) && item.evidence?.some((quote) => Boolean(quote.text?.trim())))
    .map((item) => item.name);
  const skillCategoryStatus = breakdown.skills?.evidence_status;
  const hasRequirementLevelSkillAssessments = skillFitAssessments.length > 0;
  const matchedSkillRequirements = hasRequirementLevelSkillAssessments
    ? skillFitAssessments.filter((item) => item.status === 'MATCH').map((item) => item.requirement)
    : (result?.matched_skills || []);
  const partialSkillRequirements = skillFitAssessments
    .filter((item) => item.status === 'PARTIAL')
    .map((item) => item.requirement);
  const missingSkillRequirements = hasRequirementLevelSkillAssessments
    ? skillFitAssessments.filter((item) => item.status === 'NO_MATCH').map((item) => item.requirement)
    : (result?.missing_skills || []);
  const unresolvedSkillRequirements = skillFitAssessments
    .filter((item) => item.status === 'INSUFFICIENT_EVIDENCE')
    .map((item) => item.requirement);
  const skillAssessmentAvailable = hasRequirementLevelSkillAssessments
    || matchedSkillRequirements.length > 0
    || missingSkillRequirements.length > 0;
  const skillAssessmentIsComplete = skillFitAssessments.length > 0
    && skillFitAssessments.every((item) => ['MATCH', 'PARTIAL', 'NO_MATCH'].includes(item.status));
  const potentialRoleMismatch = Boolean(
    result
    && (breakdown.skills?.weight ?? 0) > 0
    && skillCategoryStatus === 'SCORED'
    && verifiedProfileSkills.length > 0
    && skillAssessmentIsComplete
    && skillFitAssessments.every((item) => item.status === 'NO_MATCH')
  );
  const roleAlignmentNeedsReview = Boolean(
    result
    && (breakdown.skills?.weight ?? 0) > 0
    && !potentialRoleMismatch
    && (
      skillCategoryStatus !== 'SCORED'
      || !skillAssessmentIsComplete
      || evidence?.skills == null
      || verifiedProfileSkills.length === 0
    )
  );
  const suggestedDecisionReason = potentialRoleMismatch
    ? `Potential role mismatch for ${activeApplication?.job_title || 'this role'}: the verified resume lists ${verifiedProfileSkills.slice(0, 8).join(', ')}${verifiedProfileSkills.length > 8 ? `, plus ${verifiedProfileSkills.length - 8} more skill(s)` : ''}, while none of the configured technical requirements were matched (${skillFitAssessments.slice(0, 8).map((item) => item.requirement).join(', ')}${skillFitAssessments.length > 8 ? ', and other requirements' : ''}). This is a screening signal only; HR must confirm the resume and job criteria.`
    : result?.screening_status === 'BELOW_THRESHOLD' && result.total_score != null
      ? `ATS screening recorded ${result.total_score.toFixed(1)}/100, below the approved minimum threshold. Review the verified category scores and requirement gaps against the original resume before finalizing the HR decision.`
      : '';

  const selectApplication = (nextId: number) => {
    setResumePreviewUrl('');
    setDecisionReason('');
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
    const enteredReason = decisionReason.trim();
    const finalReason = enteredReason || (decision === 'REJECTED' ? suggestedDecisionReason : '');
    if (decision === 'REJECTED' && !finalReason) {
      toast.error('Add an HR decision reason after reviewing the original resume. Unverified evidence is not a valid reason by itself.');
      return;
    }
    setDecisionSaving(true);
    try {
      await api.post(`/candidates/applications/${activeApplication.id}/decision`, {
        decision,
        reason: finalReason || null,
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
        description="Gemini assesses the resume evidence. Python validates cited excerpts and calculates the weighted score. HR makes the final recruitment decision."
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
              aria-label={currentScore == null
                ? `Verified weighted contribution ${verifiedWeightedContribution.toFixed(1)} out of 100; overall ATS score withheld`
                : `ATS score ${currentScore.toFixed(1)} out of 100`}
            >
              <div className="cp-score-ring__inner">
                <strong>{currentScore == null ? '—' : currentScore.toFixed(1)}</strong>
                <span>{currentScore == null
                  ? 'Score withheld'
                  : provisionalScore ? 'Provisional / 100' : '/ 100'}</span>
              </div>
            </div>
            <div className="cp-score-facts">
              <div className="cp-score-facts__status">
                <StatusPill value={result.screening_status} />
                <span>Decision support only · HR review required</span>
              </div>
              <div className="cp-metric-grid">
                <Metric label="Evidence coverage" value={`${result.coverage_weight_pct.toFixed(1)}%`} />
                <Metric label="Applicable weight" value={`${(result.applicable_weight_pct ?? 0).toFixed(1)}%`} />
                <Metric label="Scoring version" value={result.scoring_version} />
                <Metric label="Configuration" value={`v${result.config_version}`} />
              </div>
            </div>
          </div>
          <div className="cp-human-review-note">
            <ShieldAlert size={17} />
            <p>{currentScore == null
              ? `No ATS score is published because only ${result.coverage_weight_pct.toFixed(1)}% of applicable scoring weight has verified evidence. The score is withheld, not zero. This is not a rejection signal. HR must resolve the outstanding evidence before using an ATS score in the recruitment review.`
              : provisionalScore
                ? `Provisional score calculated from ${result.coverage_weight_pct.toFixed(1)}% verified evidence coverage. Unresolved categories are excluded from the score and remain visible for HR verification. Do not make a rejection decision from missing or invalid evidence.`
                : 'HR review is required for the hiring decision. Manual review is a separate status used only when specific resume evidence cannot be verified.'}</p>
          </div>
          <details className="cp-review-callout cp-review-callout--details">
            <summary>Full scoring explanation</summary>
            <p>{result.explanation}</p>
          </details>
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
                      {category?.evidence_status === 'SCORED' && category.score != null
                        ? formatScore(category.score)
                        : category?.evidence_status === 'PENDING_EVIDENCE'
                          ? 'Awaiting evidence'
                          : category?.weight === 0 || category?.evidence_status === 'NOT_APPLICABLE'
                            ? 'Not scored'
                            : 'Verify evidence'}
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

  const renderCandidateFitSummary = () => (
    <section className="cp-card cp-fit-summary">
      <SectionHeading
        icon={<Sparkles size={17} />}
        title="Candidate fit summary"
        description="Gemini's evidence-backed requirement analysis combined with Python's score using this job's custom HR weights."
      />
      {!result ? (
        <p className="cp-muted">The candidate summary will be available after ATS screening completes.</p>
      ) : (
        <>
          <p className="cp-fit-summary__intro">{fitSummary}</p>

          {potentialRoleMismatch && (
            <div className="cp-role-fit-callout cp-role-fit-callout--mismatch">
              <strong>Potential role mismatch — HR confirmation required</strong>
              <p>
                Source-backed resume skills: {verifiedProfileSkills.join(', ')}.
                None of the configured technical requirements for {activeApplication?.job_title || 'this job'} were matched:
                {' '}{skillFitAssessments.map((item) => item.requirement).join(', ')}.
              </p>
              <p>
                This is a screening signal, not an automatic rejection. HR should inspect the original resume,
                projects and experience before deciding whether the candidate is suitable for this or another role.
              </p>
            </div>
          )}
          {roleAlignmentNeedsReview && (
            <div className="cp-role-fit-callout cp-role-fit-callout--review">
              <strong>Role alignment cannot be determined yet</strong>
              <p>
                The technical evidence is missing, incomplete or unverified. Do not treat this as a skills mismatch
                or rejection. Verify the original resume and rerun screening after the extraction/evidence issue is resolved.
              </p>
            </div>
          )}

          {result.job_fit_assessment && (
            <div className="cp-gemini-assessments">
              <div className="cp-fit-summary-panel">
                <h3>Gemini assessment — required skills</h3>
                {result.job_fit_assessment.skills.length ? (
                  <ul className="cp-requirement-list">
                    {result.job_fit_assessment.skills.map((item) => (
                      <li key={item.requirement}>
                        <div className="cp-requirement-heading">
                          <strong>{item.requirement}</strong>
                          <StatusPill value={item.status} />
                        </div>
                        <p>{item.rationale}</p>
                        {item.evidence?.length > 0 && <EvidenceQuotes quotes={item.evidence} />}
                      </li>
                    ))}
                  </ul>
                ) : <p className="cp-muted cp-small">No required skills were configured for Gemini assessment.</p>}
              </div>
              <div className="cp-fit-summary-panel">
                <h3>Gemini project assessment — five dimensions</h3>
                {result.job_fit_assessment.projects.length ? (
                  <ul className="cp-requirement-list">
                    {result.job_fit_assessment.projects.map((item) => (
                      <li key={item.requirement}>
                        <div className="cp-requirement-heading">
                          <strong>{item.requirement}</strong>
                          {PROJECT_DIMENSION_WEIGHTS[item.requirement] != null && (
                            <span className="cp-muted cp-small">{PROJECT_DIMENSION_WEIGHTS[item.requirement]}% of project score</span>
                          )}
                          <StatusPill value={item.status} />
                        </div>
                        <p>{item.rationale}</p>
                        {item.evidence?.length > 0 && <EvidenceQuotes quotes={item.evidence} />}
                      </li>
                    ))}
                  </ul>
                ) : <p className="cp-muted cp-small">No project requirements were configured for Gemini assessment.</p>}
              </div>
              <p className="cp-gemini-assessments__note">
                Project scoring is separate from technical-skills scoring. Python applies internal project importance weights of 25% role relevance, 25% individual contribution, 20% technical depth, 15% problem-solving and 15% outcomes, then applies the HR-configured Projects category weight. Match earns full credit, Partial earns half credit and No Match earns zero. Insufficient Evidence receives zero provisional credit and remains flagged for HR verification.
              </p>
            </div>
          )}

          <div className="cp-fit-summary-grid">
            <div className="cp-fit-summary-panel">
              <h3>Skills found in the resume</h3>
              {extractedSkills.length ? (
                <div className="cp-chip-list">
                  {extractedSkills.map((skill) => (
                    <span className="cp-chip cp-chip--success" key={skill}>{skill}</span>
                  ))}
                </div>
              ) : skillCategoryStatus === 'INVALID_EVIDENCE'
                ? <p className="cp-muted cp-small">Gemini returned skill evidence, but one or more citations failed source verification. No extracted skill is counted as verified; inspect the original resume.</p>
                : evidence?.skills == null
                  ? <p className="cp-muted cp-small">Technical skills could not be verified from the extracted resume. Check processing history and the original file.</p>
                  : <p className="cp-muted cp-small">No technical skills were stated in the readable resume text.</p>}
              {skillAssessmentAvailable ? (
                <p className="cp-fit-summary__hint">
                  {result.matched_skills?.length || 0} assessed match(es) · {result.missing_skills?.length || 0} assessed no-match(es).
                  {skillCategoryStatus === 'MANUAL_REVIEW' ? ' Some requirements remain unverified.' : ''}
                </p>
              ) : (
                <p className="cp-fit-summary__hint">
                  {skillCategoryStatus === 'INVALID_EVIDENCE'
                    ? 'Cannot assess skill matches: resume citation verification failed.'
                    : skillCategoryStatus === 'PENDING_EVIDENCE'
                      ? 'Cannot assess skill matches: resume evidence is not available yet.'
                      : 'No completed technical-skill assessment is available.'}
                </p>
              )}
            </div>

            <div className="cp-fit-summary-panel">
              <h3>Highest-scoring areas</h3>
              {fitStrengths.length ? (
                <ul className="cp-fit-summary-list">
                  {fitStrengths.map(({ key, label, category }) => (
                    <li key={key}>
                      <strong>{label} · {category?.score?.toFixed(1)}% score · {category?.weight}% weight · {category?.weighted_points?.toFixed(2)} points</strong>
                      <span>{category?.explanation}</span>
                    </li>
                  ))}
                </ul>
              ) : <p className="cp-muted cp-small">No positively weighted category has a verified score yet.</p>}
            </div>

            <div className="cp-fit-summary-panel">
              <h3>Areas HR should examine</h3>
              {result.missing_skills?.length || missingProjectRequirements.length || incompleteRequirements.length || fitGaps.length ? (
                <ul className="cp-fit-summary-list">
                  {result.missing_skills?.length > 0 && (
                    <li><strong>Missing required skills</strong><span>{result.missing_skills.join(', ')}</span></li>
                  )}
                  {missingProjectRequirements.length > 0 && (
                    <li><strong>Missing project requirements</strong><span>{missingProjectRequirements.map((item) => item.requirement).join(', ')}</span></li>
                  )}
                  {incompleteRequirements.length > 0 && (
                    <li><strong>Partial matches / evidence to verify</strong><span>{incompleteRequirements.map((item) => `${item.requirement} (${formatStatus(item.status)})`).join(', ')}</span></li>
                  )}
                  {fitGaps.map(({ key, label, category }) => (
                    <li key={key}>
                      <strong>{label} · {category?.score?.toFixed(1)}% score · {category?.weight}% weight · {category?.weighted_points?.toFixed(2)} points</strong>
                      <span>{category?.explanation}</span>
                    </li>
                  ))}
                </ul>
              ) : <p className="cp-muted cp-small">No category scored below 60% and no required skills are marked missing.</p>}
            </div>

            <div className="cp-fit-summary-panel">
              <h3>Experience and projects identified</h3>
              <p className="cp-fit-summary__hint">
                {experienceProfiles.length} experience record{experienceProfiles.length === 1 ? '' : 's'} · {projectProfiles.length} project{projectProfiles.length === 1 ? '' : 's'} found in the resume.
              </p>
              {experienceProfiles.slice(0, 3).map((position, index) => (
                <div className="cp-fit-record" key={`${position.role_title}-${index}`}>
                  <strong>{position.role_title}</strong>
                  <span>{formatStatus(position.experience_type || 'unknown')} · {[position.start_date, position.end_date].filter(Boolean).join(' – ') || 'Dates not stated'}</span>
                </div>
              ))}
              {projectProfiles.slice(0, 3).map((project, index) => (
                <div className="cp-fit-record" key={`${project.title}-${index}`}>
                  <strong>{project.title}</strong>
                  <span>{project.summary || 'Project details are available in the resume profile.'}</span>
                </div>
              ))}
              {evidence?.experience == null
                ? <p className="cp-muted cp-small">Experience extraction is unavailable or unverified.</p>
                : !experienceProfiles.length
                  ? <p className="cp-muted cp-small">No employment, internship or practical-experience records were stated in the readable resume.</p>
                  : null}
              {evidence?.projects == null
                ? <p className="cp-muted cp-small">Project extraction is unavailable or unverified.</p>
                : !projectProfiles.length
                  ? <p className="cp-muted cp-small">No project entries were stated in the readable resume.</p>
                  : null}
            </div>

            <div className="cp-fit-summary-panel">
              <h3>Education, certifications and location</h3>
              {educationProfiles.length ? educationProfiles.map((item, index) => (
                <div className="cp-fit-record" key={`${item.qualification}-${index}`}>
                  <strong>{item.qualification}</strong>
                  <span>{[item.field_of_study, item.institution, item.graduation_year].filter(Boolean).join(' · ')}</span>
                </div>
              )) : evidence?.education ? (
                <div className="cp-fit-record">
                  <strong>{evidence.education.qualification}</strong>
                  <span>{evidence.education.field_of_study || 'Field of study not stated'}</span>
                </div>
              ) : evidence?.education == null
                ? <p className="cp-muted cp-small">Education details could not be verified from the extracted resume.</p>
                : <p className="cp-muted cp-small">No education qualification was stated in the readable resume.</p>}
              {certificationProfiles.length ? certificationProfiles.map((item, index) => (
                <div className="cp-fit-record" key={`${item.name}-${index}`}>
                  <strong>{item.name}</strong>
                  <span>Certification identified in the resume</span>
                </div>
              )) : evidence?.certifications == null
                ? <p className="cp-muted cp-small">Certification extraction is unavailable or unverified.</p>
                : <p className="cp-muted cp-small">No earned certifications were stated in the readable resume.</p>}
              <div className="cp-fit-record">
                <strong>Resume location</strong>
                <span>{resumeLocation || (evidence?.location == null ? 'No verified location was extracted from the resume.' : 'No location was stated in the readable resume.')}</span>
              </div>
              <p className="cp-fit-summary__hint">Only source-backed resume details are shown. Required qualifications are scored separately against the approved JD.</p>
            </div>
            <p className="cp-fit-summary__hint cp-fit-summary__full-hint">Open the Resume Profile tab to inspect the original excerpts for every item.</p>
          </div>

          {manualReviewCategories.length > 0 && (
            <div className="cp-review-callout">
              <strong>Manual verification required — this is not a rejection.</strong>
              <p>These categories contain evidence that could not be validated automatically. The system has not treated that uncertainty as a confirmed skill or qualification.</p>
              <ul>
                {manualReviewCategories.map(({ key, label, category }) => (
                  <li key={key}><b>{label}:</b> {formatStatus(category?.evidence_status)}. Open Category-wise scoring for the detailed reason.</li>
                ))}
              </ul>
            </div>
          )}
          {(result?.evidence_validation_diagnostics?.length || 0) > 0 && (
            <details className="cp-review-callout cp-review-callout--details">
              <summary>Evidence validation details ({result?.evidence_validation_diagnostics?.length || 0})</summary>
              <p>These checks explain why a citation was accepted, corrected or withheld. Resume excerpts are not stored in this diagnostic list.</p>
              <ul>
                {result?.evidence_validation_diagnostics?.map((item, index) => (
                  <li key={`${item.category}-${item.requirement}-${item.quote_index ?? 'n'}-${index}`}>
                    <b>{item.requirement}:</b> {evidenceDiagnosticDescription(item)}
                    <span className="cp-evidence-source">
                      {formatStatus(item.category)} · {formatStatus(item.evidence_kind)}
                      {item.quote_index == null ? '' : ` · Quote ${item.quote_index + 1}`}
                      {item.action ? ` · ${formatStatus(item.action)}` : ''}
                    </span>
                  </li>
                ))}
              </ul>
            </details>
          )}
          {pendingEvidenceCategories.length > 0 && (
            <div className="cp-pending-callout">
              <strong>Evidence still needed</strong>
              <p>{pendingEvidenceCategories.map(({ label }) => label).join(', ')} could not be scored from the available evidence. HR should verify the missing information before relying on the overall result.</p>
            </div>
          )}
          <p className="cp-fit-summary__disclaimer">
            ATS scores support consistent screening; they do not decide who gets hired. HR should review the resume and make the final decision.
          </p>
        </>
      )}
    </section>
  );

  const renderSkillMatch = () => (
    <section className="cp-card">
      <SectionHeading icon={<Sparkles size={17} />} title="Skill match summary" description="Matched and missing skills from the approved screening criteria." />
      {result ? (
        skillAssessmentAvailable ? (
          <>
            <div className="cp-skill-groups">
              <div>
                <div className="cp-skill-group-heading cp-skill-group-heading--success"><CheckCircle2 size={16} /> Verified matches <b>{matchedSkillRequirements.length}</b></div>
                <div className="cp-chip-list">
                  {matchedSkillRequirements.length ? matchedSkillRequirements.map((skill) => <span className="cp-chip cp-chip--success" key={skill}>{skill}</span>) : <span className="cp-muted cp-small">No verified full matches.</span>}
                </div>
              </div>
              <div>
                <div className="cp-skill-group-heading cp-skill-group-heading--warning">Partial matches <b>{partialSkillRequirements.length}</b></div>
                <div className="cp-chip-list">
                  {partialSkillRequirements.length ? partialSkillRequirements.map((skill) => <span className="cp-chip cp-chip--warning" key={skill}>{skill}</span>) : <span className="cp-muted cp-small">No partial matches.</span>}
                </div>
              </div>
              <div>
                <div className="cp-skill-group-heading cp-skill-group-heading--danger"><XCircle size={16} /> No resume match <b>{missingSkillRequirements.length}</b></div>
                <div className="cp-chip-list">
                  {missingSkillRequirements.length ? missingSkillRequirements.map((skill) => <span className="cp-chip cp-chip--danger" key={skill}>{skill}</span>) : <span className="cp-muted cp-small">No verified no-matches.</span>}
                </div>
              </div>
              {hasRequirementLevelSkillAssessments && (
                <div>
                  <div className="cp-skill-group-heading cp-skill-group-heading--review">Needs HR verification <b>{unresolvedSkillRequirements.length}</b></div>
                  <div className="cp-chip-list">
                    {unresolvedSkillRequirements.length ? unresolvedSkillRequirements.map((skill) => <span className="cp-chip cp-chip--review" key={skill}>{skill}</span>) : <span className="cp-muted cp-small">No unresolved requirements.</span>}
                  </div>
                </div>
              )}
            </div>
            {hasRequirementLevelSkillAssessments && unresolvedSkillRequirements.length > 0 && (
              <div className="cp-pending-callout">
                <p>These unresolved requirements are not counted as matches or no-matches. HR must verify their resume evidence.</p>
              </div>
            )}
          </>
        ) : (
          <div className="cp-role-fit-callout cp-role-fit-callout--review">
            <strong>
              {skillCategoryStatus === 'INVALID_EVIDENCE'
                ? 'Cannot assess — citation verification failed'
                : skillCategoryStatus === 'PENDING_EVIDENCE'
                  ? 'Cannot assess — resume evidence is pending'
                  : 'Technical-skill assessment is unavailable'}
            </strong>
            <p>
              No matched/missing counts have been produced. HR should verify the original resume and processing history before treating any skill as present or absent.
            </p>
          </div>
        )
      ) : <p className="cp-muted">Skill comparison will appear after ATS screening.</p>}
    </section>
  );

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
              {evidence.skills === null && breakdown.skills?.evidence_status === 'INVALID_EVIDENCE'
                ? <p className="cp-muted cp-small">Skill evidence was returned, but its citations failed verification against the original resume. No skill claims are treated as verified.</p>
                : evidence.skills === null
                  ? <p className="cp-muted cp-small">Skill extraction is unavailable. Review the processing history and original document.</p>
                  : evidence.skills?.length ? (
                <div className="cp-evidence-items">
                  {evidence.skills.map((item, index) => (
                    <details className="cp-evidence-item" key={`${item.name}-${index}`}>
                      <summary><span>{item.name}</span><span>{item.evidence?.length || 0} source excerpts</span></summary>
                      <EvidenceQuotes quotes={item.evidence} />
                    </details>
                  ))}
                </div>
              ) : <p className="cp-muted cp-small">{skillFitAssessments.length > 0
                ? 'No profile-level skill entries passed source verification. Requirement-level outcomes remain available in Skill match summary.'
                : 'No technical skills were found in the readable resume.'}</p>}
            </EvidenceCategory>

            <EvidenceCategory title="Relevant experience" count={evidence.experience?.positions?.length ?? 0}>
              {!evidence.experience && breakdown.experience?.evidence_status === 'INVALID_EVIDENCE'
                ? <p className="cp-muted cp-small">Experience details were returned, but one or more role citations failed verification. No experience facts are treated as verified.</p>
                : !evidence.experience
                  ? <p className="cp-muted cp-small">Experience extraction is unavailable. Review the processing history and original document.</p>
                  : (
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
              {!evidence.education && breakdown.education?.evidence_status === 'INVALID_EVIDENCE'
                ? <p className="cp-muted cp-small">Education details were returned, but their citations failed verification. No qualification is treated as verified.</p>
                : !evidence.education
                  ? <p className="cp-muted cp-small">Education extraction is unavailable. Review the processing history and original document.</p>
                  : (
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
              {evidence.projects === null && breakdown.projects?.evidence_status === 'INVALID_EVIDENCE'
                ? <p className="cp-muted cp-small">Project details were returned, but citations failed verification against the project records. No project claims are treated as verified.</p>
                : evidence.projects === null
                  ? <p className="cp-muted cp-small">Project extraction is unavailable. Review the processing history and original document.</p>
                  : evidence.projects?.length ? evidence.projects.map((project, index) => (
                <div className="cp-resume-record" key={`${project.title}-${index}`}>
                  <strong>{project.title}</strong>
                  {project.summary && <p>{project.summary}</p>}
                  <EvidenceQuotes quotes={project.evidence} />
                </div>
              )) : <p className="cp-muted cp-small">No projects were found.</p>}
            </EvidenceCategory>

            <EvidenceCategory title="Certifications" count={evidence.certifications?.length ?? 0}>
              {evidence.certifications === null && breakdown.certifications?.evidence_status === 'INVALID_EVIDENCE'
                ? <p className="cp-muted cp-small">Certification entries were returned, but their citations failed verification. No credentials are treated as verified.</p>
                : evidence.certifications === null
                  ? <p className="cp-muted cp-small">Certification extraction is unavailable. Review the processing history and original document.</p>
                  : evidence.certifications?.length ? evidence.certifications.map((item, index) => (
                <div className="cp-resume-record" key={`${item.name}-${index}`}>
                  <strong>{item.name}</strong>
                  <EvidenceQuotes quotes={item.evidence} />
                </div>
              )) : <p className="cp-muted cp-small">No earned certifications were found.</p>}
            </EvidenceCategory>

            <EvidenceCategory title="Location" count={evidence.location ? 1 : 0}>
              {evidence.location ? <><strong>{evidence.location.location}</strong><EvidenceQuotes quotes={evidence.location.evidence} /></>
                : breakdown.location?.evidence_status === 'INVALID_EVIDENCE'
                  ? <p className="cp-muted cp-small">A location was returned, but its citation failed verification. No resume location is treated as verified.</p>
                  : <p className="cp-muted cp-small">Location extraction is unavailable or no explicit location was stated; check the category status for the distinction.</p>}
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
      {suggestedDecisionReason && (
        <div className="cp-decision-summary">
          <strong>Suggested HR decision summary</strong>
          <p>{suggestedDecisionReason}</p>
          <span>Generated only from verified screening evidence. Review and edit the reason before submitting.</span>
        </div>
      )}
      {result?.screening_status === 'MANUAL_REVIEW' && !suggestedDecisionReason && (
        <div className="cp-decision-summary cp-decision-summary--review">
          <strong>Manual verification required</strong>
          <p>The ATS cannot produce a reliable rejection summary because one or more weighted evidence categories are unverified. Review the original resume and enter your own reason if you decide to reject.</p>
        </div>
      )}
      <label className="cp-field-label" htmlFor="decision-reason">Decision notes <span>Required for rejection unless a verified summary is available</span></label>
      <textarea
        id="decision-reason"
        className="cp-textarea"
        rows={3}
        value={decisionReason}
        onChange={(event) => setDecisionReason(event.target.value)}
        placeholder="Record the HR decision rationale…"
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
        {renderScoreSummary()}
        {renderCandidateFitSummary()}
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
      {activeTab === 'screening' && <div className="cp-section-stack">{renderScoreSummary()}{renderCandidateFitSummary()}{renderCategoryScoring()}{renderSkillMatch()}</div>}
      {activeTab === 'resume' && renderResumeProfile()}
      {activeTab === 'history' && renderHistory()}
      {activeTab === 'assessments' && renderAssessments()}
    </div>
  );
}
