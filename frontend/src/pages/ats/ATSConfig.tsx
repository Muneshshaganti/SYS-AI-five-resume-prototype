import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';
import './ATSConfig.css';

const DEFAULT_WEIGHTS = {
  skills: 35,
  experience: 25,
  education: 10,
  projects: 20,
  certifications: 5,
  location: 5,
};

type WeightKey = keyof typeof DEFAULT_WEIGHTS;
type RecruitmentProfile =
  | 'general_technical'
  | 'fresher_internship'
  | 'junior_developer'
  | 'experienced_developer'
  | 'custom';
type PresetProfile = Exclude<RecruitmentProfile, 'custom'>;
type ProfilePreset = {
  label: string;
  description: string;
  weights: Record<WeightKey, number>;
};

const PROFILE_PRESETS: Record<PresetProfile, ProfilePreset> = {
  general_technical: {
    label: 'General technical recruitment',
    description: 'Balanced scoring for technical roles when the hiring level is mixed or not yet specified.',
    weights: { skills: 35, experience: 25, education: 10, projects: 20, certifications: 5, location: 5 },
  },
  fresher_internship: {
    label: 'Fresher / Internship',
    description: 'Prioritizes skills and projects while counting relevant internships, apprenticeships, and trainee roles. Location is scored for on-site or hybrid jobs; no full-time history is required.',
    weights: { skills: 35, experience: 10, education: 15, projects: 25, certifications: 5, location: 10 },
  },
  junior_developer: {
    label: 'Junior developer',
    description: 'Balances skills, early-career experience, and project work.',
    weights: { skills: 35, experience: 20, education: 10, projects: 25, certifications: 5, location: 5 },
  },
  experienced_developer: {
    label: 'Experienced developer',
    description: 'Gives greater weight to relevant professional experience and technical skills.',
    weights: { skills: 35, experience: 30, education: 10, projects: 15, certifications: 5, location: 5 },
  },
};

const PRESET_ENTRIES = Object.entries(PROFILE_PRESETS) as [PresetProfile, ProfilePreset][];

const EXPERIENCE_TYPE_OPTIONS = [
  ['employment', 'Employment'],
  ['internship', 'Internship'],
  ['apprenticeship', 'Apprenticeship'],
  ['trainee', 'Trainee role'],
  ['freelance', 'Freelance'],
  ['contract', 'Contract'],
  ['training', 'Practical training'],
  ['volunteer', 'Volunteer work'],
] as const;

const DEFAULT_COUNTED_EXPERIENCE_TYPES = [
  'employment', 'internship', 'apprenticeship', 'trainee', 'freelance', 'contract',
];
const inferRecruitmentProfile = (
  savedProfile: unknown,
  weights: Record<WeightKey, number>,
): RecruitmentProfile => {
  if (typeof savedProfile === 'string' && savedProfile in PROFILE_PRESETS) {
    return savedProfile as PresetProfile;
  }
  const match = PRESET_ENTRIES.find(([, preset]) =>
    (Object.keys(DEFAULT_WEIGHTS) as WeightKey[]).every((key) => Number(weights[key]) === preset.weights[key]),
  );
  return match?.[0] || 'custom';
};
type JobOption = {
  id: number | string;
  title: string;
  status?: string;
  employment_type?: string;
  department?: string;
  description?: string | null;
  location?: string | null;
  experience_min?: number | null;
  experience_max?: number | null;
  education?: string | null;
  skills?: Array<{ name?: string } | string>;
};
type ApprovedJD = { role: string; version_number: string | number; content: string; approved_at?: string };
type JDDraft = { role: string; version_number: string | number; content: string; status: 'draft' };

const splitList = (value: string) => value.split(',').map((item) => item.trim()).filter(Boolean);
const listValue = (value: unknown) => Array.isArray(value)
  ? value.map((item: any) => typeof item === 'string' ? item : item?.name).filter(Boolean).join(', ')
  : '';
const formatSkills = (value: unknown) => Array.isArray(value)
  ? value.map((item: any) => `${item?.name || ''} | ${(item?.aliases || []).join(', ')} | ${item?.importance ?? 1}`).join('\n')
  : '';
const parseSkills = (value: string) => value.split('\n').map((line) => line.trim()).filter(Boolean).map((line) => {
  const [rawName, rawAliases = '', rawImportance = '1'] = line.split('|');
  const name = rawName.trim();
  const importance = Number(rawImportance.trim() || '1');
  return { name, aliases: splitList(rawAliases), importance };
}).filter((item) => item.name);
const JD_ROLES = [
  ['devops_engineer_intern', 'DevOps Engineer Intern'],
  ['manual_automation_testing_intern', 'Manual & Automation Testing Intern'],
  ['java_developer', 'Java Developer (General)'],
  ['java_developer_intern', 'Java Developer Intern'],
  ['ui_ux_designer_intern', 'UI/UX Designer Intern'],
  ['ai_tester_intern', 'AI Tester Intern'],
];

const normalizeRoleFamily = (value: string) => value
  .toLowerCase()
  .replace(/\b(intern|internship|fresher|graduate|junior|senior|lead|architect|general)\b/g, ' ')
  .replace(/[^a-z0-9]+/g, ' ')
  .trim()
  .replace(/\s+/g, ' ');

const roleLevel = (value: string) => {
  const normalized = value.toLowerCase();
  if (/\b(intern|internship)\b/.test(normalized)) return 'internship';
  if (/\b(fresher|graduate|entry level)\b/.test(normalized)) return 'fresher';
  if (/\bjunior\b/.test(normalized)) return 'junior';
  if (/\bsenior\b/.test(normalized)) return 'senior';
  if (/\b(lead|architect)\b/.test(normalized)) return 'lead';
  return 'unspecified';
};

const suggestJdRole = (job?: JobOption): string => {
  const descriptor = [job?.title, job?.employment_type].filter(Boolean).join(' ').toLowerCase();
  if (/\bjava\b/.test(descriptor)) {
    return /\b(intern|internship)\b/.test(descriptor) ? 'java_developer_intern' : 'java_developer';
  }
  if (/\bdevops?\b/.test(descriptor)) return 'devops_engineer_intern';
  if (/\b(ai tester|ai testing)\b/.test(descriptor)) return 'ai_tester_intern';
  if (/\b(manual|automation)\b/.test(descriptor)) return 'manual_automation_testing_intern';
  if (/\bui\s*\/?\s*ux\b/.test(descriptor)) return 'ui_ux_designer_intern';
  return '';
};

const phraseInJd = (text: string, phrase: string) => {
  const escaped = phrase.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  return Boolean(escaped) && new RegExp('(^|[^A-Za-z0-9])' + escaped + '($|[^A-Za-z0-9])', 'i').test(text);
};

