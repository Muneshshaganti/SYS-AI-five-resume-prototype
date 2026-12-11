import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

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
    description: 'Prioritizes skills and practical projects. Full-time experience and location are not scored.',
    weights: { skills: 40, experience: 0, education: 20, projects: 35, certifications: 5, location: 0 },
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
  .replace(/\b(intern|internship|fresher|graduate|junior|senior|lead|architect)\b/g, ' ')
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
  const escaped = phrase.trim().replace(/[.*+?^\u0024{}()|[\]\\]/g, '\\const roleLevel = (value: string) => {
  const normalized = value.toLowerCase();
  if (/\b(intern|internship)\b/.test(normalized)) return 'internship';
  if (/\b(fresher|graduate|entry level)\b/.test(normalized)) return 'fresher';
  if (/\bjunior\b/.test(normalized)) return 'junior';
  if (/\bsenior\b/.test(normalized)) return 'senior';
  if (/\b(lead|architect)\b/.test(normalized)) return 'lead';
  return 'unspecified';
};
');
  return Boolean(escaped) && new RegExp('(^|[^A-Za-z0-9])' + escaped + '($|[^A-Za-z0-9])', 'i').test(text);
};

const makeJdDraftContent = (job: JobOption, values: {
  requiredSkills: string;
  minimumExperience: string;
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
    'HR-reviewed structured screening criteria:',
    skillNames.length ? 'Required skills: ' + skillNames.join(', ') : '',
    values.minimumExperience.trim() ? 'Minimum relevant experience: ' + values.minimumExperience.trim() + '+ years' : '',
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
  const [minimumEducation, setMinimumEducation] = useState('');
  const [educationFields, setEducationFields] = useState('');
  const [projectKeywords, setProjectKeywords] = useState('');
  const [requiredCertifications, setRequiredCertifications] = useState('');
  const [allowedLocations, setAllowedLocations] = useState('');
  const [remoteAllowed, setRemoteAllowed] = useState(false);

  const selectedJob = jobs.find((job) => String(job.id) === selectedJobId);
  const selectedJdLabel = JD_ROLES.find(([value]) => value === jdRole)?.[1] || '';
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
        setWeights(loadedWeights);
        setRecruitmentProfile(inferRecruitmentProfile(config.recruitment_profile, loadedWeights));
        setMinimumScore(Number(config.thresholds?.minimum_score ?? 60));
        setStrongMatchScore(Number(config.thresholds?.strong_match_score ?? 80));
        setMinimumCoverage(Number(config.thresholds?.minimum_evidence_coverage ?? 80));
        const criteria = config.criteria || {};
        setRequiredSkills(formatSkills(criteria.required_skills));
        setMinimumExperience(criteria.minimum_experience_years == null ? '' : String(criteria.minimum_experience_years));
        setMinimumEducation(criteria.minimum_education_level || '');
        setEducationFields(listValue(criteria.relevant_education_fields));
        setProjectKeywords(listValue(criteria.project_keywords));
        setRequiredCertifications(listValue(criteria.required_certifications));
        setAllowedLocations(listValue(criteria.allowed_locations || (criteria.location ? [criteria.location] : [])));
        setRemoteAllowed(Boolean(criteria.remote_allowed));
      })
      .catch((error) => {
        console.error('Failed to load ATS configuration', error);
        if (active) setLoadError('Saved ATS configuration could not be loaded.');
      })
      .finally(() => { if (active) setLoadingConfig(false); });
    return () => { active = false; };
  }, [selectedJobId, selectedJob?.title, selectedJob?.employment_type]);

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
  const criterionCategories = [
    { configured: parseSkills(requiredSkills).length > 0, weight: weights.skills, label: 'Technical Skills' },
    { configured: minimumExperience.trim() !== '', weight: weights.experience, label: 'Relevant Experience' },
    { configured: Boolean(minimumEducation.trim() || educationFields.trim()), weight: weights.education, label: 'Education' },
    { configured: projectKeywords.trim() !== '', weight: weights.projects, label: 'Projects' },
    { configured: requiredCertifications.trim() !== '', weight: weights.certifications, label: 'Certifications' },
    { configured: Boolean(allowedLocations.trim()) && !remoteAllowed, weight: weights.location, label: 'Location' },
  ];
  const zeroWeightCriteria = criterionCategories.filter((item) => item.configured && item.weight === 0);
  const unusedWeightCategories = criterionCategories.filter((item) => !item.configured && item.weight > 0);
  const hasWeightedCriterion = criterionCategories.some((item) => item.configured && item.weight > 0);
  const jdRequirementGaps = (() => {
    if (!approvedJD?.content) return [] as string[];
    const gaps: string[] = [];
    if (weights.skills > 0) {
      parseSkills(requiredSkills).forEach((item) => {
        if (!phraseInJd(approvedJD.content, item.name)) gaps.push('Skill: ' + item.name);
      });
    }
    if (weights.experience > 0 && minimumExperience.trim()) {
      const number = Number(minimumExperience);
      const pattern = new RegExp('(^|[^0-9])' + number + '\\s*\\+?\\s*(years?|yrs?)(?=$|[^A-Za-z])', 'i');
      if (!pattern.test(approvedJD.content)) gaps.push('Experience: ' + minimumExperience + ' years');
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
  const validationErrors = (() => {
    const errors: string[] = [];
    if (loadError) errors.push(loadError);
    if (!selectedJobId) errors.push('Select a job opening.');
    if (jobsLoading || loadingConfig) errors.push('Wait until the saved job configuration has finished loading.');
    if (!jdRole) errors.push('Select the approved Job Description role.');
    if (jdLoading) errors.push('Wait until the approved Job Description finishes loading.');
    if (jdLoadError) errors.push(jdLoadError);
    if (jdRole && !approvedJD && !jdLoading && !jdLoadError) errors.push('An approved Job Description with content is required.');
    if (!Object.values(weights).every((value) => Number.isFinite(value) && value >= 0 && value <= 100)) {
      errors.push('Every category weight must be between 0 and 100.');
    }
    if (Math.abs(totalWeight - 100) >= 0.0001) errors.push('Category weights must total exactly 100%.');
    if (!minimumExperienceValid) errors.push('Minimum experience must be between 0 and 60 years.');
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
  const canAttemptSave = Boolean(selectedJobId) && !jobsLoading && !loadingConfig && !saving;

  const applyProfile = (profile: RecruitmentProfile) => {
    setRecruitmentProfile(profile);
    if (profile !== 'custom') {
      setWeights({ ...PROFILE_PRESETS[profile].weights });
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
    const next = Object.fromEntries((Object.keys(DEFAULT_WEIGHTS) as WeightKey[]).map((key) => [key, 0])) as Record<WeightKey, number>;
    const allocations = active.map((item, index) => {
      const exact = item.weight / sourceTotal * 100;
      const whole = Math.floor(exact);
      next[item.label === 'Technical Skills' ? 'skills'
        : item.label === 'Relevant Experience' ? 'experience'
          : item.label === 'Education' ? 'education'
            : item.label === 'Projects' ? 'projects'
              : item.label === 'Certifications' ? 'certifications' : 'location'] = whole;
      return { key: item.label === 'Technical Skills' ? 'skills'
        : item.label === 'Relevant Experience' ? 'experience'
          : item.label === 'Education' ? 'education'
            : item.label === 'Projects' ? 'projects'
              : item.label === 'Certifications' ? 'certifications' : 'location' as WeightKey, remainder: exact - whole, index };
    });
    let remaining = 100 - Object.values(next).reduce((sum, amount) => sum + amount, 0);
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
    setJdDraftApproving(true);
    try {
      await api.post('/jds/' + encodeURIComponent(jdRole) + '/' + encodeURIComponent(String(jdDraft.version_number)) + '/approve');
      const response = await api.get('/jds/' + encodeURIComponent(jdRole) + '/latest-approved');
      setApprovedJD(response.data);
      setJdDraft(null);
      setJdNotFound(false);
      setJdLoadError('');
      toast.success('JD approved. Its version is now available for ATS configuration.');
    } catch (error: any) {
      const detail = error?.response?.data?.detail;
      toast.error(typeof detail === 'string' ? detail : 'Could not approve the JD. Check HR Admin access.');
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
    { key: 'experience', label: 'Relevant Experience', description: 'Verified years compared with the job minimum' },
    { key: 'education', label: 'Education', description: 'Qualification level and relevant field' },
    { key: 'projects', label: 'Projects', description: 'Required project keywords in cited resume excerpts' },
    { key: 'certifications', label: 'Certifications', description: 'Required certifications backed by resume evidence' },
    { key: 'location', label: 'Location', description: 'Exact match against approved work locations' },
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
            {saving ? 'Saving…' : 'Save Configuration'}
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
      <div className="card card-pad mb-16">
        <div className="field" style={{ marginBottom: 0 }}>
          <label htmlFor="ats-job-select">Job opening</label>
          <select id="ats-job-select" value={selectedJobId} onChange={(event) => setSelectedJobId(event.target.value)} disabled={jobsLoading || jobs.length === 0}>
            {jobs.length === 0 && <option value="">No jobs available</option>}
            {jobs.map((job) => <option key={job.id} value={String(job.id)}>{job.title} {job.status ? '(' + job.status + ')' : ''}</option>)}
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
      </div>

      {selectedJob && (
        <section className="card card-pad mb-16">
          <div className="section-title">How this ATS setup is connected</div>
          <div className="grid-3">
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
        </section>
      )}

      {jdRoleMismatch && (
        <div className="alert alert-amber mb-16" role="alert">
          <b>Check the JD mapping:</b> this job is “{selectedJob?.title}” ({selectedJob?.employment_type || 'employment type not set'}), but the scoring template is “{selectedJdLabel}”. The job posting and approved JD are separate records. Confirm that the role and seniority match before approving this ATS configuration.
        </div>
      )}

      {jobsLoading || loadingConfig ? <div className="card card-pad mb-16">Loading saved ATS configuration…</div> : null}

      {!jobsLoading && !loadingConfig && selectedJobId && (
        <div className={configured ? 'alert alert-green mb-16' : 'alert alert-amber mb-16'} role="status">
          {configured ? 'This configuration has an explicit HR approval record.' : 'These are proposed defaults only. Save as HR Admin to approve and enable screening for this job.'}
        </div>
      )}

      {zeroWeightCriteria.length > 0 && (
        <div className="alert alert-amber mb-16" role="alert">
          These categories are disabled at 0% weight and will not affect candidate scores or be checked against the approved JD: {zeroWeightCriteria.map((item) => item.label).join(', ')}. Their requirements are retained but inactive until you assign a positive weight.
        </div>
      )}
      {unusedWeightCategories.length > 0 && (
        <div className="alert alert-amber mb-16" role="alert">
          <b>Some configured weight is not being used.</b>
          <p className="text-sm mt-6">
            {unusedWeightCategories.map((item) => item.label + ' (' + item.weight + '%)').join(', ')} currently have no active requirement. Saving is blocked so the score cannot silently redistribute these percentages.
          </p>
          <p className="text-xs mt-6">Enter real job requirements for these categories, or redistribute their weight across the categories already configured below.</p>
          <button className="btn btn-outline btn-sm mt-8" type="button" onClick={rebalanceUnusedWeights} disabled={saving || loadingConfig}>
            Rebalance unused weights across configured categories
          </button>
        </div>
      )}
      {jdRequirementGaps.length > 0 && approvedJD && (
        <div className="alert alert-amber mb-16" role="alert">
          <b>These active requirements are not present in approved JD v{approvedJD.version_number}:</b>
          <ul className="list-disc pl-20 mt-6">{jdRequirementGaps.map((item) => <li key={item}>{item}</li>)}</ul>
          <p className="text-xs mt-6">Edit the job/JD, create a reviewed JD draft, or remove the unmatched requirement. The backend will reject a configuration that does not match its approved JD.</p>
        </div>
      )}
      <div className="grid-2">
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
                <div className="text-xs text-slate">Remote is enabled, so location does not affect screening. Set this weight to 0 and redistribute it to applicable criteria; otherwise the remaining applicable weights are normalized.</div>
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

        <div className="space-y-16">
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

          <section className="card card-pad">
            <div className="section-title">Structured scoring requirements</div>
            <p className="text-xs text-slate mb-12">
              This is not a second weight setting. It defines the evidence Python looks for in each resume. The job form supplies the basic skills, experience, education and location defaults; review them against the approved JD below.
            </p>
            <div className="field">
              <label htmlFor="approved-jd-role">Approved JD template (role and level) *</label>
              <select id="approved-jd-role" value={jdRole} onChange={(event) => { setJdRole(event.target.value); setJdDraft(null); }}>
                <option value="">Select an approved JD role</option>
                {JD_ROLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
              <div className="text-xs text-slate">Select the approved, versioned reference document for the same role and seniority. This is separate from the job-posting description entered in Create Job; resume screening is pinned to this approved JD version.</div>
              {jdLoading && <div className="text-xs text-slate mt-8">Loading latest approved JD…</div>}
              {jdLoadError && <div className="alert alert-amber mt-8" role="alert">{jdLoadError}</div>}
              {jdNotFound && selectedJob && (
                <div className="alert alert-amber mt-8" role="status">
                  <b>No approved JD exists for this role yet.</b>
                  <p className="text-xs mt-6">Create a draft from this job's saved description and the structured criteria below. Review the generated draft and explicitly approve it before using it for screening.</p>
                  {!selectedJob.description?.trim() && <p className="text-xs mt-6">The job has no description. Add one in Create Job first.</p>}
                  <button className="btn btn-outline btn-sm mt-8" type="button" onClick={() => void createJdDraftFromJob()} disabled={jdDraftCreating || !selectedJob.description?.trim() || !jdRole}>
                    {jdDraftCreating ? 'Creating JD draft…' : 'Create JD draft from this job'}
                  </button>
                </div>
              )}
              {jdDraft && (
                <div className="alert alert-indigo mt-8">
                  <b>Draft JD v{jdDraft.version_number} — HR approval required</b>
                  <details className="mt-8">
                    <summary className="cursor-pointer text-sm font-semibold">Review generated JD content</summary>
                    <pre className="text-xs mt-8" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', maxHeight: 320, overflowY: 'auto' }}>{jdDraft.content}</pre>
                  </details>
                  <button className="btn btn-primary btn-sm mt-8" type="button" onClick={() => void approveJdDraft()} disabled={jdDraftApproving}>
                    {jdDraftApproving ? 'Approving JD…' : 'Approve reviewed JD'}
                  </button>
                </div>
              )}
              {approvedJD && (
                <details className="mt-8">
                  <summary className="cursor-pointer text-sm font-semibold">
                    Preview approved JD v{approvedJD.version_number} — {JD_ROLES.find(([value]) => value === jdRole)?.[1] || jdRole}
                  </summary>
                  <pre className="text-xs mt-8" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', maxHeight: 280, overflowY: 'auto' }}>{approvedJD.content}</pre>
                </details>
              )}
            </div>
            <div className="field">
              <label htmlFor="required-skills">Required skills, aliases, and importance</label>
              <textarea id="required-skills" rows={4} value={requiredSkills} onChange={(event) => setRequiredSkills(event.target.value)} placeholder={'Python | py, python3 | 5\nFastAPI | fast api | 3'} />
              <div className="text-xs text-slate">One skill per line: <code>name | aliases separated by commas | importance 1–5</code>. A skill counts only when its alias appears in a cited resume excerpt.</div>
            </div>
            <div className="field">
              <label htmlFor="minimum-experience">Minimum relevant experience (years)</label>
              <input id="minimum-experience" type="number" min="0" max="60" step="0.5" value={minimumExperience} onChange={(event) => setMinimumExperience(event.target.value)} placeholder="Leave blank if not required" />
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
          </section>
        </div>
      </div>

      <div className="flex gap-8 justify-end mt-20">
        <button className="btn btn-outline" onClick={() => navigate('/jobs')}>Back to Jobs</button>
        <button className="btn btn-primary" onClick={handleSave} disabled={!canAttemptSave}>
          {saving ? 'Saving…' : 'Save ATS Configuration'}
        </button>
      </div>
      {!selectedJobId && !jobsLoading && <div className="alert alert-amber mt-16">Create a job first. <Link to="/jobs/new" className="underline font-semibold">Create job</Link></div>}
    </div>
  );
}