const extractJdLabelValue = (content: string, labels: string[]): string => {
  const labelPattern = new RegExp(
    '^\\s*(?:[-*•]\\s*)?(?:' + labels.join('|') + ')\\s*[:：]\\s*(.*)

const makeJdDraftContent = (job: JobOption, values: {
  requiredSkills: string;
  minimumExperience: string;
  minimumPracticalExperienceMonths: string;
  minimumEducation: string;
  educationFields: string;
  projectKeywords: string;
  requiredCertifications: string;
  allowedLocations: string;
  remoteAllowed: boolean;
}) => {
  const skillNames = parseSkills(values.requiredSkills).map((item) => item.name);
  const lines = [
    'Job title: ' + job.title,
    job.department ? 'Department: ' + job.department : '',
    job.employment_type ? 'Employment type: ' + job.employment_type : '',
    job.location ? 'Job location: ' + job.location : '',
    job.experience_min != null ? 'Experience range: ' + job.experience_min + (job.experience_max != null ? ' to ' + job.experience_max : '+') + ' years' : '',
    job.education ? 'Education: ' + job.education : '',
    '',
    'Job description:',
    (job.description || '').trim(),
    '',
    'Structured screening criteria for HR review:',
    skillNames.length ? 'Required skills: ' + skillNames.join(', ') : '',
    values.minimumExperience.trim() ? (Number(values.minimumExperience) === 0 ? 'Minimum relevant experience: 0 years; relevant internships, apprenticeships, and trainee roles are accepted.' : 'Minimum relevant experience: ' + values.minimumExperience.trim() + '+ years; related internships and contract roles count where relevant.') : '',
    values.minimumPracticalExperienceMonths.trim()
      ? 'Relevant practical experience: internships, apprenticeships, trainee roles or other HR-approved hands-on work; target ' + values.minimumPracticalExperienceMonths.trim() + ' months.'
      : '',
    values.minimumEducation.trim() ? 'Minimum qualification: ' + values.minimumEducation.trim() : '',
    splitList(values.educationFields).length ? 'Relevant education fields: ' + splitList(values.educationFields).join(', ') : '',
    splitList(values.projectKeywords).length ? 'Relevant project requirements: ' + splitList(values.projectKeywords).join(', ') : '',
    splitList(values.requiredCertifications).length ? 'Required certifications: ' + splitList(values.requiredCertifications).join(', ') : '',
    values.remoteAllowed ? 'Work arrangement: Remote.' : (splitList(values.allowedLocations).length ? 'Allowed work locations: ' + splitList(values.allowedLocations).join(', ') : ''),
  ].filter((line) => line !== '');
  return lines.join('\n');
};

export default function ATSConfig() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const queryJobId = searchParams.get('jobId') || '';
  const [jobs, setJobs] = useState<JobOption[]>([]);
  const [selectedJobId, setSelectedJobId] = useState(queryJobId);
  const [jobsLoading, setJobsLoading] = useState(true);
  const [loadingConfig, setLoadingConfig] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [configured, setConfigured] = useState(false);
  const [jdRole, setJdRole] = useState('');
  const [approvedJD, setApprovedJD] = useState<ApprovedJD | null>(null);
  const [jdLoading, setJdLoading] = useState(false);
  const [jdLoadError, setJdLoadError] = useState('');
  const [jdNotFound, setJdNotFound] = useState(false);
  const [jdDraft, setJdDraft] = useState<JDDraft | null>(null);
  const [jdDraftCreating, setJdDraftCreating] = useState(false);
  const [jdDraftApproving, setJdDraftApproving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const autoAppliedJdRef = useRef('');

  const [weights, setWeights] = useState<Record<WeightKey, number>>({ ...DEFAULT_WEIGHTS });
  const [recruitmentProfile, setRecruitmentProfile] = useState<RecruitmentProfile>('general_technical');
  const [minimumScore, setMinimumScore] = useState(60);
  const [strongMatchScore, setStrongMatchScore] = useState(80);
  const [minimumCoverage, setMinimumCoverage] = useState(80);
  const [requiredSkills, setRequiredSkills] = useState('');
  const [minimumExperience, setMinimumExperience] = useState('');
  const [minimumPracticalExperienceMonths, setMinimumPracticalExperienceMonths] = useState('');
  const [experienceRequired, setExperienceRequired] = useState(false);
  const [countedExperienceTypes, setCountedExperienceTypes] = useState<string[]>([...DEFAULT_COUNTED_EXPERIENCE_TYPES]);
  const [minimumEducation, setMinimumEducation] = useState('');
  const [educationFields, setEducationFields] = useState('');
  const [projectKeywords, setProjectKeywords] = useState('');
  const [requiredCertifications, setRequiredCertifications] = useState('');
  const [allowedLocations, setAllowedLocations] = useState('');
  const [remoteAllowed, setRemoteAllowed] = useState(false);

  const selectedJob = jobs.find((job) => String(job.id) === selectedJobId);
  const selectedJdLabel = JD_ROLES.find(([value]) => value === jdRole)?.[1] || '';
  const suggestedJdRole = suggestJdRole(selectedJob);
  const suggestedJdLabel = JD_ROLES.find(([value]) => value === suggestedJdRole)?.[1] || '';
  const jobRoleDescriptor = [selectedJob?.title, selectedJob?.employment_type].filter(Boolean).join(' ');
  const jdRoleMismatch = Boolean(
    selectedJob
      && jdRole
      && selectedJdLabel
      && (
        normalizeRoleFamily(selectedJob.title) !== normalizeRoleFamily(selectedJdLabel)
        || roleLevel(jobRoleDescriptor) !== roleLevel(selectedJdLabel)
      ),
  );

  useEffect(() => {
    let active = true;
    api.get('/jobs/')
      .then((response) => {
        const rows = response.data?.jobs || response.data?.items || [];
        if (!active) return;
        setJobs(rows);
        const initial = rows.some((job: JobOption) => String(job.id) === queryJobId)
          ? queryJobId
          : String(rows[0]?.id || '');
        setSelectedJobId(initial);
      })
      .catch((error) => {
        console.error('Failed to load jobs for ATS configuration', error);
        if (active) setLoadError('Jobs could not be loaded. Check your API connection and permissions.');
      })
      .finally(() => { if (active) setJobsLoading(false); });
    return () => { active = false; };
  }, [queryJobId]);

  useEffect(() => {
    if (!selectedJobId) return;
    let active = true;
    setLoadingConfig(true);
    setLoadError('');
    setConfigured(false);
    autoAppliedJdRef.current = '';
    setJdRole('');
    setApprovedJD(null);
    setSaveError('');
    api.get('/jobs/' + encodeURIComponent(selectedJobId) + '/ats-config')
      .then((response) => {
        if (!active) return;
        const config = response.data || {};
        setConfigured(Boolean(config.configured));
        setJdRole(config.criteria?.jd_role || suggestJdRole(selectedJob));
        setJdDraft(null);
        const loadedWeights = { ...DEFAULT_WEIGHTS, ...(config.weights || {}) } as Record<WeightKey, number>;
        const loadedProfile = inferRecruitmentProfile(config.recruitment_profile, loadedWeights);
        const legacyFresherPreset = loadedProfile === 'fresher_internship'
          && config.criteria?.minimum_relevant_experience_months == null
          && Number(loadedWeights.experience) === 0;
        setWeights(legacyFresherPreset ? { ...PROFILE_PRESETS.fresher_internship.weights } : loadedWeights);
        setRecruitmentProfile(loadedProfile);
        setMinimumScore(Number(config.thresholds?.minimum_score ?? 60));
        setStrongMatchScore(Number(config.thresholds?.strong_match_score ?? 80));
        setMinimumCoverage(Number(config.thresholds?.minimum_evidence_coverage ?? 80));
        const criteria = config.criteria || {};
        setRequiredSkills(formatSkills(criteria.required_skills));
        setMinimumExperience(
          legacyFresherPreset || criteria.minimum_experience_years == null
            ? ''
            : String(criteria.minimum_experience_years),
        );
        setMinimumPracticalExperienceMonths(
          criteria.minimum_relevant_experience_months == null
            ? (legacyFresherPreset ? '3' : '')
            : String(criteria.minimum_relevant_experience_months),
        );
        setExperienceRequired(Boolean(criteria.experience_required));
        setCountedExperienceTypes(
          Array.isArray(criteria.counted_experience_types)
            ? criteria.counted_experience_types
            : [...DEFAULT_COUNTED_EXPERIENCE_TYPES],
        );
        setMinimumEducation(criteria.minimum_education_level || '');
        setEducationFields(listValue(criteria.relevant_education_fields));
        setProjectKeywords(listValue(criteria.project_keywords));
        setRequiredCertifications(listValue(criteria.required_certifications));
        setAllowedLocations(listValue(criteria.allowed_locations?.length ? criteria.allowed_locations : (criteria.location ? [criteria.location] : (selectedJob?.location ? [selectedJob.location] : []))));
        setRemoteAllowed(Boolean(criteria.remote_allowed));
      })
      .catch((error) => {
        console.error('Failed to load ATS configuration', error);
        if (active) setLoadError('Saved ATS configuration could not be loaded.');
      })
      .finally(() => { if (active) setLoadingConfig(false); });
    return () => { active = false; };
  }, [selectedJobId, selectedJob]);

  useEffect(() => {
    if (!jdRole) {
      setApprovedJD(null);
      setJdLoadError('');
      setJdNotFound(false);
      setJdLoading(false);
      return;
    }
    let active = true;
    setJdLoading(true);
    setApprovedJD(null);
    setJdNotFound(false);
    setJdLoadError('');
    api.get('/jds/' + encodeURIComponent(jdRole) + '/latest-approved')
      .then((response) => {
        if (!active) return;
        const jd = response.data;
        if (jd?.status !== 'approved' || typeof jd?.content !== 'string' || !jd.content.trim()) {
          setJdLoadError('No approved JD version with content exists for this role. Create and approve a JD before saving ATS configuration.');
          setApprovedJD(null);
        } else {
          setApprovedJD(jd);
        }
      })
      .catch((error) => {
        console.error('Failed to load approved JD preview', error);
        if (active) {
          setApprovedJD(null);
          setJdNotFound(error?.response?.status === 404);
          setJdLoadError(error?.response?.data?.detail || 'The latest approved JD could not be loaded. Check HR Admin access and the JD service.');
        }
      })
      .finally(() => { if (active) setJdLoading(false); });
    return () => { active = false; };
  }, [jdRole]);

  useEffect(() => {
    if (loadingConfig || configured || !approvedJD?.content || !selectedJob) return;
    const sourceKey = [selectedJobId, jdRole, approvedJD.version_number].join(':');
    if (autoAppliedJdRef.current === sourceKey) return;

    const extracted = parseApprovedJdCriteria(approvedJD.content, selectedJob);
    setRequiredSkills(extracted.requiredSkills);
    setMinimumExperience(extracted.minimumExperience);
    setMinimumPracticalExperienceMonths(extracted.minimumPracticalExperienceMonths);
    setExperienceRequired(extracted.experienceRequired);
    setCountedExperienceTypes(extracted.countedExperienceTypes);
    setMinimumEducation(extracted.minimumEducation);
    setEducationFields(extracted.educationFields);
    setProjectKeywords(extracted.projectKeywords);
    setRequiredCertifications(extracted.requiredCertifications);
    setAllowedLocations(extracted.allowedLocations);
    setRemoteAllowed(extracted.remoteAllowed);

    const activeKeys: WeightKey[] = [];
    if (parseSkills(extracted.requiredSkills).length) activeKeys.push('skills');
    if (extracted.minimumExperience || extracted.minimumPracticalExperienceMonths) activeKeys.push('experience');
    if (extracted.minimumEducation || extracted.educationFields) activeKeys.push('education');
    if (extracted.projectKeywords) activeKeys.push('projects');
    if (extracted.requiredCertifications) activeKeys.push('certifications');
    if (extracted.allowedLocations && !extracted.remoteAllowed) activeKeys.push('location');

    const redistributed = redistributeWeightsForCriteria(weights, activeKeys);
    const removedWeightedCategories = (Object.keys(DEFAULT_WEIGHTS) as WeightKey[])
      .some((key) => !activeKeys.includes(key) && Number(weights[key]) > 0);
    if (activeKeys.length && removedWeightedCategories) {
      setWeights(redistributed);
      setRecruitmentProfile('custom');
    }
    autoAppliedJdRef.current = sourceKey;
  }, [approvedJD, configured, loadingConfig, selectedJob, selectedJobId, jdRole, weights]);

  const totalWeight = useMemo(
    () => Object.values(weights).reduce((total, value) => total + Number(value || 0), 0),
    [weights],
  );
  const criterionCategories: Array<{ key: WeightKey; configured: boolean; weight: number; label: string }> = [
    { key: 'skills', configured: parseSkills(requiredSkills).length > 0, weight: weights.skills, label: 'Technical Skills' },
    { key: 'experience', configured: minimumExperience.trim() !== '' || minimumPracticalExperienceMonths.trim() !== '', weight: weights.experience, label: 'Relevant Experience' },
    { key: 'education', configured: Boolean(minimumEducation.trim() || educationFields.trim()), weight: weights.education, label: 'Education' },
    { key: 'projects', configured: projectKeywords.trim() !== '', weight: weights.projects, label: 'Projects' },
    { key: 'certifications', configured: requiredCertifications.trim() !== '', weight: weights.certifications, label: 'Certifications' },
    { key: 'location', configured: Boolean(allowedLocations.trim()) && !remoteAllowed, weight: weights.location, label: 'Location' },
  ];
  const zeroWeightCriteria = criterionCategories.filter((item) => item.configured && item.weight === 0);
  const unusedWeightCategories = criterionCategories.filter((item) => !item.configured && item.weight > 0);
  const hasWeightedCriterion = criterionCategories.some((item) => item.configured && item.weight > 0);
  const jdRequirementGaps = (() => {
    if (!approvedJD?.content || jdRoleMismatch) return [] as string[];
    const gaps: string[] = [];
    if (weights.skills > 0) {
      parseSkills(requiredSkills).forEach((item) => {
        if (!phraseInJd(approvedJD.content, item.name)) gaps.push('Skill: ' + item.name);
      });
    }
    if (weights.experience > 0 && minimumExperience.trim()) {
      const number = Number(minimumExperience);
      const yearPattern = new RegExp('(^|[^0-9])' + number + '\\s*\\+?\\s*(years?|yrs?)(?=$|[^A-Za-z])', 'i');
      const months = number * 12;
      const monthPattern = new RegExp('(^|[^0-9])' + months + '\\s*\\+?\\s*(months?|mos?)(?=$|[^A-Za-z])', 'i');
      const zeroMonthRange = number === 0 && /(^|[^0-9])0\s*(?:-|–|—|to)\s*\d+(?:\.\d+)?\s*(months?|mos?)(?=$|[^A-Za-z])/i.test(approvedJD.content);
      const entryLevel = number === 0 && /\b(fresher|intern|internship|entry[- ]level|no prior experience)\b/i.test(approvedJD.content);
      if (!yearPattern.test(approvedJD.content) && !monthPattern.test(approvedJD.content) && !zeroMonthRange && !entryLevel) {
        gaps.push('Experience: ' + minimumExperience + ' years (or an equivalent month-based/entry-level requirement)');
      }
    }
    if (weights.experience > 0 && minimumPracticalExperienceMonths.trim()) {
      const months = Number(minimumPracticalExperienceMonths);
      const monthPattern = new RegExp('(^|[^0-9])' + months + '\\s*\\+?\\s*(months?|mos?)(?=$|[^A-Za-z])', 'i');
      const practicalTerms = /\\b(intern(?:ship)?|trainee|apprentice(?:ship)?|practical experience|relevant experience)\\b/i;
      if (!monthPattern.test(approvedJD.content)) gaps.push('Experience: ' + months + ' months of relevant practical experience');
      if (!practicalTerms.test(approvedJD.content)) gaps.push('Experience: internships, apprenticeships, trainee roles or practical experience');
    }
    if (weights.education > 0) {
      if (minimumEducation.trim() && !phraseInJd(approvedJD.content, minimumEducation.trim())) gaps.push('Qualification: ' + minimumEducation.trim());
      splitList(educationFields).forEach((item) => {
        if (!phraseInJd(approvedJD.content, item)) gaps.push('Education field: ' + item);
      });
    }
    if (weights.projects > 0) splitList(projectKeywords).forEach((item) => {
      if (!phraseInJd(approvedJD.content, item)) gaps.push('Project: ' + item);
    });
    if (weights.certifications > 0) splitList(requiredCertifications).forEach((item) => {
      if (!phraseInJd(approvedJD.content, item)) gaps.push('Certification: ' + item);
    });
    if (weights.location > 0 && !remoteAllowed) splitList(allowedLocations).forEach((item) => {
      if (!phraseInJd(approvedJD.content, item)) gaps.push('Location: ' + item);
    });
    if (remoteAllowed && weights.location > 0) gaps.push('Remote roles must use 0% Location weight.');
    return gaps;
  })();
  const minimumExperienceValid = minimumExperience.trim() === ''
    || (Number.isFinite(Number(minimumExperience)) && Number(minimumExperience) >= 0 && Number(minimumExperience) <= 60);
  const minimumPracticalExperienceValid = minimumPracticalExperienceMonths.trim() === ''
    || (Number.isFinite(Number(minimumPracticalExperienceMonths))
      && Number(minimumPracticalExperienceMonths) >= 0
      && Number(minimumPracticalExperienceMonths) <= 720);
  const validationErrors = (() => {
    const errors: string[] = [];
    if (loadError) errors.push(loadError);
    if (!selectedJobId) errors.push('Select a job opening.');
    if (jobsLoading || loadingConfig) errors.push('Wait until the saved job configuration has finished loading.');
    if (!jdRole) errors.push('Select the approved Job Description role.');
    if (jdRoleMismatch) {
      errors.push('The selected JD template does not match this job. Switch to ' + (suggestedJdLabel || 'a matching role and seniority template') + ' before saving.');
    }
    if (jdLoading) errors.push('Wait until the approved Job Description finishes loading.');
    if (jdLoadError) errors.push(jdLoadError);
    if (jdRole && !approvedJD && !jdLoading && !jdLoadError) errors.push('An approved Job Description with content is required.');
    if (!Object.values(weights).every((value) => Number.isFinite(value) && value >= 0 && value <= 100)) {
      errors.push('Every category weight must be between 0 and 100.');
    }
    if (Math.abs(totalWeight - 100) >= 0.0001) errors.push('Category weights must total exactly 100%.');
    if (!minimumExperienceValid) errors.push('Minimum professional experience must be between 0 and 60 years.');
    if (!minimumPracticalExperienceValid) errors.push('Minimum practical experience must be between 0 and 720 months.');
    if (minimumPracticalExperienceMonths.trim() && countedExperienceTypes.length === 0) {
      errors.push('Select at least one practical experience type to include in scoring.');
    }
    if (minimumExperience.trim() && minimumPracticalExperienceMonths.trim()) {
      errors.push('Use either professional experience in years or practical experience in months, not both.');
    }
    if (minimumScore < 0 || minimumScore > 100) errors.push('Minimum screening score must be between 0 and 100.');
    if (strongMatchScore < minimumScore || strongMatchScore > 100) errors.push('Strong match score must be at least the minimum screening score and no more than 100.');
    if (minimumCoverage < 0 || minimumCoverage > 100) errors.push('Minimum evidence coverage must be between 0 and 100.');
    if (!hasWeightedCriterion) errors.push('Configure at least one requirement with a positive scoring weight.');
    if (!criterionCategories.some((item) => item.configured)) errors.push('Add at least one job-specific requirement.');
    if (unusedWeightCategories.length) {
      errors.push('Every positive weight must have an active requirement. Add requirements for ' + unusedWeightCategories.map((item) => item.label).join(', ') + ', or rebalance the weights across configured categories.');
    }
    if (jdRequirementGaps.length) {
      errors.push('The approved JD does not contain these active scoring requirements: ' + jdRequirementGaps.join('; ') + '. Update the approved JD or remove these requirements before saving.');
    }
    if (!parseSkills(requiredSkills).every((item) => Number.isInteger(item.importance) && item.importance >= 1 && item.importance <= 5)) {
      errors.push('Each skill importance must be a whole number from 1 to 5.');
    }
    return errors;
  })();
  const valid = validationErrors.length === 0;
  const readinessRows = criterionCategories.map((item) => {
    const prefixes: Record<WeightKey, string[]> = {
      skills: ['Skill:'],
      experience: ['Experience:'],
      education: ['Qualification:', 'Education field:'],
      projects: ['Project:'],
      certifications: ['Certification:'],
      location: ['Location:'],
    };
    const gaps = jdRequirementGaps.filter((gap) => prefixes[item.key].some((prefix) => gap.startsWith(prefix)));
    const configuredRequirements: Record<WeightKey, string> = {
      skills: parseSkills(requiredSkills).map((skill) => skill.name + ' (importance ' + skill.importance + ')').join(', '),
      experience: minimumExperience.trim()
        ? minimumExperience.trim() + ' professional years minimum'
        : minimumPracticalExperienceMonths.trim()
          ? minimumPracticalExperienceMonths.trim() + ' months of relevant practical experience; optional unless marked required'
          : '',
      education: [minimumEducation.trim(), ...splitList(educationFields)].filter(Boolean).join('; '),
      projects: splitList(projectKeywords).join(', '),
      certifications: splitList(requiredCertifications).join(', '),
      location: remoteAllowed ? 'Remote — excluded from scoring' : splitList(allowedLocations).join(', '),
    };
    let status = 'Ready';
    let detail = 'Configured requirement is present in the selected approved JD.';
    let tone = 'ready';
    if (item.weight === 0) {
      status = 'Not scored';
      detail = item.configured ? 'Requirement is retained as evidence context but has 0% scoring weight.' : 'This category is inactive at 0% weight.';
      tone = 'inactive';
    } else if (!item.configured) {
      status = 'Requirement missing';
      detail = 'Add a real job requirement or explicitly rebalance this category to 0%.';
      tone = 'blocked';
    } else if (jdRoleMismatch) {
      status = 'Wrong JD role';
      detail = 'The job and selected JD template have different role or seniority levels.';
      tone = 'blocked';
    } else if (jdLoading) {
      status = 'Checking JD';
      detail = 'Waiting for the approved JD content to load.';
      tone = 'pending';
    } else if (!approvedJD) {
      status = 'Approved JD required';
      detail = 'Create and approve a JD version for this role before saving.';
      tone = 'blocked';
    } else if (gaps.length) {
      status = gaps.length + ' JD mismatch' + (gaps.length === 1 ? '' : 'es');
      detail = gaps.join('; ');
      tone = 'blocked';
    }
    return { ...item, status, detail, tone, requirementSummary: configuredRequirements[item.key] || (item.weight > 0 ? 'No requirement entered' : 'Not configured') };
  });
  const readinessIssueCount = validationErrors.length;
  const canAttemptSave = Boolean(selectedJobId) && !jobsLoading && !loadingConfig && !saving;

  const applyProfile = (profile: RecruitmentProfile) => {
    setRecruitmentProfile(profile);
    if (profile !== 'custom') {
      setWeights({ ...PROFILE_PRESETS[profile].weights });
    }
    if (profile === 'fresher_internship') {
      setMinimumExperience('');
      setMinimumPracticalExperienceMonths('3');
      setExperienceRequired(false);
      setCountedExperienceTypes([...DEFAULT_COUNTED_EXPERIENCE_TYPES]);
    } else if (profile !== 'custom') {
      setMinimumPracticalExperienceMonths('');
      setExperienceRequired(false);
    }
  };

  const updateWeight = (key: WeightKey, value: string) => {
    const parsed = Number(value);
    setRecruitmentProfile('custom');
    setWeights((current) => ({ ...current, [key]: Number.isFinite(parsed) ? parsed : 0 }));
  };

  const handleReset = () => {
    setRecruitmentProfile('general_technical');
    setWeights({ ...PROFILE_PRESETS.general_technical.weights });
    setMinimumScore(60);
    setStrongMatchScore(80);
    setMinimumCoverage(80);
  };

  const rebalanceUnusedWeights = () => {
    const active = criterionCategories.filter((item) => item.configured);
    const sourceTotal = active.reduce((sum, item) => sum + item.weight, 0);
    if (!active.length || sourceTotal <= 0) {
      toast.error('Add at least one requirement and assign it a positive weight before rebalancing.');
      return;
    }
    const next = Object.fromEntries(
      (Object.keys(DEFAULT_WEIGHTS) as WeightKey[]).map((key) => [key, 0]),
    ) as Record<WeightKey, number>;
    const allocations = active.map((item, index) => {
      const exact = item.weight / sourceTotal * 100;
      const whole = Math.floor(exact);
      next[item.key] = whole;
      return { key: item.key, remainder: exact - whole, index };
    });
    const remaining = 100 - Object.values(next).reduce((sum, amount) => sum + amount, 0);
    allocations.sort((a, b) => b.remainder - a.remainder || a.index - b.index);
    for (let index = 0; index < remaining; index += 1) {
      next[allocations[index % allocations.length].key] += 1;
    }
    setWeights(next);
    setRecruitmentProfile('custom');
    toast.success('Unused weight redistributed across configured categories.');
  };

  const createJdDraftFromJob = async () => {
    if (!selectedJob || !jdRole) return;
    if (!selectedJob.description?.trim()) {
      toast.error('Add the full job description in Create Job before creating a JD draft.');
      return;
    }
    const content = makeJdDraftContent(selectedJob, {
      requiredSkills,
      minimumExperience,
      minimumPracticalExperienceMonths,
      minimumEducation,
      educationFields,
      projectKeywords,
      requiredCertifications,
      allowedLocations,
      remoteAllowed,
    });
    setJdDraftCreating(true);
    try {
      const response = await api.post('/jds/', { role: jdRole, content });
      const draft = response.data?.jd;
      if (!draft?.version_number) throw new Error('JD draft version was not returned by the API.');
      setJdDraft({ role: jdRole, version_number: draft.version_number, content, status: 'draft' });
      setJdNotFound(false);
      setJdLoadError('');
      toast.success('JD draft created. Review it before HR approval.');
    } catch (error: any) {
      const detail = error?.response?.data?.detail;
      toast.error(typeof detail === 'string' ? detail : error.message || 'Could not create the JD draft.');
    } finally {
      setJdDraftCreating(false);
    }
  };

  const approveJdDraft = async () => {
    if (!jdDraft || !jdRole) return;
    const editedContent = jdDraft.content.trim();
    if (editedContent.length < 20) {
      toast.error('The JD draft must contain at least 20 characters.');
      return;
    }
    setJdDraftApproving(true);
    try {
      // Persist the HR-edited draft before the explicit approval action.
      await api.put(
        '/jds/' + encodeURIComponent(jdRole) + '/' + encodeURIComponent(String(jdDraft.version_number)),
        { content: editedContent },
      );
      await api.post('/jds/' + encodeURIComponent(jdRole) + '/' + encodeURIComponent(String(jdDraft.version_number)) + '/approve');
      const response = await api.get('/jds/' + encodeURIComponent(jdRole) + '/latest-approved');
      setApprovedJD(response.data);
      setJdDraft(null);
      setJdNotFound(false);
      setJdLoadError('');
      toast.success('Reviewed JD saved and approved. Its version is now available for ATS configuration.');
    } catch (error: any) {
      const detail = error?.response?.data?.detail;
      toast.error(typeof detail === 'string' ? detail : 'Could not save and approve the JD. Check HR Admin access.');
    } finally {
      setJdDraftApproving(false);
    }
  };

  const handleSave = async () => {
    setSaveError('');
    if (!selectedJobId) {
      toast.error('Select a job before saving ATS configuration.');
      return;
    }
    if (!valid) {
      const message = validationErrors[0] || 'Review the ATS configuration before saving.';
      setSaveError(validationErrors.join(' '));
      toast.error(message);
      return;
    }
    setSaving(true);
    try {
      const skills = parseSkills(requiredSkills);
      await api.put('/jobs/' + encodeURIComponent(selectedJobId) + '/ats-config', {
        recruitment_profile: recruitmentProfile,
        weights,
        thresholds: {
          minimum_score: minimumScore,
          strong_match_score: strongMatchScore,
          minimum_evidence_coverage: minimumCoverage,
        },
        criteria: {
          jd_role: jdRole,
          required_skills: skills,
          minimum_experience_years: minimumExperience.trim() === '' ? null : Number(minimumExperience),
          minimum_relevant_experience_months: minimumPracticalExperienceMonths.trim() === '' ? null : Number(minimumPracticalExperienceMonths),
          experience_required: experienceRequired,
          counted_experience_types: countedExperienceTypes,
          minimum_education_level: minimumEducation.trim() || null,
          relevant_education_fields: splitList(educationFields),
          project_keywords: splitList(projectKeywords),
          required_certifications: splitList(requiredCertifications),
          location: remoteAllowed ? null : (splitList(allowedLocations)[0] || null),
          allowed_locations: remoteAllowed ? [] : splitList(allowedLocations),
          remote_allowed: remoteAllowed,
        },
      });
      setConfigured(true);
      toast.success('ATS configuration saved and approved for this job.');
    } catch (error: any) {
      console.error('Failed to save ATS configuration', error);
      const detail = error?.response?.data?.detail;
      const message = Array.isArray(detail)
        ? detail.map((item: any) => typeof item === 'string' ? item : item?.msg || JSON.stringify(item)).join('; ')
        : (typeof detail === 'string' ? detail : 'ATS configuration was not saved.');
      setSaveError(message);
      toast.error(message);
    } finally {
      setSaving(false);
    }
  };

  const categories: Array<{ key: WeightKey; label: string; description: string }> = [
    { key: 'skills', label: 'Technical Skills', description: 'Weighted requirement match using resume evidence' },
    { key: 'experience', label: 'Relevant Experience', description: "Verified employment and practical roles; Python counts only month-level dates found in the role's own cited resume excerpts" },
    { key: 'education', label: 'Education', description: 'Qualification level and relevant field' },
    { key: 'projects', label: 'Projects', description: 'Required project keywords in cited resume excerpts' },
    { key: 'certifications', label: 'Certifications', description: 'Required certifications backed by resume evidence' },
    { key: 'location', label: 'Location', description: 'Current or preferred work location and confirmed relocation preference; unknown suitability goes to HR review' },
  ];

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>ATS Configuration</h1>
          <div className="sub">Configure deterministic Python scoring rules for each job. Weights must total 100%.</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" onClick={handleReset} disabled={saving || loadingConfig}>Reset default weights</button>
          <button className="btn btn-primary" onClick={handleSave} disabled={!canAttemptSave}>
            {saving ? 'Saving…' : 'Save & approve'}
          </button>
        </div>
      </div>

      {loadError && <div className="alert alert-amber mb-20" role="alert">{loadError}</div>}
      {saveError && <div className="alert alert-amber mb-20" role="alert">{saveError}</div>}
      {!valid && !jobsLoading && !loadingConfig && (
        <div className="alert alert-amber mb-20" role="status">
          <b>Save requirements:</b>
          <ul className="list-disc pl-20 mt-6">
            {validationErrors.map((message) => <li key={message}>{message}</li>)}
          </ul>
        </div>
      )}
      <nav className="ats-config-steps" aria-label="ATS configuration steps">
        <a href="#ats-job-profile"><span>01</span><strong>Job & profile</strong></a>
        <a href="#ats-jd-approval-title"><span>02</span><strong>JD approval</strong></a>
        <a href="#ats-scoring-rules"><span>03</span><strong>Scoring rules</strong></a>
        <a href="#ats-readiness-title"><span>04</span><strong>Final validation</strong></a>
      </nav>
      <section id="ats-job-profile" className="card card-pad mb-16">
        <div className="field" style={{ marginBottom: 0 }}>
          <label htmlFor="ats-job-select">Job opening</label>
          <select id="ats-job-select" value={selectedJobId} onChange={(event) => setSelectedJobId(event.target.value)} disabled={jobsLoading || jobs.length === 0}>
            {jobs.length === 0 && <option value="">No jobs available</option>}
            {jobs.map((job) => <option key={job.id} value={String(job.id)}>{job.title} · #{job.id}{job.status ? ' (' + job.status + ')' : ''}</option>)}
          </select>
        </div>
        <div className="field mt-16" style={{ marginBottom: 0 }}>
          <label htmlFor="ats-recruitment-profile">Recruitment profile</label>
          <select
            id="ats-recruitment-profile"
            value={recruitmentProfile}
            onChange={(event) => applyProfile(event.target.value as RecruitmentProfile)}
            disabled={jobsLoading || loadingConfig || saving}
          >
            {PRESET_ENTRIES.map(([value, preset]) => (
              <option key={value} value={value}>{preset.label}</option>
            ))}
            <option value="custom">Custom weights</option>
          </select>
          <div className="text-xs text-slate mt-8">
            {recruitmentProfile === 'custom'
              ? 'Custom weights are retained for this job. Any manual slider change switches the profile to Custom.'
              : PROFILE_PRESETS[recruitmentProfile].description}
          </div>
        </div>
        {selectedJob && (
          <div className="ats-job-summary" aria-label="Selected job details">
            <div className="ats-job-summary__main">
              <strong>{selectedJob.title}</strong>
              <p>{selectedJob.description?.trim() ? 'Job description available' : 'Job description missing — add it in Manage Jobs to create a job-specific JD draft.'}</p>
            </div>
            <div className="ats-job-summary__item">
              <span>Job ID</span>
              <strong>#{selectedJob.id}</strong>
            </div>
            <div className="ats-job-summary__item">
              <span>Job status</span>
              <strong>{selectedJob.status || 'Not set'}</strong>
            </div>
            <div className="ats-job-summary__item">
              <span>Employment</span>
              <strong>{selectedJob.employment_type?.replaceAll('_', ' ') || 'Not set'}</strong>
            </div>
            <div className="ats-job-summary__item">
              <span>Department / location</span>
              <strong>{[selectedJob.department, selectedJob.location].filter(Boolean).join(' · ') || 'Not set'}</strong>
            </div>
          </div>
        )}
      </section>

      {selectedJob && (
        <details className="card card-pad ats-architecture-note mb-16">
          <summary>How this ATS setup is connected</summary>
          <div className="grid-3 mt-12">
            <div>
              <b className="text-sm">1. Job opening</b>
              <p className="text-xs text-slate mt-6">The posting created in Manage Jobs. Its description and structured fields are stored with the job record.</p>
            </div>
            <div>
              <b className="text-sm">2. Approved JD template</b>
              <p className="text-xs text-slate mt-6">A separate, versioned role document currently used as the reference source for screening.</p>
            </div>
            <div>
              <b className="text-sm">3. Scoring criteria</b>
              <p className="text-xs text-slate mt-6">Concrete requirements Python checks against cited resume evidence. The weights above determine each category’s contribution.</p>
            </div>
          </div>
          <p className="text-xs text-slate mt-12">
            The approved JD is the source of screening requirements. Its explicit skills, experience, education, project, certification and location requirements are imported into ATS criteria automatically. Review scoring weights and thresholds; open Advanced overrides only when HR needs an intentional change.
          </p>
        </details>
      )}


      {!jobsLoading && !loadingConfig && selectedJob && (
        <section className="card card-pad ats-jd-approval mb-16" aria-labelledby="ats-jd-approval-title">
          <div className="ats-jd-approval__header">
            <div>
              <div className="ats-readiness__eyebrow">Job description workflow</div>
              <h2 id="ats-jd-approval-title">JD approval</h2>
              <p>Create, review and approve the job description used by ATS screening. Approval stays on this page and is separate from saving the ATS weights.</p>
            </div>
            <span className={
              jdDraft ? 'ats-status-pill is-pending'
                : approvedJD && !jdRoleMismatch && jdRequirementGaps.length === 0 ? 'ats-status-pill is-ready'
                  : 'ats-status-pill is-blocked'
            }>
              {jdDraft ? 'Draft · Review required'
                : approvedJD && !jdRoleMismatch && jdRequirementGaps.length === 0 ? 'JD Approved · v' + approvedJD.version_number
                  : approvedJD ? 'Approved JD needs alignment'
                    : jdLoading ? 'Checking approval' : 'Approval required'}
            </span>
          </div>

          <div className="field ats-jd-role-select">
            <label htmlFor="approved-jd-role">Approved JD role and seniority</label>
            <select id="approved-jd-role" value={jdRole}
              onChange={(event) => { setJdRole(event.target.value); setJdDraft(null); setSaveError(''); }}
              disabled={Boolean(jdDraft) || saving || jdDraftCreating || jdDraftApproving}>
              <option value="">Select the role matching this job</option>
              {JD_ROLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            <p className="text-xs text-slate">Choose the same role and level as the selected job. This controls which approved JD version is used for screening.</p>
          </div>

          {!jdRole && (
            <div className="ats-jd-approval__notice is-warning" role="status">
              Select the matching JD role above to load its approved version or create a job-specific draft.
            </div>
          )}

          {jdLoading && (
            <div className="ats-jd-approval__notice" role="status">
              Checking the latest approved JD for {selectedJdLabel || jdRole}…
            </div>
          )}

          {jdLoadError && !jdLoading && !jdDraft && (
            <div className="ats-jd-approval__notice is-warning" role="status">
              <strong>{jdNotFound ? 'No approved JD exists for this role.' : 'The approved JD could not be loaded.'}</strong>
              <p>{jdLoadError}</p>
            </div>
          )}

          {jdRoleMismatch && (
            <div className="ats-jd-approval__notice is-warning" role="alert">
              <strong>Correct the JD role before creating or approving a version.</strong>
              <p>The selected job and JD template do not match. Use the recommended role in Configuration readiness above.</p>
            </div>
          )}

          {!jdDraft && !approvedJD && jdNotFound && (
            <div className="ats-jd-approval__actions">
              <div>
                <strong>Step 1 — Create a job-specific JD draft</strong>
                <p>The draft uses the selected job description and current screening criteria. Review and edit it before approval.</p>
                {!selectedJob.description?.trim() && <p className="is-warning-text">Add the complete job description in Manage Jobs first.</p>}
              </div>
              <button className="btn btn-outline" type="button"
                onClick={() => void createJdDraftFromJob()}
                disabled={jdDraftCreating || !selectedJob.description?.trim() || !jdRole || jdRoleMismatch}>
                {jdDraftCreating ? 'Creating draft…' : 'Create JD draft'}
              </button>
              <div className="ats-jd-approval__approve-placeholder">
                <button className="btn btn-primary" type="button" disabled>Approve JD</button>
                <span>Available after a draft has been created and reviewed.</span>
              </div>
            </div>
          )}

          {approvedJD && !jdDraft && (
            <div className="ats-jd-approval__approved">
              <div>
                <strong>Approved reference: {selectedJdLabel || jdRole} · Version {approvedJD.version_number}</strong>
                <p>
                  {jdRoleMismatch
                    ? 'This approved JD belongs to a different role or seniority. It cannot be used for this job.'
                    : jdRequirementGaps.length
                      ? jdRequirementGaps.length + ' active requirement(s) still need alignment with this approved JD.'
                      : configured
                        ? 'This job has an HR-approved ATS configuration pinned to its saved JD version.'
                        : 'The approved JD is already in place. Its requirements are imported automatically; review the scoring weights and thresholds, then save the ATS configuration.'}
                </p>
              </div>
              {(jdRequirementGaps.length > 0 || jdRoleMismatch) && (
                <button className="btn btn-outline" type="button"
                  onClick={() => void createJdDraftFromJob()}
                  disabled={jdDraftCreating || !selectedJob.description?.trim() || !jdRole || jdRoleMismatch}>
                  {jdDraftCreating ? 'Creating draft…' : 'Create new JD version'}
                </button>
              )}
            </div>
          )}

          {jdDraft && (
            <div className="ats-jd-draft">
              <div className="ats-jd-draft__header">
                <div>
                  <b>Draft JD v{jdDraft.version_number}</b>
                  <p>Step 2 — Review and edit this content. It is still a draft and cannot be used for screening until HR approves it.</p>
                </div>
                <span className="ats-status-pill is-pending">Draft · Not approved</span>
              </div>
              <label htmlFor="jd-draft-content">Job description for HR review</label>
              <textarea id="jd-draft-content" rows={14} value={jdDraft.content}
                onChange={(event) => setJdDraft((current) => current ? { ...current, content: event.target.value } : current)}
                disabled={jdDraftApproving} />
              <div className="ats-jd-approval__actions ats-jd-approval__actions--bottom">
                <div>
                  <strong>Step 3 — Approve this reviewed version</strong>
                  <p>Clicking Approve JD first saves your edits and then approves this exact version. Older approved JD versions are not overwritten.</p>
                </div>
                <button className="btn btn-primary" type="button"
                  onClick={() => void approveJdDraft()}
                  disabled={jdDraftApproving || jdDraft.content.trim().length < 20}>
                  {jdDraftApproving ? 'Saving and approving…' : 'Approve JD'}
                </button>
              </div>
            </div>
          )}

          {approvedJD && (
            <details className="ats-jd-approval__preview">
              <summary>Preview approved JD v{approvedJD.version_number}</summary>
              <pre>{approvedJD.content}</pre>
            </details>
          )}
        </section>
      )}

      {jobsLoading || loadingConfig ? (
        <div className="card card-pad mb-16" role="status">Loading saved ATS configuration and job details…</div>
      ) : null}

      {!jobsLoading && !loadingConfig && selectedJobId && (
        <section className="card card-pad ats-readiness mb-16" aria-labelledby="ats-readiness-title">
          <div className="ats-readiness__header">
            <div>
              <div className="ats-readiness__eyebrow">Pre-save validation</div>
              <h2 id="ats-readiness-title">Configuration readiness</h2>
              <p>Every category with positive weight must have a real requirement that is present in the matching approved JD.</p>
            </div>
            <span className={valid ? 'ats-status-pill is-ready' : 'ats-status-pill is-blocked'}>
              {valid ? 'Ready to save and approve' : readinessIssueCount + ' item' + (readinessIssueCount === 1 ? '' : 's') + ' to fix'}
            </span>
          </div>

          {jdRoleMismatch && (
            <div className="ats-readiness__role-alert" role="alert">
              <div>
                <strong>Wrong JD role or seniority selected</strong>
                <p>
                  This job is <b>{selectedJob?.title}</b>{selectedJob?.employment_type ? ' (' + selectedJob.employment_type.replaceAll('_', ' ').toLowerCase() + ')' : ''},
                  but the selected template is <b>{selectedJdLabel}</b>. The JD comparison is paused until the role is corrected.
                </p>
                {suggestedJdRole && (
                  <p className="ats-readiness__recommendation">
                    Recommended template: <b>{suggestedJdLabel}</b>. Switching only changes this editor selection; HR must still review the JD and save the ATS configuration.
                  </p>
                )}
              </div>
              {suggestedJdRole && suggestedJdRole !== jdRole && (
                <button className="btn btn-primary btn-sm" type="button"
                  onClick={() => { setJdRole(suggestedJdRole); setJdDraft(null); setSaveError(''); }}
                  disabled={saving || jdDraftCreating || jdDraftApproving}>
                  Use {suggestedJdLabel}
                </button>
              )}
            </div>
          )}

          <div className="ats-readiness__grid">
            {readinessRows.map((item) => (
              <article className="ats-readiness__item" key={item.key}>
                <div className="ats-readiness__item-head">
                  <strong>{item.label}</strong>
                  <b className="mono">{item.weight}%</b>
                </div>
                <span className={'ats-status-pill is-' + item.tone}>{item.status}</span>
                <div className="ats-readiness__item-field">
                  <span>Configured requirement</span>
                  <p>{item.requirementSummary}</p>
                </div>
                <p className="ats-readiness__item-detail">{item.detail}</p>
              </article>
            ))}
          </div>

          {unusedWeightCategories.length > 0 && (
            <div className="ats-readiness__action">
              <div>
                <strong>Unassigned scoring weight</strong>
                <p>{unusedWeightCategories.map((item) => item.label + ' (' + item.weight + '%)').join(', ')} have positive weight but no requirement. Add real requirements or redistribute these percentages.</p>
              </div>
              <button className="btn btn-outline btn-sm" type="button" onClick={rebalanceUnusedWeights}
                disabled={saving || loadingConfig}>
                Rebalance across configured categories
              </button>
            </div>
          )}

          {jdRequirementGaps.length > 0 && approvedJD && (
            <details className="ats-readiness__details">
              <summary>Requirements not found in approved JD v{approvedJD.version_number} ({jdRequirementGaps.length})</summary>
              <ul>{jdRequirementGaps.map((item) => <li key={item}>{item}</li>)}</ul>
              <p>Validation uses explicit phrase checks. Add these requirements to the job-specific JD draft and approve the corrected version, or edit/remove a criterion that is not part of this role.</p>
            </details>
          )}

          {zeroWeightCriteria.length > 0 && (
            <p className="ats-readiness__note">
              0% categories are retained in candidate evidence extraction but do not affect the ATS score or JD validation: {zeroWeightCriteria.map((item) => item.label).join(', ')}.
            </p>
          )}

          {!valid && (
            <details className="ats-readiness__details">
              <summary>View all {validationErrors.length} save blockers</summary>
              <ol>{validationErrors.map((message) => <li key={message}>{message}</li>)}</ol>
            </details>
          )}
          {valid && (
            <p className="ats-readiness__success">
              The selected role, approved JD, active requirements, six weights and thresholds pass frontend validation. HR Admin approval is still required to activate this configuration.
            </p>
          )}
          {!configured && (
            <p className="ats-readiness__note">This is a proposed configuration. It will not be active until an HR Admin saves and approves it.</p>
          )}
        </section>
      )}
      <div id="ats-scoring-rules" className="ats-config-top-grid">
        <section className="card card-pad">
          <div className="section-title">Weighted scoring criteria</div>
          <p className="text-xs text-slate mb-12">
            Gemini extracts all six resume categories for every candidate, regardless of scoring weight. These percentages control only the deterministic ATS score; a 0% category is still available in the candidate evidence profile.
          </p>
          {categories.map((category) => (
            <div className="field" key={category.key}>
              <div className="flex justify-between items-center">
                <label htmlFor={'weight-' + category.key}>{category.label}</label>
                <b className="mono">{weights[category.key]}%</b>
              </div>
              <input
                id={'weight-' + category.key}
                type="range"
                min="0"
                max="100"
                step="1"
                value={weights[category.key]}
                onChange={(event) => updateWeight(category.key, event.target.value)}
              />
              {category.key === 'location' && remoteAllowed && (
                <div className="text-xs text-slate">Remote is enabled, so location must have 0% weight. The backend will reject a positive location weight for a remote role; explicitly redistribute it before saving.</div>
              )}
              <div className="text-xs text-slate">{category.description}</div>
            </div>
          ))}
          <div className="divider" />
          <div className="flex justify-between items-center">
            <b>Total configured weight</b>
            <b className="mono" style={{ color: Math.abs(totalWeight - 100) < 0.0001 ? 'var(--green)' : 'var(--red)' }}>{totalWeight}%</b>
          </div>
          <div
            role="progressbar"
            aria-label="ATS weight allocation"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.min(100, Math.max(0, totalWeight))}
            style={{ display: 'flex', height: 12, overflow: 'hidden', borderRadius: 999, background: '#E8EDF4', marginTop: 10 }}
          >
            {categories.map((category, index) => (
              <div
                key={category.key}
                title={category.label + ': ' + weights[category.key] + '%'}
                style={{ width: Math.max(0, weights[category.key]) + '%', background: ['#3156A6', '#159A83', '#D49A32', '#7C66B5', '#C45B66', '#718096'][index] }}
              />
            ))}
          </div>
          <p className="text-xs text-slate mt-8">
            {Math.abs(totalWeight - 100) < 0.0001
              ? '100% allocated. The backend rejects any configuration whose six weights do not total exactly 100%.'
              : 'The weights must add up to exactly 100% before this configuration can be saved.'}
          </p>
          <p className="text-xs text-slate mt-8">Python calculates the score. Gemini supplies structured evidence; it does not decide the candidate’s score.</p>
        </section>

          <section className="card card-pad">
            <div className="section-title">Screening thresholds</div>
            <div className="field">
              <div className="flex justify-between"><label htmlFor="minimum-score">Minimum screening score</label><b className="mono">{minimumScore}/100</b></div>
              <input id="minimum-score" type="range" min="0" max="100" value={minimumScore} onChange={(event) => setMinimumScore(Number(event.target.value))} />
            </div>
            <div className="field">
              <div className="flex justify-between"><label htmlFor="strong-score">Strong match score</label><b className="mono">{strongMatchScore}/100</b></div>
              <input id="strong-score" type="range" min={minimumScore} max="100" value={strongMatchScore} onChange={(event) => setStrongMatchScore(Number(event.target.value))} />
            </div>
            <div className="field">
              <div className="flex justify-between"><label htmlFor="minimum-coverage">Minimum evidence coverage</label><b className="mono">{minimumCoverage}%</b></div>
              <input id="minimum-coverage" type="range" min="0" max="100" value={minimumCoverage} onChange={(event) => setMinimumCoverage(Number(event.target.value))} />
            </div>
            <p className="text-xs text-slate">A score remains Pending until enough configured scoring weight has supporting evidence.</p>
          </section>
      </div>

      <section className="card card-pad ats-criteria-card mt-16" id="ats-structured-requirements">
        <div className="section-title">Requirements imported from approved JD</div>
        <p className="text-xs text-slate mb-12">
          The approved JD is the source of truth for job requirements. Criteria are loaded automatically from its content; you do not need to copy them into this page again. Categories not specified in the JD are left unscored and their weight is redistributed across the requirements that are present.
        </p>
        <div className="ats-jd-approval__notice" role="status">
          {approvedJD
            ? <><strong>Source: approved JD v{approvedJD.version_number}</strong><p>Requirements are imported from this version. Scoring weights and screening thresholds are configured separately.</p></>
            : <><strong>No approved JD is loaded yet.</strong><p>The editor remains available while preparing the first JD. Once approved, its requirements will be imported automatically.</p></>}
        </div>
        <details className="ats-criteria-overrides mt-12" open={!approvedJD && !jdLoading}>
          <summary>{approvedJD ? 'Advanced: edit imported criteria (optional)' : 'Prepare structured requirements for the first JD (optional)'}</summary>
              <div className="ats-criteria-grid">
              <div className="field">
                <label htmlFor="required-skills">Required skills, aliases, and importance</label>
                <textarea id="required-skills" rows={4} value={requiredSkills} onChange={(event) => setRequiredSkills(event.target.value)} placeholder={'Python | py, python3 | 5\nFastAPI | fast api | 3'} />
                <div className="text-xs text-slate">One skill per line: <code>name | aliases separated by commas | importance 1–5</code>. A skill counts only when its alias appears in a cited resume excerpt.</div>
              </div>
              <div className="field">
                <label htmlFor="minimum-experience">Minimum relevant experience (years)</label>
                <input id="minimum-experience" type="number" min="0" max="60" step="0.5" value={minimumExperience} onChange={(event) => setMinimumExperience(event.target.value)} placeholder="Use for professional employment requirements" />
                <div className="text-xs text-slate">For fresher roles, use the practical-experience target below instead of full-time years.</div>
              </div>
              <div className="field">
                <label htmlFor="minimum-practical-experience">Minimum relevant practical experience (months)</label>
                <input id="minimum-practical-experience" type="number" min="0" max="720" step="1" value={minimumPracticalExperienceMonths} onChange={(event) => setMinimumPracticalExperienceMonths(event.target.value)} placeholder="e.g. 3 months; leave blank if not scored" />
                <label className="mt-8" style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 500 }}>
                  <input type="checkbox" checked={experienceRequired} onChange={(event) => setExperienceRequired(event.target.checked)} />
                  Practical experience is mandatory for this job
                </label>
                <div className="text-xs text-slate">Choose which role types qualify. Role type, relevance and duration must be supported by cited resume excerpts. Month-level dates are counted only when those dates appear in the same role's cited excerpts; year-only dates require HR review.</div>
                <div className="grid-2 mt-8">
                  {EXPERIENCE_TYPE_OPTIONS.map(([value, label]) => (
                    <label key={value} className="text-sm" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <input
                        type="checkbox"
                        checked={countedExperienceTypes.includes(value)}
                        onChange={(event) => setCountedExperienceTypes((current) =>
                          event.target.checked
                            ? [...current, value]
                            : current.filter((item) => item !== value),
                        )}
                      />
                      {label}
                    </label>
                  ))}
                </div>
                <div className="text-xs text-slate mt-6">For a fresher, no qualifying record means Experience is excluded from the score when optional; it does not become zero.</div>
              </div>
              <div className="field">
                <label htmlFor="minimum-education">Minimum qualification</label>
                <input id="minimum-education" value={minimumEducation} onChange={(event) => setMinimumEducation(event.target.value)} placeholder="Bachelor, Master, Diploma…" />
              </div>
              <div className="field">
                <label htmlFor="education-fields">Relevant education fields</label>
                <input id="education-fields" value={educationFields} onChange={(event) => setEducationFields(event.target.value)} placeholder="Computer Science, Information Technology" />
              </div>
              <div className="field">
                <label htmlFor="project-keywords">Project requirements / keywords</label>
                <textarea id="project-keywords" rows={2} value={projectKeywords} onChange={(event) => setProjectKeywords(event.target.value)} placeholder="Optional — enter actual JD project requirements" />
              </div>
              <div className="field">
                <label htmlFor="certification-requirements">Required certifications</label>
                <input id="certification-requirements" value={requiredCertifications} onChange={(event) => setRequiredCertifications(event.target.value)} placeholder="Optional — enter required certifications from the JD" />
              </div>
              <div className="field">
                <label htmlFor="allowed-locations">Allowed work locations</label>
                <input id="allowed-locations" value={allowedLocations} onChange={(event) => setAllowedLocations(event.target.value)} placeholder="Hyderabad, Bengaluru" disabled={remoteAllowed} />
              </div>
              </div>
              <label className="flex items-center gap-8 text-sm">
                <input
                  type="checkbox"
                  checked={remoteAllowed}
                  onChange={(event) => {
                    const enabled = event.target.checked;
                    setRemoteAllowed(enabled);
                    if (enabled) setAllowedLocations('');
                  }}
                />
                Remote role — exclude location from ATS scoring
              </label>
              {remoteAllowed && (
                <p className="text-xs text-slate mt-6">
                  Location must be 0% for a remote role. Reallocate the weight to another configured category before saving.
                </p>
              )}
        </section>
        </details>
      </section>

      <div className="ats-config-footer flex gap-8 justify-end mt-20">
        <button className="btn btn-outline" onClick={() => navigate('/jobs')}>Back to Jobs</button>
        <button className="btn btn-primary" onClick={handleSave} disabled={!canAttemptSave}>
          {saving ? 'Saving…' : 'Save & approve configuration'}
        </button>
      </div>
      {!selectedJobId && !jobsLoading && <div className="alert alert-amber mt-16">Create a job first. <Link to="/jobs/new" className="underline font-semibold">Create job</Link></div>}
    </div>
  );
}
,
    'i',
  );
  const lines = content.replace(/\r/g, '').split('\n');
  for (let index = 0; index < lines.length; index += 1) {
    const match = lines[index].match(labelPattern);
    if (!match) continue;
    const values = match[1].trim() ? [match[1].trim()] : [];
    for (let next = index + 1; next < lines.length; next += 1) {
      const line = lines[next].trim();
      if (!line) {
        if (values.length) break;
        continue;
      }
      if (
        /^#{1,6}\s/.test(line)
        || /^\s*(?:[-*•]\s*)?[A-Za-z][A-Za-z0-9 /&(),_-]{1,60}\s*[:：]/.test(line)
      ) break;
      values.push(line.replace(/^[-*•]\s*/, '').trim());
    }
    if (values.length) return values.join(', ');
  }
  return '';
};

const splitJdValues = (value: string): string[] => value
  .split(/\r?\n|[,;•|]+/)
  .map((item) => item.replace(/^[-*•]\s*/, '').trim().replace(/[.;]+$/, '').trim())
  .filter(Boolean);

const parseApprovedJdCriteria = (content: string, job?: JobOption) => {
  const skillText = extractJdLabelValue(content, [
    'required technical skills',
    'required skills',
    'technical skills',
    'core skills',
    'key skills',
    'skills required',
  ]);
  const jobSkills = (job?.skills || [])
    .map((item) => typeof item === 'string' ? item : item?.name || '')
    .map((item) => String(item).trim())
    .filter((item) => item && phraseInJd(content, item));
  const skillNames = skillText ? splitJdValues(skillText) : jobSkills;

  const practicalText = extractJdLabelValue(content, [
    'minimum relevant practical experience',
    'relevant practical experience',
    'practical experience requirement',
    'practical experience',
  ]);
  const practicalMatch = practicalText.match(/(\d+(?:\.\d+)?)\s*(?:months?|mos?)\b/i)
    || content.match(/(?:target|minimum of|at least)\s+(\d+(?:\.\d+)?)\s*(?:months?|mos?)\b/i);
  const minimumPracticalExperienceMonths = practicalMatch ? practicalMatch[1] : '';
  const professionalText = extractJdLabelValue(content, [
    'minimum relevant experience',
    'minimum professional experience',
    'minimum experience',
    'experience requirement',
  ]);
  const professionalMatch = professionalText.match(/(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\b/i);
  const jobExperience = job?.experience_min;
  const minimumExperience = minimumPracticalExperienceMonths
    ? ''
    : professionalMatch
      ? professionalMatch[1]
      : jobExperience != null && phraseInJd(content, String(jobExperience) + ' years')
        ? String(jobExperience)
        : '';

  const qualification = extractJdLabelValue(content, [
    'minimum qualification',
    'minimum education',
    'required education',
    'degree requirement',
  ]) || (job?.education && phraseInJd(content, job.education) ? job.education : '');
  const educationFields = extractJdLabelValue(content, [
    'relevant education fields',
    'preferred education fields',
    'eligible education fields',
  ]);
  const projects = extractJdLabelValue(content, [
    'relevant project requirements',
    'project requirements',
    'project keywords',
    'required projects',
  ]);
  const certifications = extractJdLabelValue(content, [
    'required certifications',
    'certifications required',
    'required certificates',
    'certification requirements',
  ]);
  const locations = extractJdLabelValue(content, [
    'allowed work locations',
    'preferred work locations',
    'work locations',
    'job location',
    'location',
  ]) || (job?.location && phraseInJd(content, job.location) ? job.location : '');
  const workArrangement = extractJdLabelValue(content, [
    'work arrangement',
    'work mode',
    'work location type',
  ]);
  const remoteAllowed = /\bremote\b/i.test(workArrangement)
    || /\bremote[- ]only\b/i.test(content);
  const experienceRequired = Boolean(
    practicalText
    && /\b(required|mandatory|must have)\b/i.test(practicalText)
    && !/\b(optional|not mandatory|not required)\b/i.test(practicalText),
  );

  return {
    requiredSkills: skillNames.map((name) => name + ' | | 5').join('\n'),
    minimumExperience,
    minimumPracticalExperienceMonths,
    experienceRequired,
    countedExperienceTypes: [...DEFAULT_COUNTED_EXPERIENCE_TYPES],
    minimumEducation: qualification,
    educationFields: splitJdValues(educationFields).join(', '),
    projectKeywords: splitJdValues(projects).join(', '),
    requiredCertifications: splitJdValues(certifications).join(', '),
    allowedLocations: remoteAllowed ? '' : splitJdValues(locations).join(', '),
    remoteAllowed,
  };
};

const redistributeWeightsForCriteria = (
  source: Record<WeightKey, number>,
  activeKeys: WeightKey[],
): Record<WeightKey, number> => {
  if (!activeKeys.length) return source;
  const next = Object.fromEntries(
    (Object.keys(DEFAULT_WEIGHTS) as WeightKey[]).map((key) => [key, 0]),
  ) as Record<WeightKey, number>;
  const sourceTotal = activeKeys.reduce((sum, key) => sum + Number(source[key] || 0), 0);
  const basisTotal = sourceTotal > 0 ? sourceTotal : activeKeys.length;
  const allocations = activeKeys.map((key, index) => {
    const basis = sourceTotal > 0 ? Number(source[key] || 0) : 1;
    const exact = basis / basisTotal * 100;
    const whole = Math.floor(exact);
    next[key] = whole;
    return { key, remainder: exact - whole, index };
  });
  const remaining = 100 - Object.values(next).reduce((sum, value) => sum + value, 0);
  allocations.sort((left, right) => right.remainder - left.remainder || left.index - right.index);
  for (let index = 0; index < remaining; index += 1) {
    next[allocations[index % allocations.length].key] += 1;
  }
  return next;
};


const makeJdDraftContent = (job: JobOption, values: {
  requiredSkills: string;
  minimumExperience: string;
  minimumPracticalExperienceMonths: string;
  minimumEducation: string;
  educationFields: string;
  projectKeywords: string;
  requiredCertifications: string;
  allowedLocations: string;
  remoteAllowed: boolean;
}) => {
  const skillNames = parseSkills(values.requiredSkills).map((item) => item.name);
  const lines = [
    'Job title: ' + job.title,
    job.department ? 'Department: ' + job.department : '',
    job.employment_type ? 'Employment type: ' + job.employment_type : '',
    job.location ? 'Job location: ' + job.location : '',
    job.experience_min != null ? 'Experience range: ' + job.experience_min + (job.experience_max != null ? ' to ' + job.experience_max : '+') + ' years' : '',
    job.education ? 'Education: ' + job.education : '',
    '',
    'Job description:',
    (job.description || '').trim(),
    '',
    'Structured screening criteria for HR review:',
    skillNames.length ? 'Required skills: ' + skillNames.join(', ') : '',
    values.minimumExperience.trim() ? (Number(values.minimumExperience) === 0 ? 'Minimum relevant experience: 0 years; relevant internships, apprenticeships, and trainee roles are accepted.' : 'Minimum relevant experience: ' + values.minimumExperience.trim() + '+ years; related internships and contract roles count where relevant.') : '',
    values.minimumPracticalExperienceMonths.trim()
      ? 'Relevant practical experience: internships, apprenticeships, trainee roles or other HR-approved hands-on work; target ' + values.minimumPracticalExperienceMonths.trim() + ' months.'
      : '',
    values.minimumEducation.trim() ? 'Minimum qualification: ' + values.minimumEducation.trim() : '',
    splitList(values.educationFields).length ? 'Relevant education fields: ' + splitList(values.educationFields).join(', ') : '',
    splitList(values.projectKeywords).length ? 'Relevant project requirements: ' + splitList(values.projectKeywords).join(', ') : '',
    splitList(values.requiredCertifications).length ? 'Required certifications: ' + splitList(values.requiredCertifications).join(', ') : '',
    values.remoteAllowed ? 'Work arrangement: Remote.' : (splitList(values.allowedLocations).length ? 'Allowed work locations: ' + splitList(values.allowedLocations).join(', ') : ''),
  ].filter((line) => line !== '');
  return lines.join('\n');
};

export default function ATSConfig() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const queryJobId = searchParams.get('jobId') || '';
  const [jobs, setJobs] = useState<JobOption[]>([]);
  const [selectedJobId, setSelectedJobId] = useState(queryJobId);
  const [jobsLoading, setJobsLoading] = useState(true);
  const [loadingConfig, setLoadingConfig] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [configured, setConfigured] = useState(false);
  const [jdRole, setJdRole] = useState('');
  const [approvedJD, setApprovedJD] = useState<ApprovedJD | null>(null);
  const [jdLoading, setJdLoading] = useState(false);
  const [jdLoadError, setJdLoadError] = useState('');
  const [jdNotFound, setJdNotFound] = useState(false);
  const [jdDraft, setJdDraft] = useState<JDDraft | null>(null);
  const [jdDraftCreating, setJdDraftCreating] = useState(false);
  const [jdDraftApproving, setJdDraftApproving] = useState(false);
  const [saveError, setSaveError] = useState('');

  const [weights, setWeights] = useState<Record<WeightKey, number>>({ ...DEFAULT_WEIGHTS });
  const [recruitmentProfile, setRecruitmentProfile] = useState<RecruitmentProfile>('general_technical');
  const [minimumScore, setMinimumScore] = useState(60);
  const [strongMatchScore, setStrongMatchScore] = useState(80);
  const [minimumCoverage, setMinimumCoverage] = useState(80);
  const [requiredSkills, setRequiredSkills] = useState('');
  const [minimumExperience, setMinimumExperience] = useState('');
  const [minimumPracticalExperienceMonths, setMinimumPracticalExperienceMonths] = useState('');
  const [experienceRequired, setExperienceRequired] = useState(false);
  const [countedExperienceTypes, setCountedExperienceTypes] = useState<string[]>([...DEFAULT_COUNTED_EXPERIENCE_TYPES]);
  const [minimumEducation, setMinimumEducation] = useState('');
  const [educationFields, setEducationFields] = useState('');
  const [projectKeywords, setProjectKeywords] = useState('');
  const [requiredCertifications, setRequiredCertifications] = useState('');
  const [allowedLocations, setAllowedLocations] = useState('');
  const [remoteAllowed, setRemoteAllowed] = useState(false);

  const selectedJob = jobs.find((job) => String(job.id) === selectedJobId);
  const selectedJdLabel = JD_ROLES.find(([value]) => value === jdRole)?.[1] || '';
  const suggestedJdRole = suggestJdRole(selectedJob);
  const suggestedJdLabel = JD_ROLES.find(([value]) => value === suggestedJdRole)?.[1] || '';
  const jobRoleDescriptor = [selectedJob?.title, selectedJob?.employment_type].filter(Boolean).join(' ');
  const jdRoleMismatch = Boolean(
    selectedJob
      && jdRole
      && selectedJdLabel
      && (
        normalizeRoleFamily(selectedJob.title) !== normalizeRoleFamily(selectedJdLabel)
        || roleLevel(jobRoleDescriptor) !== roleLevel(selectedJdLabel)
      ),
  );

  useEffect(() => {
    let active = true;
    api.get('/jobs/')
      .then((response) => {
        const rows = response.data?.jobs || response.data?.items || [];
        if (!active) return;
        setJobs(rows);
        const initial = rows.some((job: JobOption) => String(job.id) === queryJobId)
          ? queryJobId
          : String(rows[0]?.id || '');
        setSelectedJobId(initial);
      })
      .catch((error) => {
        console.error('Failed to load jobs for ATS configuration', error);
        if (active) setLoadError('Jobs could not be loaded. Check your API connection and permissions.');
      })
      .finally(() => { if (active) setJobsLoading(false); });
    return () => { active = false; };
  }, [queryJobId]);

  useEffect(() => {
    if (!selectedJobId) return;
    let active = true;
    setLoadingConfig(true);
    setLoadError('');
    setJdRole('');
    setApprovedJD(null);
    setSaveError('');
    api.get('/jobs/' + encodeURIComponent(selectedJobId) + '/ats-config')
      .then((response) => {
        if (!active) return;
        const config = response.data || {};
        setConfigured(Boolean(config.configured));
        setJdRole(config.criteria?.jd_role || suggestJdRole(selectedJob));
        setJdDraft(null);
        const loadedWeights = { ...DEFAULT_WEIGHTS, ...(config.weights || {}) } as Record<WeightKey, number>;
        const loadedProfile = inferRecruitmentProfile(config.recruitment_profile, loadedWeights);
        const legacyFresherPreset = loadedProfile === 'fresher_internship'
          && config.criteria?.minimum_relevant_experience_months == null
          && Number(loadedWeights.experience) === 0;
        setWeights(legacyFresherPreset ? { ...PROFILE_PRESETS.fresher_internship.weights } : loadedWeights);
        setRecruitmentProfile(loadedProfile);
        setMinimumScore(Number(config.thresholds?.minimum_score ?? 60));
        setStrongMatchScore(Number(config.thresholds?.strong_match_score ?? 80));
        setMinimumCoverage(Number(config.thresholds?.minimum_evidence_coverage ?? 80));
        const criteria = config.criteria || {};
        setRequiredSkills(formatSkills(criteria.required_skills));
        setMinimumExperience(
          legacyFresherPreset || criteria.minimum_experience_years == null
            ? ''
            : String(criteria.minimum_experience_years),
        );
        setMinimumPracticalExperienceMonths(
          criteria.minimum_relevant_experience_months == null
            ? (legacyFresherPreset ? '3' : '')
            : String(criteria.minimum_relevant_experience_months),
        );
        setExperienceRequired(Boolean(criteria.experience_required));
        setCountedExperienceTypes(
          Array.isArray(criteria.counted_experience_types)
            ? criteria.counted_experience_types
            : [...DEFAULT_COUNTED_EXPERIENCE_TYPES],
        );
        setMinimumEducation(criteria.minimum_education_level || '');
        setEducationFields(listValue(criteria.relevant_education_fields));
        setProjectKeywords(listValue(criteria.project_keywords));
        setRequiredCertifications(listValue(criteria.required_certifications));
        setAllowedLocations(listValue(criteria.allowed_locations?.length ? criteria.allowed_locations : (criteria.location ? [criteria.location] : (selectedJob?.location ? [selectedJob.location] : []))));
        setRemoteAllowed(Boolean(criteria.remote_allowed));
      })
      .catch((error) => {
        console.error('Failed to load ATS configuration', error);
        if (active) setLoadError('Saved ATS configuration could not be loaded.');
      })
      .finally(() => { if (active) setLoadingConfig(false); });
    return () => { active = false; };
  }, [selectedJobId, selectedJob]);

  useEffect(() => {
    if (!jdRole) {
      setApprovedJD(null);
      setJdLoadError('');
      setJdNotFound(false);
      setJdLoading(false);
      return;
    }
    let active = true;
    setJdLoading(true);
    setApprovedJD(null);
    setJdNotFound(false);
    setJdLoadError('');
    api.get('/jds/' + encodeURIComponent(jdRole) + '/latest-approved')
      .then((response) => {
        if (!active) return;
        const jd = response.data;
        if (jd?.status !== 'approved' || typeof jd?.content !== 'string' || !jd.content.trim()) {
          setJdLoadError('No approved JD version with content exists for this role. Create and approve a JD before saving ATS configuration.');
          setApprovedJD(null);
        } else {
          setApprovedJD(jd);
        }
      })
      .catch((error) => {
        console.error('Failed to load approved JD preview', error);
        if (active) {
          setApprovedJD(null);
          setJdNotFound(error?.response?.status === 404);
          setJdLoadError(error?.response?.data?.detail || 'The latest approved JD could not be loaded. Check HR Admin access and the JD service.');
        }
      })
      .finally(() => { if (active) setJdLoading(false); });
    return () => { active = false; };
  }, [jdRole]);

  const totalWeight = useMemo(
    () => Object.values(weights).reduce((total, value) => total + Number(value || 0), 0),
    [weights],
  );
  const criterionCategories: Array<{ key: WeightKey; configured: boolean; weight: number; label: string }> = [
    { key: 'skills', configured: parseSkills(requiredSkills).length > 0, weight: weights.skills, label: 'Technical Skills' },
    { key: 'experience', configured: minimumExperience.trim() !== '' || minimumPracticalExperienceMonths.trim() !== '', weight: weights.experience, label: 'Relevant Experience' },
    { key: 'education', configured: Boolean(minimumEducation.trim() || educationFields.trim()), weight: weights.education, label: 'Education' },
    { key: 'projects', configured: projectKeywords.trim() !== '', weight: weights.projects, label: 'Projects' },
    { key: 'certifications', configured: requiredCertifications.trim() !== '', weight: weights.certifications, label: 'Certifications' },
    { key: 'location', configured: Boolean(allowedLocations.trim()) && !remoteAllowed, weight: weights.location, label: 'Location' },
  ];
  const zeroWeightCriteria = criterionCategories.filter((item) => item.configured && item.weight === 0);
  const unusedWeightCategories = criterionCategories.filter((item) => !item.configured && item.weight > 0);
  const hasWeightedCriterion = criterionCategories.some((item) => item.configured && item.weight > 0);
  const jdRequirementGaps = (() => {
    if (!approvedJD?.content || jdRoleMismatch) return [] as string[];
    const gaps: string[] = [];
    if (weights.skills > 0) {
      parseSkills(requiredSkills).forEach((item) => {
        if (!phraseInJd(approvedJD.content, item.name)) gaps.push('Skill: ' + item.name);
      });
    }
    if (weights.experience > 0 && minimumExperience.trim()) {
      const number = Number(minimumExperience);
      const yearPattern = new RegExp('(^|[^0-9])' + number + '\\s*\\+?\\s*(years?|yrs?)(?=$|[^A-Za-z])', 'i');
      const months = number * 12;
      const monthPattern = new RegExp('(^|[^0-9])' + months + '\\s*\\+?\\s*(months?|mos?)(?=$|[^A-Za-z])', 'i');
      const zeroMonthRange = number === 0 && /(^|[^0-9])0\s*(?:-|–|—|to)\s*\d+(?:\.\d+)?\s*(months?|mos?)(?=$|[^A-Za-z])/i.test(approvedJD.content);
      const entryLevel = number === 0 && /\b(fresher|intern|internship|entry[- ]level|no prior experience)\b/i.test(approvedJD.content);
      if (!yearPattern.test(approvedJD.content) && !monthPattern.test(approvedJD.content) && !zeroMonthRange && !entryLevel) {
        gaps.push('Experience: ' + minimumExperience + ' years (or an equivalent month-based/entry-level requirement)');
      }
    }
    if (weights.experience > 0 && minimumPracticalExperienceMonths.trim()) {
      const months = Number(minimumPracticalExperienceMonths);
      const monthPattern = new RegExp('(^|[^0-9])' + months + '\\s*\\+?\\s*(months?|mos?)(?=$|[^A-Za-z])', 'i');
      const practicalTerms = /\\b(intern(?:ship)?|trainee|apprentice(?:ship)?|practical experience|relevant experience)\\b/i;
      if (!monthPattern.test(approvedJD.content)) gaps.push('Experience: ' + months + ' months of relevant practical experience');
      if (!practicalTerms.test(approvedJD.content)) gaps.push('Experience: internships, apprenticeships, trainee roles or practical experience');
    }
    if (weights.education > 0) {
      if (minimumEducation.trim() && !phraseInJd(approvedJD.content, minimumEducation.trim())) gaps.push('Qualification: ' + minimumEducation.trim());
      splitList(educationFields).forEach((item) => {
        if (!phraseInJd(approvedJD.content, item)) gaps.push('Education field: ' + item);
      });
    }
    if (weights.projects > 0) splitList(projectKeywords).forEach((item) => {
      if (!phraseInJd(approvedJD.content, item)) gaps.push('Project: ' + item);
    });
    if (weights.certifications > 0) splitList(requiredCertifications).forEach((item) => {
      if (!phraseInJd(approvedJD.content, item)) gaps.push('Certification: ' + item);
    });
    if (weights.location > 0 && !remoteAllowed) splitList(allowedLocations).forEach((item) => {
      if (!phraseInJd(approvedJD.content, item)) gaps.push('Location: ' + item);
    });
    if (remoteAllowed && weights.location > 0) gaps.push('Remote roles must use 0% Location weight.');
    return gaps;
  })();
  const minimumExperienceValid = minimumExperience.trim() === ''
    || (Number.isFinite(Number(minimumExperience)) && Number(minimumExperience) >= 0 && Number(minimumExperience) <= 60);
  const minimumPracticalExperienceValid = minimumPracticalExperienceMonths.trim() === ''
    || (Number.isFinite(Number(minimumPracticalExperienceMonths))
      && Number(minimumPracticalExperienceMonths) >= 0
      && Number(minimumPracticalExperienceMonths) <= 720);
  const validationErrors = (() => {
    const errors: string[] = [];
    if (loadError) errors.push(loadError);
    if (!selectedJobId) errors.push('Select a job opening.');
    if (jobsLoading || loadingConfig) errors.push('Wait until the saved job configuration has finished loading.');
    if (!jdRole) errors.push('Select the approved Job Description role.');
    if (jdRoleMismatch) {
      errors.push('The selected JD template does not match this job. Switch to ' + (suggestedJdLabel || 'a matching role and seniority template') + ' before saving.');
    }
    if (jdLoading) errors.push('Wait until the approved Job Description finishes loading.');
    if (jdLoadError) errors.push(jdLoadError);
    if (jdRole && !approvedJD && !jdLoading && !jdLoadError) errors.push('An approved Job Description with content is required.');
    if (!Object.values(weights).every((value) => Number.isFinite(value) && value >= 0 && value <= 100)) {
      errors.push('Every category weight must be between 0 and 100.');
    }
    if (Math.abs(totalWeight - 100) >= 0.0001) errors.push('Category weights must total exactly 100%.');
    if (!minimumExperienceValid) errors.push('Minimum professional experience must be between 0 and 60 years.');
    if (!minimumPracticalExperienceValid) errors.push('Minimum practical experience must be between 0 and 720 months.');
    if (minimumPracticalExperienceMonths.trim() && countedExperienceTypes.length === 0) {
      errors.push('Select at least one practical experience type to include in scoring.');
    }
    if (minimumExperience.trim() && minimumPracticalExperienceMonths.trim()) {
      errors.push('Use either professional experience in years or practical experience in months, not both.');
    }
    if (minimumScore < 0 || minimumScore > 100) errors.push('Minimum screening score must be between 0 and 100.');
    if (strongMatchScore < minimumScore || strongMatchScore > 100) errors.push('Strong match score must be at least the minimum screening score and no more than 100.');
    if (minimumCoverage < 0 || minimumCoverage > 100) errors.push('Minimum evidence coverage must be between 0 and 100.');
    if (!hasWeightedCriterion) errors.push('Configure at least one requirement with a positive scoring weight.');
    if (!criterionCategories.some((item) => item.configured)) errors.push('Add at least one job-specific requirement.');
    if (unusedWeightCategories.length) {
      errors.push('Every positive weight must have an active requirement. Add requirements for ' + unusedWeightCategories.map((item) => item.label).join(', ') + ', or rebalance the weights across configured categories.');
    }
    if (jdRequirementGaps.length) {
      errors.push('The approved JD does not contain these active scoring requirements: ' + jdRequirementGaps.join('; ') + '. Update the approved JD or remove these requirements before saving.');
    }
    if (!parseSkills(requiredSkills).every((item) => Number.isInteger(item.importance) && item.importance >= 1 && item.importance <= 5)) {
      errors.push('Each skill importance must be a whole number from 1 to 5.');
    }
    return errors;
  })();
  const valid = validationErrors.length === 0;
  const readinessRows = criterionCategories.map((item) => {
    const prefixes: Record<WeightKey, string[]> = {
      skills: ['Skill:'],
      experience: ['Experience:'],
      education: ['Qualification:', 'Education field:'],
      projects: ['Project:'],
      certifications: ['Certification:'],
      location: ['Location:'],
    };
    const gaps = jdRequirementGaps.filter((gap) => prefixes[item.key].some((prefix) => gap.startsWith(prefix)));
    const configuredRequirements: Record<WeightKey, string> = {
      skills: parseSkills(requiredSkills).map((skill) => skill.name + ' (importance ' + skill.importance + ')').join(', '),
      experience: minimumExperience.trim()
        ? minimumExperience.trim() + ' professional years minimum'
        : minimumPracticalExperienceMonths.trim()
          ? minimumPracticalExperienceMonths.trim() + ' months of relevant practical experience; optional unless marked required'
          : '',
      education: [minimumEducation.trim(), ...splitList(educationFields)].filter(Boolean).join('; '),
      projects: splitList(projectKeywords).join(', '),
      certifications: splitList(requiredCertifications).join(', '),
      location: remoteAllowed ? 'Remote — excluded from scoring' : splitList(allowedLocations).join(', '),
    };
    let status = 'Ready';
    let detail = 'Configured requirement is present in the selected approved JD.';
    let tone = 'ready';
    if (item.weight === 0) {
      status = 'Not scored';
      detail = item.configured ? 'Requirement is retained as evidence context but has 0% scoring weight.' : 'This category is inactive at 0% weight.';
      tone = 'inactive';
    } else if (!item.configured) {
      status = 'Requirement missing';
      detail = 'Add a real job requirement or explicitly rebalance this category to 0%.';
      tone = 'blocked';
    } else if (jdRoleMismatch) {
      status = 'Wrong JD role';
      detail = 'The job and selected JD template have different role or seniority levels.';
      tone = 'blocked';
    } else if (jdLoading) {
      status = 'Checking JD';
      detail = 'Waiting for the approved JD content to load.';
      tone = 'pending';
    } else if (!approvedJD) {
      status = 'Approved JD required';
      detail = 'Create and approve a JD version for this role before saving.';
      tone = 'blocked';
    } else if (gaps.length) {
      status = gaps.length + ' JD mismatch' + (gaps.length === 1 ? '' : 'es');
      detail = gaps.join('; ');
      tone = 'blocked';
    }
    return { ...item, status, detail, tone, requirementSummary: configuredRequirements[item.key] || (item.weight > 0 ? 'No requirement entered' : 'Not configured') };
  });
  const readinessIssueCount = validationErrors.length;
  const canAttemptSave = Boolean(selectedJobId) && !jobsLoading && !loadingConfig && !saving;

  const applyProfile = (profile: RecruitmentProfile) => {
    setRecruitmentProfile(profile);
    if (profile !== 'custom') {
      setWeights({ ...PROFILE_PRESETS[profile].weights });
    }
    if (profile === 'fresher_internship') {
      setMinimumExperience('');
      setMinimumPracticalExperienceMonths('3');
      setExperienceRequired(false);
      setCountedExperienceTypes([...DEFAULT_COUNTED_EXPERIENCE_TYPES]);
    } else if (profile !== 'custom') {
      setMinimumPracticalExperienceMonths('');
      setExperienceRequired(false);
    }
  };

  const updateWeight = (key: WeightKey, value: string) => {
    const parsed = Number(value);
    setRecruitmentProfile('custom');
    setWeights((current) => ({ ...current, [key]: Number.isFinite(parsed) ? parsed : 0 }));
  };

  const handleReset = () => {
    setRecruitmentProfile('general_technical');
    setWeights({ ...PROFILE_PRESETS.general_technical.weights });
    setMinimumScore(60);
    setStrongMatchScore(80);
    setMinimumCoverage(80);
  };

  const rebalanceUnusedWeights = () => {
    const active = criterionCategories.filter((item) => item.configured);
    const sourceTotal = active.reduce((sum, item) => sum + item.weight, 0);
    if (!active.length || sourceTotal <= 0) {
      toast.error('Add at least one requirement and assign it a positive weight before rebalancing.');
      return;
    }
    const next = Object.fromEntries(
      (Object.keys(DEFAULT_WEIGHTS) as WeightKey[]).map((key) => [key, 0]),
    ) as Record<WeightKey, number>;
    const allocations = active.map((item, index) => {
      const exact = item.weight / sourceTotal * 100;
      const whole = Math.floor(exact);
      next[item.key] = whole;
      return { key: item.key, remainder: exact - whole, index };
    });
    const remaining = 100 - Object.values(next).reduce((sum, amount) => sum + amount, 0);
    allocations.sort((a, b) => b.remainder - a.remainder || a.index - b.index);
    for (let index = 0; index < remaining; index += 1) {
      next[allocations[index % allocations.length].key] += 1;
    }
    setWeights(next);
    setRecruitmentProfile('custom');
    toast.success('Unused weight redistributed across configured categories.');
  };

  const createJdDraftFromJob = async () => {
    if (!selectedJob || !jdRole) return;
    if (!selectedJob.description?.trim()) {
      toast.error('Add the full job description in Create Job before creating a JD draft.');
      return;
    }
    const content = makeJdDraftContent(selectedJob, {
      requiredSkills,
      minimumExperience,
      minimumPracticalExperienceMonths,
      minimumEducation,
      educationFields,
      projectKeywords,
      requiredCertifications,
      allowedLocations,
      remoteAllowed,
    });
    setJdDraftCreating(true);
    try {
      const response = await api.post('/jds/', { role: jdRole, content });
      const draft = response.data?.jd;
      if (!draft?.version_number) throw new Error('JD draft version was not returned by the API.');
      setJdDraft({ role: jdRole, version_number: draft.version_number, content, status: 'draft' });
      setJdNotFound(false);
      setJdLoadError('');
      toast.success('JD draft created. Review it before HR approval.');
    } catch (error: any) {
      const detail = error?.response?.data?.detail;
      toast.error(typeof detail === 'string' ? detail : error.message || 'Could not create the JD draft.');
    } finally {
      setJdDraftCreating(false);
    }
  };

  const approveJdDraft = async () => {
    if (!jdDraft || !jdRole) return;
    const editedContent = jdDraft.content.trim();
    if (editedContent.length < 20) {
      toast.error('The JD draft must contain at least 20 characters.');
      return;
    }
    setJdDraftApproving(true);
    try {
      // Persist the HR-edited draft before the explicit approval action.
      await api.put(
        '/jds/' + encodeURIComponent(jdRole) + '/' + encodeURIComponent(String(jdDraft.version_number)),
        { content: editedContent },
      );
      await api.post('/jds/' + encodeURIComponent(jdRole) + '/' + encodeURIComponent(String(jdDraft.version_number)) + '/approve');
      const response = await api.get('/jds/' + encodeURIComponent(jdRole) + '/latest-approved');
      setApprovedJD(response.data);
      setJdDraft(null);
      setJdNotFound(false);
      setJdLoadError('');
      toast.success('Reviewed JD saved and approved. Its version is now available for ATS configuration.');
    } catch (error: any) {
      const detail = error?.response?.data?.detail;
      toast.error(typeof detail === 'string' ? detail : 'Could not save and approve the JD. Check HR Admin access.');
    } finally {
      setJdDraftApproving(false);
    }
  };

  const handleSave = async () => {
    setSaveError('');
    if (!selectedJobId) {
      toast.error('Select a job before saving ATS configuration.');
      return;
    }
    if (!valid) {
      const message = validationErrors[0] || 'Review the ATS configuration before saving.';
      setSaveError(validationErrors.join(' '));
      toast.error(message);
      return;
    }
    setSaving(true);
    try {
      const skills = parseSkills(requiredSkills);
      await api.put('/jobs/' + encodeURIComponent(selectedJobId) + '/ats-config', {
        recruitment_profile: recruitmentProfile,
        weights,
        thresholds: {
          minimum_score: minimumScore,
          strong_match_score: strongMatchScore,
          minimum_evidence_coverage: minimumCoverage,
        },
        criteria: {
          jd_role: jdRole,
          required_skills: skills,
          minimum_experience_years: minimumExperience.trim() === '' ? null : Number(minimumExperience),
          minimum_relevant_experience_months: minimumPracticalExperienceMonths.trim() === '' ? null : Number(minimumPracticalExperienceMonths),
          experience_required: experienceRequired,
          counted_experience_types: countedExperienceTypes,
          minimum_education_level: minimumEducation.trim() || null,
          relevant_education_fields: splitList(educationFields),
          project_keywords: splitList(projectKeywords),
          required_certifications: splitList(requiredCertifications),
          location: remoteAllowed ? null : (splitList(allowedLocations)[0] || null),
          allowed_locations: remoteAllowed ? [] : splitList(allowedLocations),
          remote_allowed: remoteAllowed,
        },
      });
      setConfigured(true);
      toast.success('ATS configuration saved and approved for this job.');
    } catch (error: any) {
      console.error('Failed to save ATS configuration', error);
      const detail = error?.response?.data?.detail;
      const message = Array.isArray(detail)
        ? detail.map((item: any) => typeof item === 'string' ? item : item?.msg || JSON.stringify(item)).join('; ')
        : (typeof detail === 'string' ? detail : 'ATS configuration was not saved.');
      setSaveError(message);
      toast.error(message);
    } finally {
      setSaving(false);
    }
  };

  const categories: Array<{ key: WeightKey; label: string; description: string }> = [
    { key: 'skills', label: 'Technical Skills', description: 'Weighted requirement match using resume evidence' },
    { key: 'experience', label: 'Relevant Experience', description: "Verified employment and practical roles; Python counts only month-level dates found in the role's own cited resume excerpts" },
    { key: 'education', label: 'Education', description: 'Qualification level and relevant field' },
    { key: 'projects', label: 'Projects', description: 'Required project keywords in cited resume excerpts' },
    { key: 'certifications', label: 'Certifications', description: 'Required certifications backed by resume evidence' },
    { key: 'location', label: 'Location', description: 'Current or preferred work location and confirmed relocation preference; unknown suitability goes to HR review' },
  ];

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>ATS Configuration</h1>
          <div className="sub">Configure deterministic Python scoring rules for each job. Weights must total 100%.</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" onClick={handleReset} disabled={saving || loadingConfig}>Reset default weights</button>
          <button className="btn btn-primary" onClick={handleSave} disabled={!canAttemptSave}>
            {saving ? 'Saving…' : 'Save & approve'}
          </button>
        </div>
      </div>

      {loadError && <div className="alert alert-amber mb-20" role="alert">{loadError}</div>}
      {saveError && <div className="alert alert-amber mb-20" role="alert">{saveError}</div>}
      {!valid && !jobsLoading && !loadingConfig && (
        <div className="alert alert-amber mb-20" role="status">
          <b>Save requirements:</b>
          <ul className="list-disc pl-20 mt-6">
            {validationErrors.map((message) => <li key={message}>{message}</li>)}
          </ul>
        </div>
      )}
      <nav className="ats-config-steps" aria-label="ATS configuration steps">
        <a href="#ats-job-profile"><span>01</span><strong>Job & profile</strong></a>
        <a href="#ats-jd-approval-title"><span>02</span><strong>JD approval</strong></a>
        <a href="#ats-scoring-rules"><span>03</span><strong>Scoring rules</strong></a>
        <a href="#ats-readiness-title"><span>04</span><strong>Final validation</strong></a>
      </nav>
      <section id="ats-job-profile" className="card card-pad mb-16">
        <div className="field" style={{ marginBottom: 0 }}>
          <label htmlFor="ats-job-select">Job opening</label>
          <select id="ats-job-select" value={selectedJobId} onChange={(event) => setSelectedJobId(event.target.value)} disabled={jobsLoading || jobs.length === 0}>
            {jobs.length === 0 && <option value="">No jobs available</option>}
            {jobs.map((job) => <option key={job.id} value={String(job.id)}>{job.title} · #{job.id}{job.status ? ' (' + job.status + ')' : ''}</option>)}
          </select>
        </div>
        <div className="field mt-16" style={{ marginBottom: 0 }}>
          <label htmlFor="ats-recruitment-profile">Recruitment profile</label>
          <select
            id="ats-recruitment-profile"
            value={recruitmentProfile}
            onChange={(event) => applyProfile(event.target.value as RecruitmentProfile)}
            disabled={jobsLoading || loadingConfig || saving}
          >
            {PRESET_ENTRIES.map(([value, preset]) => (
              <option key={value} value={value}>{preset.label}</option>
            ))}
            <option value="custom">Custom weights</option>
          </select>
          <div className="text-xs text-slate mt-8">
            {recruitmentProfile === 'custom'
              ? 'Custom weights are retained for this job. Any manual slider change switches the profile to Custom.'
              : PROFILE_PRESETS[recruitmentProfile].description}
          </div>
        </div>
        {selectedJob && (
          <div className="ats-job-summary" aria-label="Selected job details">
            <div className="ats-job-summary__main">
              <strong>{selectedJob.title}</strong>
              <p>{selectedJob.description?.trim() ? 'Job description available' : 'Job description missing — add it in Manage Jobs to create a job-specific JD draft.'}</p>
            </div>
            <div className="ats-job-summary__item">
              <span>Job ID</span>
              <strong>#{selectedJob.id}</strong>
            </div>
            <div className="ats-job-summary__item">
              <span>Job status</span>
              <strong>{selectedJob.status || 'Not set'}</strong>
            </div>
            <div className="ats-job-summary__item">
              <span>Employment</span>
              <strong>{selectedJob.employment_type?.replaceAll('_', ' ') || 'Not set'}</strong>
            </div>
            <div className="ats-job-summary__item">
              <span>Department / location</span>
              <strong>{[selectedJob.department, selectedJob.location].filter(Boolean).join(' · ') || 'Not set'}</strong>
            </div>
          </div>
        )}
      </section>

      {selectedJob && (
        <details className="card card-pad ats-architecture-note mb-16">
          <summary>How this ATS setup is connected</summary>
          <div className="grid-3 mt-12">
            <div>
              <b className="text-sm">1. Job opening</b>
              <p className="text-xs text-slate mt-6">The posting created in Manage Jobs. Its description and structured fields are stored with the job record.</p>
            </div>
            <div>
              <b className="text-sm">2. Approved JD template</b>
              <p className="text-xs text-slate mt-6">A separate, versioned role document currently used as the reference source for screening.</p>
            </div>
            <div>
              <b className="text-sm">3. Scoring criteria</b>
              <p className="text-xs text-slate mt-6">Concrete requirements Python checks against cited resume evidence. The weights above determine each category’s contribution.</p>
            </div>
          </div>
          <p className="text-xs text-slate mt-12">
            For a new configuration, required skills, minimum experience, education and location are prefilled from the job record. Project keywords and certifications are configured separately. Confirm that every criterion belongs to the approved JD before saving.
          </p>
        </details>
      )}


      {!jobsLoading && !loadingConfig && selectedJob && (
        <section className="card card-pad ats-jd-approval mb-16" aria-labelledby="ats-jd-approval-title">
          <div className="ats-jd-approval__header">
            <div>
              <div className="ats-readiness__eyebrow">Job description workflow</div>
              <h2 id="ats-jd-approval-title">JD approval</h2>
              <p>Create, review and approve the job description used by ATS screening. Approval stays on this page and is separate from saving the ATS weights.</p>
            </div>
            <span className={
              jdDraft ? 'ats-status-pill is-pending'
                : approvedJD && !jdRoleMismatch && jdRequirementGaps.length === 0 ? 'ats-status-pill is-ready'
                  : 'ats-status-pill is-blocked'
            }>
              {jdDraft ? 'Draft · Review required'
                : approvedJD && !jdRoleMismatch && jdRequirementGaps.length === 0 ? 'JD Approved · v' + approvedJD.version_number
                  : approvedJD ? 'Approved JD needs alignment'
                    : jdLoading ? 'Checking approval' : 'Approval required'}
            </span>
          </div>

          <div className="field ats-jd-role-select">
            <label htmlFor="approved-jd-role">Approved JD role and seniority</label>
            <select id="approved-jd-role" value={jdRole}
              onChange={(event) => { setJdRole(event.target.value); setJdDraft(null); setSaveError(''); }}
              disabled={Boolean(jdDraft) || saving || jdDraftCreating || jdDraftApproving}>
              <option value="">Select the role matching this job</option>
              {JD_ROLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            <p className="text-xs text-slate">Choose the same role and level as the selected job. This controls which approved JD version is used for screening.</p>
          </div>

          {!jdRole && (
            <div className="ats-jd-approval__notice is-warning" role="status">
              Select the matching JD role above to load its approved version or create a job-specific draft.
            </div>
          )}

          {jdLoading && (
            <div className="ats-jd-approval__notice" role="status">
              Checking the latest approved JD for {selectedJdLabel || jdRole}…
            </div>
          )}

          {jdLoadError && !jdLoading && !jdDraft && (
            <div className="ats-jd-approval__notice is-warning" role="status">
              <strong>{jdNotFound ? 'No approved JD exists for this role.' : 'The approved JD could not be loaded.'}</strong>
              <p>{jdLoadError}</p>
            </div>
          )}

          {jdRoleMismatch && (
            <div className="ats-jd-approval__notice is-warning" role="alert">
              <strong>Correct the JD role before creating or approving a version.</strong>
              <p>The selected job and JD template do not match. Use the recommended role in Configuration readiness above.</p>
            </div>
          )}

          {!jdDraft && !approvedJD && jdNotFound && (
            <div className="ats-jd-approval__actions">
              <div>
                <strong>Step 1 — Create a job-specific JD draft</strong>
                <p>The draft uses the selected job description and current screening criteria. Review and edit it before approval.</p>
                {!selectedJob.description?.trim() && <p className="is-warning-text">Add the complete job description in Manage Jobs first.</p>}
              </div>
              <button className="btn btn-outline" type="button"
                onClick={() => void createJdDraftFromJob()}
                disabled={jdDraftCreating || !selectedJob.description?.trim() || !jdRole || jdRoleMismatch}>
                {jdDraftCreating ? 'Creating draft…' : 'Create JD draft'}
              </button>
              <div className="ats-jd-approval__approve-placeholder">
                <button className="btn btn-primary" type="button" disabled>Approve JD</button>
                <span>Available after a draft has been created and reviewed.</span>
              </div>
            </div>
          )}

          {approvedJD && !jdDraft && (
            <div className="ats-jd-approval__approved">
              <div>
                <strong>Approved reference: {selectedJdLabel || jdRole} · Version {approvedJD.version_number}</strong>
                <p>
                  {jdRoleMismatch
                    ? 'This approved JD belongs to a different role or seniority. It cannot be used for this job.'
                    : jdRequirementGaps.length
                      ? jdRequirementGaps.length + ' active requirement(s) still need alignment with this approved JD.'
                      : configured
                        ? 'This job has an HR-approved ATS configuration pinned to its saved JD version.'
                        : 'The JD is approved. Review the six scoring criteria and save the ATS configuration to enable screening.'}
                </p>
              </div>
              {(jdRequirementGaps.length > 0 || jdRoleMismatch || !configured) && (
                <button className="btn btn-outline" type="button"
                  onClick={() => void createJdDraftFromJob()}
                  disabled={jdDraftCreating || !selectedJob.description?.trim() || !jdRole || jdRoleMismatch}>
                  {jdDraftCreating ? 'Creating draft…' : 'Create new JD version'}
                </button>
              )}
            </div>
          )}

          {jdDraft && (
            <div className="ats-jd-draft">
              <div className="ats-jd-draft__header">
                <div>
                  <b>Draft JD v{jdDraft.version_number}</b>
                  <p>Step 2 — Review and edit this content. It is still a draft and cannot be used for screening until HR approves it.</p>
                </div>
                <span className="ats-status-pill is-pending">Draft · Not approved</span>
              </div>
              <label htmlFor="jd-draft-content">Job description for HR review</label>
              <textarea id="jd-draft-content" rows={14} value={jdDraft.content}
                onChange={(event) => setJdDraft((current) => current ? { ...current, content: event.target.value } : current)}
                disabled={jdDraftApproving} />
              <div className="ats-jd-approval__actions ats-jd-approval__actions--bottom">
                <div>
                  <strong>Step 3 — Approve this reviewed version</strong>
                  <p>Clicking Approve JD first saves your edits and then approves this exact version. Older approved JD versions are not overwritten.</p>
                </div>
                <button className="btn btn-primary" type="button"
                  onClick={() => void approveJdDraft()}
                  disabled={jdDraftApproving || jdDraft.content.trim().length < 20}>
                  {jdDraftApproving ? 'Saving and approving…' : 'Approve JD'}
                </button>
              </div>
            </div>
          )}

          {approvedJD && (
            <details className="ats-jd-approval__preview">
              <summary>Preview approved JD v{approvedJD.version_number}</summary>
              <pre>{approvedJD.content}</pre>
            </details>
          )}
        </section>
      )}

      {jobsLoading || loadingConfig ? (
        <div className="card card-pad mb-16" role="status">Loading saved ATS configuration and job details…</div>
      ) : null}

      {!jobsLoading && !loadingConfig && selectedJobId && (
        <section className="card card-pad ats-readiness mb-16" aria-labelledby="ats-readiness-title">
          <div className="ats-readiness__header">
            <div>
              <div className="ats-readiness__eyebrow">Pre-save validation</div>
              <h2 id="ats-readiness-title">Configuration readiness</h2>
              <p>Every category with positive weight must have a real requirement that is present in the matching approved JD.</p>
            </div>
            <span className={valid ? 'ats-status-pill is-ready' : 'ats-status-pill is-blocked'}>
              {valid ? 'Ready to save and approve' : readinessIssueCount + ' item' + (readinessIssueCount === 1 ? '' : 's') + ' to fix'}
            </span>
          </div>

          {jdRoleMismatch && (
            <div className="ats-readiness__role-alert" role="alert">
              <div>
                <strong>Wrong JD role or seniority selected</strong>
                <p>
                  This job is <b>{selectedJob?.title}</b>{selectedJob?.employment_type ? ' (' + selectedJob.employment_type.replaceAll('_', ' ').toLowerCase() + ')' : ''},
                  but the selected template is <b>{selectedJdLabel}</b>. The JD comparison is paused until the role is corrected.
                </p>
                {suggestedJdRole && (
                  <p className="ats-readiness__recommendation">
                    Recommended template: <b>{suggestedJdLabel}</b>. Switching only changes this editor selection; HR must still review the JD and save the ATS configuration.
                  </p>
                )}
              </div>
              {suggestedJdRole && suggestedJdRole !== jdRole && (
                <button className="btn btn-primary btn-sm" type="button"
                  onClick={() => { setJdRole(suggestedJdRole); setJdDraft(null); setSaveError(''); }}
                  disabled={saving || jdDraftCreating || jdDraftApproving}>
                  Use {suggestedJdLabel}
                </button>
              )}
            </div>
          )}

          <div className="ats-readiness__grid">
            {readinessRows.map((item) => (
              <article className="ats-readiness__item" key={item.key}>
                <div className="ats-readiness__item-head">
                  <strong>{item.label}</strong>
                  <b className="mono">{item.weight}%</b>
                </div>
                <span className={'ats-status-pill is-' + item.tone}>{item.status}</span>
                <div className="ats-readiness__item-field">
                  <span>Configured requirement</span>
                  <p>{item.requirementSummary}</p>
                </div>
                <p className="ats-readiness__item-detail">{item.detail}</p>
              </article>
            ))}
          </div>

          {unusedWeightCategories.length > 0 && (
            <div className="ats-readiness__action">
              <div>
                <strong>Unassigned scoring weight</strong>
                <p>{unusedWeightCategories.map((item) => item.label + ' (' + item.weight + '%)').join(', ')} have positive weight but no requirement. Add real requirements or redistribute these percentages.</p>
              </div>
              <button className="btn btn-outline btn-sm" type="button" onClick={rebalanceUnusedWeights}
                disabled={saving || loadingConfig}>
                Rebalance across configured categories
              </button>
            </div>
          )}

          {jdRequirementGaps.length > 0 && approvedJD && (
            <details className="ats-readiness__details">
              <summary>Requirements not found in approved JD v{approvedJD.version_number} ({jdRequirementGaps.length})</summary>
              <ul>{jdRequirementGaps.map((item) => <li key={item}>{item}</li>)}</ul>
              <p>Validation uses explicit phrase checks. Add these requirements to the job-specific JD draft and approve the corrected version, or edit/remove a criterion that is not part of this role.</p>
            </details>
          )}

          {zeroWeightCriteria.length > 0 && (
            <p className="ats-readiness__note">
              0% categories are retained in candidate evidence extraction but do not affect the ATS score or JD validation: {zeroWeightCriteria.map((item) => item.label).join(', ')}.
            </p>
          )}

          {!valid && (
            <details className="ats-readiness__details">
              <summary>View all {validationErrors.length} save blockers</summary>
              <ol>{validationErrors.map((message) => <li key={message}>{message}</li>)}</ol>
            </details>
          )}
          {valid && (
            <p className="ats-readiness__success">
              The selected role, approved JD, active requirements, six weights and thresholds pass frontend validation. HR Admin approval is still required to activate this configuration.
            </p>
          )}
          {!configured && (
            <p className="ats-readiness__note">This is a proposed configuration. It will not be active until an HR Admin saves and approves it.</p>
          )}
        </section>
      )}
      <div id="ats-scoring-rules" className="ats-config-top-grid">
        <section className="card card-pad">
          <div className="section-title">Weighted scoring criteria</div>
          <p className="text-xs text-slate mb-12">
            Gemini extracts all six resume categories for every candidate, regardless of scoring weight. These percentages control only the deterministic ATS score; a 0% category is still available in the candidate evidence profile.
          </p>
          {categories.map((category) => (
            <div className="field" key={category.key}>
              <div className="flex justify-between items-center">
                <label htmlFor={'weight-' + category.key}>{category.label}</label>
                <b className="mono">{weights[category.key]}%</b>
              </div>
              <input
                id={'weight-' + category.key}
                type="range"
                min="0"
                max="100"
                step="1"
                value={weights[category.key]}
                onChange={(event) => updateWeight(category.key, event.target.value)}
              />
              {category.key === 'location' && remoteAllowed && (
                <div className="text-xs text-slate">Remote is enabled, so location must have 0% weight. The backend will reject a positive location weight for a remote role; explicitly redistribute it before saving.</div>
              )}
              <div className="text-xs text-slate">{category.description}</div>
            </div>
          ))}
          <div className="divider" />
          <div className="flex justify-between items-center">
            <b>Total configured weight</b>
            <b className="mono" style={{ color: Math.abs(totalWeight - 100) < 0.0001 ? 'var(--green)' : 'var(--red)' }}>{totalWeight}%</b>
          </div>
          <div
            role="progressbar"
            aria-label="ATS weight allocation"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.min(100, Math.max(0, totalWeight))}
            style={{ display: 'flex', height: 12, overflow: 'hidden', borderRadius: 999, background: '#E8EDF4', marginTop: 10 }}
          >
            {categories.map((category, index) => (
              <div
                key={category.key}
                title={category.label + ': ' + weights[category.key] + '%'}
                style={{ width: Math.max(0, weights[category.key]) + '%', background: ['#3156A6', '#159A83', '#D49A32', '#7C66B5', '#C45B66', '#718096'][index] }}
              />
            ))}
          </div>
          <p className="text-xs text-slate mt-8">
            {Math.abs(totalWeight - 100) < 0.0001
              ? '100% allocated. The backend rejects any configuration whose six weights do not total exactly 100%.'
              : 'The weights must add up to exactly 100% before this configuration can be saved.'}
          </p>
          <p className="text-xs text-slate mt-8">Python calculates the score. Gemini supplies structured evidence; it does not decide the candidate’s score.</p>
        </section>

          <section className="card card-pad">
            <div className="section-title">Screening thresholds</div>
            <div className="field">
              <div className="flex justify-between"><label htmlFor="minimum-score">Minimum screening score</label><b className="mono">{minimumScore}/100</b></div>
              <input id="minimum-score" type="range" min="0" max="100" value={minimumScore} onChange={(event) => setMinimumScore(Number(event.target.value))} />
            </div>
            <div className="field">
              <div className="flex justify-between"><label htmlFor="strong-score">Strong match score</label><b className="mono">{strongMatchScore}/100</b></div>
              <input id="strong-score" type="range" min={minimumScore} max="100" value={strongMatchScore} onChange={(event) => setStrongMatchScore(Number(event.target.value))} />
            </div>
            <div className="field">
              <div className="flex justify-between"><label htmlFor="minimum-coverage">Minimum evidence coverage</label><b className="mono">{minimumCoverage}%</b></div>
              <input id="minimum-coverage" type="range" min="0" max="100" value={minimumCoverage} onChange={(event) => setMinimumCoverage(Number(event.target.value))} />
            </div>
            <p className="text-xs text-slate">A score remains Pending until enough configured scoring weight has supporting evidence.</p>
          </section>
      </div>

      <section className="card card-pad ats-criteria-card mt-16" id="ats-structured-requirements">
            <div className="section-title">Structured scoring requirements</div>
            <p className="text-xs text-slate mb-12">
              This is not a second weight setting. It defines the evidence Python looks for in each resume. The job form supplies the basic skills, experience, education and location defaults; review them against the approved JD below.
            </p>
            <div className="ats-criteria-grid">
            <div className="field">
              <label htmlFor="required-skills">Required skills, aliases, and importance</label>
              <textarea id="required-skills" rows={4} value={requiredSkills} onChange={(event) => setRequiredSkills(event.target.value)} placeholder={'Python | py, python3 | 5\nFastAPI | fast api | 3'} />
              <div className="text-xs text-slate">One skill per line: <code>name | aliases separated by commas | importance 1–5</code>. A skill counts only when its alias appears in a cited resume excerpt.</div>
            </div>
            <div className="field">
              <label htmlFor="minimum-experience">Minimum relevant experience (years)</label>
              <input id="minimum-experience" type="number" min="0" max="60" step="0.5" value={minimumExperience} onChange={(event) => setMinimumExperience(event.target.value)} placeholder="Use for professional employment requirements" />
              <div className="text-xs text-slate">For fresher roles, use the practical-experience target below instead of full-time years.</div>
            </div>
            <div className="field">
              <label htmlFor="minimum-practical-experience">Minimum relevant practical experience (months)</label>
              <input id="minimum-practical-experience" type="number" min="0" max="720" step="1" value={minimumPracticalExperienceMonths} onChange={(event) => setMinimumPracticalExperienceMonths(event.target.value)} placeholder="e.g. 3 months; leave blank if not scored" />
              <label className="mt-8" style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 500 }}>
                <input type="checkbox" checked={experienceRequired} onChange={(event) => setExperienceRequired(event.target.checked)} />
                Practical experience is mandatory for this job
              </label>
              <div className="text-xs text-slate">Choose which role types qualify. Role type, relevance and duration must be supported by cited resume excerpts. Month-level dates are counted only when those dates appear in the same role's cited excerpts; year-only dates require HR review.</div>
              <div className="grid-2 mt-8">
                {EXPERIENCE_TYPE_OPTIONS.map(([value, label]) => (
                  <label key={value} className="text-sm" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <input
                      type="checkbox"
                      checked={countedExperienceTypes.includes(value)}
                      onChange={(event) => setCountedExperienceTypes((current) =>
                        event.target.checked
                          ? [...current, value]
                          : current.filter((item) => item !== value),
                      )}
                    />
                    {label}
                  </label>
                ))}
              </div>
              <div className="text-xs text-slate mt-6">For a fresher, no qualifying record means Experience is excluded from the score when optional; it does not become zero.</div>
            </div>
            <div className="field">
              <label htmlFor="minimum-education">Minimum qualification</label>
              <input id="minimum-education" value={minimumEducation} onChange={(event) => setMinimumEducation(event.target.value)} placeholder="Bachelor, Master, Diploma…" />
            </div>
            <div className="field">
              <label htmlFor="education-fields">Relevant education fields</label>
              <input id="education-fields" value={educationFields} onChange={(event) => setEducationFields(event.target.value)} placeholder="Computer Science, Information Technology" />
            </div>
            <div className="field">
              <label htmlFor="project-keywords">Project requirements / keywords</label>
              <textarea id="project-keywords" rows={2} value={projectKeywords} onChange={(event) => setProjectKeywords(event.target.value)} placeholder="Optional — enter actual JD project requirements" />
            </div>
            <div className="field">
              <label htmlFor="certification-requirements">Required certifications</label>
              <input id="certification-requirements" value={requiredCertifications} onChange={(event) => setRequiredCertifications(event.target.value)} placeholder="Optional — enter required certifications from the JD" />
            </div>
            <div className="field">
              <label htmlFor="allowed-locations">Allowed work locations</label>
              <input id="allowed-locations" value={allowedLocations} onChange={(event) => setAllowedLocations(event.target.value)} placeholder="Hyderabad, Bengaluru" disabled={remoteAllowed} />
            </div>
            </div>
            <label className="flex items-center gap-8 text-sm">
              <input
                type="checkbox"
                checked={remoteAllowed}
                onChange={(event) => {
                  const enabled = event.target.checked;
                  setRemoteAllowed(enabled);
                  if (enabled) setAllowedLocations('');
                }}
              />
              Remote role — exclude location from ATS scoring
            </label>
            {remoteAllowed && (
              <p className="text-xs text-slate mt-6">
                Location must be 0% for a remote role. Reallocate the weight to another configured category before saving.
              </p>
            )}
      </section>

      <div className="ats-config-footer flex gap-8 justify-end mt-20">
        <button className="btn btn-outline" onClick={() => navigate('/jobs')}>Back to Jobs</button>
        <button className="btn btn-primary" onClick={handleSave} disabled={!canAttemptSave}>
          {saving ? 'Saving…' : 'Save & approve configuration'}
        </button>
      </div>
      {!selectedJobId && !jobsLoading && <div className="alert alert-amber mt-16">Create a job first. <Link to="/jobs/new" className="underline font-semibold">Create job</Link></div>}
    </div>
  );
}
