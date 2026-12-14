import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

type ExperienceLevel = 'Fresher' | 'Beginner' | 'Junior' | 'Mid Level' | 'Senior' | 'Expert' | 'Lead / Architect' | 'Custom';
type Difficulty = 'Easy' | 'Medium' | 'Hard' | 'Advanced' | 'Level-Default';
type QuestionType = 'MCQ' | 'CODING' | 'DEBUGGING' | 'SITUATIONAL' | 'SUBJECTIVE' | 'SCENARIO';

type SectionBlueprint = {
  localId: string;
  id?: number;
  name: string;
  description: string;
  questionCount: number;
  difficulty: Difficulty;
  marks: number;
  durationMinutes: number;
  questionTypes: QuestionType[];
  isMandatory: boolean;
  questions: AssessmentQuestion[];
};

type AssessmentQuestion = {
  id: number;
  question_text: string;
  question_type: QuestionType;
  difficulty: string;
  marks: number;
  options?: string[];
  answer_key?: string | string[] | Record<string, unknown> | null;
  rubric?: Record<string, unknown> | null;
  source: string;
  version: number;
  active?: boolean;
};

type JobOption = { id: number; title: string; department?: string; location?: string; status?: string };
type AssessmentBlueprint = {
  id: number;
  job_id: number;
  title: string;
  description?: string | null;
  duration_minutes: number;
  passing_score: number;
  status: string;
  version: number;
  sections: Array<{
    id: number;
    name: string;
    description?: string | null;
    duration_minutes?: number | null;
    questions: AssessmentQuestion[];
  }>;
};

const LEVELS: Array<{ name: ExperienceLevel; years: string; focus: string }> = [
  { name: 'Fresher', years: '0–1 yrs', focus: 'Fundamentals' },
  { name: 'Beginner', years: '1–2 yrs', focus: 'Practical basics' },
  { name: 'Junior', years: '2–4 yrs', focus: 'Implementation' },
  { name: 'Mid Level', years: '4–6 yrs', focus: 'Optimization' },
  { name: 'Senior', years: '6–8 yrs', focus: 'Architecture' },
  { name: 'Expert', years: '9–12 yrs', focus: 'High availability' },
  { name: 'Lead / Architect', years: '12+ yrs', focus: 'Enterprise strategy' },
  { name: 'Custom', years: 'User-defined', focus: 'Blueprint' },
];

const LEVEL_TEMPLATES: Record<ExperienceLevel, SectionBlueprint[]> = {
  'Fresher': [
    { localId: 'fr-comm', name: 'Communication', description: 'Introduction, situation-based questions & basic professional communication', questionCount: 5, difficulty: 'Easy', marks: 15, durationMinutes: 10, questionTypes: ['SITUATIONAL', 'SUBJECTIVE'], isMandatory: true, questions: [] },
    { localId: 'fr-apt', name: 'Aptitude', description: 'Basic logical reasoning, numerical reasoning, pattern recognition', questionCount: 10, difficulty: 'Easy', marks: 25, durationMinutes: 20, questionTypes: ['MCQ'], isMandatory: false, questions: [] },
    { localId: 'fr-fund', name: 'Technical Fundamentals', description: 'Core programming syntax, computer science fundamentals, relational database basics', questionCount: 10, difficulty: 'Easy', marks: 30, durationMinutes: 15, questionTypes: ['MCQ'], isMandatory: false, questions: [] },
    { localId: 'fr-code', name: 'Coding', description: 'Easy programming problems, basic algorithms, array & string manipulation', questionCount: 3, difficulty: 'Easy', marks: 30, durationMinutes: 25, questionTypes: ['CODING', 'DEBUGGING'], isMandatory: false, questions: [] },
  ],
  'Beginner': [
    { localId: 'be-comm', name: 'Communication', description: 'Professional correspondence, clarifying task ambiguity', questionCount: 5, difficulty: 'Easy', marks: 15, durationMinutes: 10, questionTypes: ['SITUATIONAL'], isMandatory: true, questions: [] },
    { localId: 'be-apt', name: 'Aptitude', description: 'Data interpretation charts, logical deductions', questionCount: 8, difficulty: 'Easy', marks: 20, durationMinutes: 15, questionTypes: ['MCQ'], isMandatory: false, questions: [] },
    { localId: 'be-fund', name: 'Technical Fundamentals', description: 'REST APIs, indexing concepts, object-oriented principles', questionCount: 8, difficulty: 'Medium', marks: 25, durationMinutes: 15, questionTypes: ['MCQ'], isMandatory: false, questions: [] },
    { localId: 'be-code', name: 'Coding', description: 'Medium-easy algorithms, data validation, error handling', questionCount: 3, difficulty: 'Medium', marks: 25, durationMinutes: 25, questionTypes: ['CODING'], isMandatory: false, questions: [] },
    { localId: 'be-practical', name: 'Practical Problem Solving', description: 'Diagnosing simple runtime exceptions and edge cases', questionCount: 4, difficulty: 'Easy', marks: 15, durationMinutes: 15, questionTypes: ['DEBUGGING', 'SCENARIO'], isMandatory: false, questions: [] },
  ],
  'Junior': [
    { localId: 'ju-tech', name: 'Technical Knowledge', description: 'Framework internals, SQL query joins, indexing, API design', questionCount: 8, difficulty: 'Medium', marks: 25, durationMinutes: 15, questionTypes: ['MCQ', 'SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'ju-code', name: 'Coding & Debugging', description: 'Practical data structures, debugging edge-case logic in existing code', questionCount: 4, difficulty: 'Medium', marks: 30, durationMinutes: 30, questionTypes: ['CODING', 'DEBUGGING'], isMandatory: false, questions: [] },
    { localId: 'ju-practical', name: 'Practical Problem Solving', description: 'API failure handling, payload validations, concurrency sanity', questionCount: 4, difficulty: 'Medium', marks: 20, durationMinutes: 15, questionTypes: ['SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'ju-comm', name: 'Communication & Agile Teamwork', description: 'Standup commitments, escalating technical blockers, code review etiquette', questionCount: 4, difficulty: 'Medium', marks: 15, durationMinutes: 10, questionTypes: ['SITUATIONAL'], isMandatory: true, questions: [] },
    { localId: 'ju-scenario', name: 'Scenario Based', description: 'Sprint delivery trade-offs, hotfix vs planned story priority', questionCount: 3, difficulty: 'Medium', marks: 10, durationMinutes: 10, questionTypes: ['SCENARIO'], isMandatory: false, questions: [] },
  ],
  'Mid Level': [
    { localId: 'mid-tech', name: 'Technical Knowledge & SQL', description: 'Query execution plans, transaction isolation, caching layers, microservices', questionCount: 6, difficulty: 'Medium', marks: 20, durationMinutes: 15, questionTypes: ['MCQ', 'SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'mid-code', name: 'Coding & Optimization', description: 'Optimal time/space complexity, in-memory caching, thread safety', questionCount: 4, difficulty: 'Medium', marks: 30, durationMinutes: 30, questionTypes: ['CODING'], isMandatory: false, questions: [] },
    { localId: 'mid-problem', name: 'Advanced Problem Solving', description: 'Diagnosing memory leaks, connection pool starvation, race conditions', questionCount: 4, difficulty: 'Medium', marks: 20, durationMinutes: 15, questionTypes: ['SCENARIO', 'DEBUGGING'], isMandatory: false, questions: [] },
    { localId: 'mid-incident', name: 'Scenario-Based / Production Incidents', description: 'Triaging 504 gateway timeouts, downstream failures, circuit breakers', questionCount: 4, difficulty: 'Hard', marks: 15, durationMinutes: 15, questionTypes: ['SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'mid-system', name: 'System & Application Understanding', description: 'Synchronous REST vs event-driven messaging (Kafka/RabbitMQ), resilience', questionCount: 3, difficulty: 'Medium', marks: 15, durationMinutes: 15, questionTypes: ['SUBJECTIVE', 'SCENARIO'], isMandatory: false, questions: [] },
  ],
  'Senior': [
    { localId: 'se-tech', name: 'Advanced Technical & Architecture', description: 'Distributed transactions, event-driven architectures, distributed locking', questionCount: 5, difficulty: 'Hard', marks: 20, durationMinutes: 15, questionTypes: ['SCENARIO', 'SUBJECTIVE'], isMandatory: false, questions: [] },
    { localId: 'se-code', name: 'Coding / Problem Solving', description: 'Distributed rate limiting, concurrent data pipelines, algorithmic design', questionCount: 3, difficulty: 'Hard', marks: 25, durationMinutes: 30, questionTypes: ['CODING'], isMandatory: false, questions: [] },
    { localId: 'se-system', name: 'System Design & Scalability', description: 'High-throughput notification engine, 50M push notifications/day, partitioning', questionCount: 3, difficulty: 'Hard', marks: 25, durationMinutes: 25, questionTypes: ['SUBJECTIVE', 'SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'se-incidents', name: 'Production Incidents & Failures', description: 'Redis split-brain during multi-AZ network partition, failover fencing', questionCount: 4, difficulty: 'Hard', marks: 15, durationMinutes: 15, questionTypes: ['SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'se-lead', name: 'Leadership & Stakeholder Alignment', description: 'Mentoring junior developers, technical debt prioritization, CxO alignment', questionCount: 4, difficulty: 'Medium', marks: 15, durationMinutes: 15, questionTypes: ['SITUATIONAL'], isMandatory: true, questions: [] },
  ],
  'Expert': [
    { localId: 'ex-system', name: 'System Design & High Availability', description: '99.999% uptime multi-region active-active clusters, zero-data-loss RPO', questionCount: 3, difficulty: 'Advanced', marks: 30, durationMinutes: 30, questionTypes: ['SUBJECTIVE', 'SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'ex-arch', name: 'Architecture & Cloud Infrastructure', description: 'Multi-cloud DR, Kafka partition topology, global edge routing', questionCount: 4, difficulty: 'Advanced', marks: 25, durationMinutes: 25, questionTypes: ['SUBJECTIVE'], isMandatory: false, questions: [] },
    { localId: 'ex-problem', name: 'Complex Problem Solving & Trade-offs', description: 'CAP theorem reconciliation in financial distributed ledgers', questionCount: 4, difficulty: 'Advanced', marks: 20, durationMinutes: 20, questionTypes: ['SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'ex-failure', name: 'Production Failure Modes & RCA', description: 'Root cause analysis of subtle cascading failures under cascading overload', questionCount: 3, difficulty: 'Hard', marks: 15, durationMinutes: 15, questionTypes: ['SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'ex-gov', name: 'Technical Governance & Standards', description: 'Organization-wide architecture review board (ARB) decision governance', questionCount: 2, difficulty: 'Hard', marks: 10, durationMinutes: 10, questionTypes: ['SITUATIONAL'], isMandatory: true, questions: [] },
  ],
  'Lead / Architect': [
    { localId: 'lead-enterprise', name: 'Enterprise System Architecture', description: 'Decomposing 15-year core banking monolith with zero downtime & outbox pattern', questionCount: 4, difficulty: 'Advanced', marks: 30, durationMinutes: 30, questionTypes: ['SUBJECTIVE', 'SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'lead-tradeoff', name: 'Architecture Trade-off Analysis', description: 'Monolith vs Microservices vs Serverless, buy vs build financial analysis', questionCount: 3, difficulty: 'Advanced', marks: 25, durationMinutes: 25, questionTypes: ['SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'lead-incident', name: 'Mission-Critical Incident Governance', description: 'Executive crisis response for major Black Friday payment processing outage', questionCount: 3, difficulty: 'Hard', marks: 20, durationMinutes: 20, questionTypes: ['SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'lead-strategy', name: 'Strategic Tech Decision Making', description: 'Technology radar updates, legacy deprecation roadmap, technical debt budgeting', questionCount: 3, difficulty: 'Advanced', marks: 15, durationMinutes: 15, questionTypes: ['SUBJECTIVE'], isMandatory: false, questions: [] },
    { localId: 'lead-exec', name: 'Executive Communication & Leadership', description: 'Justifying $3M cloud re-platforming investment to Chief Financial Officer', questionCount: 2, difficulty: 'Hard', marks: 10, durationMinutes: 10, questionTypes: ['SITUATIONAL'], isMandatory: true, questions: [] },
  ],
  'Custom': [
    { localId: 'cu-comm', name: 'Communication', description: 'Core professional articulation & situational comprehension', questionCount: 5, difficulty: 'Medium', marks: 20, durationMinutes: 15, questionTypes: ['SITUATIONAL'], isMandatory: true, questions: [] },
    { localId: 'cu-domain', name: 'Domain Knowledge', description: 'Custom domain and industry-specific problem solving', questionCount: 5, difficulty: 'Medium', marks: 30, durationMinutes: 20, questionTypes: ['MCQ', 'SCENARIO'], isMandatory: false, questions: [] },
    { localId: 'cu-code', name: 'Coding / Problem Solving', description: 'Practical algorithmic implementation and syntax validation', questionCount: 3, difficulty: 'Medium', marks: 50, durationMinutes: 25, questionTypes: ['CODING'], isMandatory: false, questions: [] },
  ],
};

const AVAILABLE_SECTION_TYPES = [
  'Logical Reasoning', 'Quantitative Aptitude', 'Technical Fundamentals', 'Technical MCQ',
  'Coding', 'Debugging', 'SQL & Data Modeling', 'Communication', 'Scenario Based',
  'Case Study', 'System Design', 'Architecture', 'Domain Knowledge', 'Behavioral',
  'Leadership', 'Custom Section',
];

const QUESTION_TYPE_OPTIONS: Array<{ value: QuestionType; label: string }> = [
  { value: 'MCQ', label: 'MCQ' },
  { value: 'CODING', label: 'Coding' },
  { value: 'DEBUGGING', label: 'Debugging' },
  { value: 'SITUATIONAL', label: 'Situational' },
  { value: 'SUBJECTIVE', label: 'Subjective' },
  { value: 'SCENARIO', label: 'Scenario' },
];

const CONFIG_MARKER = '[[SYSINTELLI_SECTION_CONFIG:';

function copyTemplate(level: ExperienceLevel): SectionBlueprint[] {
  return LEVEL_TEMPLATES[level].map((section) => ({ ...section, questions: [], questionTypes: [...section.questionTypes] }));
}

function encodeSectionDescription(section: SectionBlueprint, level: ExperienceLevel): string {
  const config = {
    level,
    question_count: section.questionCount,
    difficulty: section.difficulty === 'Level-Default' ? level : section.difficulty,
    section_total_marks: section.marks,
    duration_minutes: section.durationMinutes,
    question_types: section.questionTypes,
    mandatory: section.isMandatory,
  };
  return section.description + '\n\n' + CONFIG_MARKER + JSON.stringify(config) + ']]';
}

function decodeSection(section: AssessmentBlueprint['sections'][number], level: ExperienceLevel, index: number): SectionBlueprint {
  const rawDescription = section.description || '';
  const markerIndex = rawDescription.lastIndexOf(CONFIG_MARKER);
  let baseDescription = rawDescription;
  let config: Record<string, unknown> = {};
  if (markerIndex >= 0) {
    const jsonStart = markerIndex + CONFIG_MARKER.length;
    const jsonEnd = rawDescription.lastIndexOf(']]');
    if (jsonEnd > jsonStart) {
      try { config = JSON.parse(rawDescription.slice(jsonStart, jsonEnd)); } catch { config = {}; }
      baseDescription = rawDescription.slice(0, markerIndex).trim();
    }
  }
  const fallback = LEVEL_TEMPLATES[level].find((item) => item.name === section.name);
  const base = fallback || {
    localId: 'saved-' + String(section.id || index),
    name: section.name,
    description: baseDescription,
    questionCount: 5,
    difficulty: 'Level-Default' as Difficulty,
    marks: 20,
    durationMinutes: section.duration_minutes || 15,
    questionTypes: ['MCQ', 'SCENARIO'] as QuestionType[],
    isMandatory: false,
    questions: [],
  };
  return {
    ...base,
    localId: 'saved-' + String(section.id || index),
    id: section.id,
    description: baseDescription || base.description,
    questionCount: Number(config.question_count ?? base.questionCount),
    difficulty: (config.difficulty as Difficulty) || base.difficulty,
    marks: Number(config.section_total_marks ?? base.marks),
    durationMinutes: Number(section.duration_minutes || config.duration_minutes || base.durationMinutes),
    questionTypes: Array.isArray(config.question_types) ? config.question_types as QuestionType[] : [...base.questionTypes],
    isMandatory: Boolean(config.mandatory ?? base.isMandatory),
    questions: section.questions || [],
  };
}

function mapBlueprint(payload: AssessmentBlueprint): AssessmentBlueprint {
  return payload;
}

const cardStyle: React.CSSProperties = {
  background: '#fff',
  border: '1px solid #e6e9ef',
  borderRadius: 12,
  boxShadow: '0 2px 10px rgba(15, 23, 42, 0.035)',
};

const fieldStyle: React.CSSProperties = {
  width: '100%',
  minWidth: 0,
  border: '1px solid #d9dee8',
  borderRadius: 7,
  padding: '8px 10px',
  background: '#fff',
  color: '#243044',
  fontSize: 13,
};

export default function AssessmentSetup() {
  const navigate = useNavigate();
  const [jobs, setJobs] = useState<JobOption[]>([]);
  const [savedBlueprints, setSavedBlueprints] = useState<AssessmentBlueprint[]>([]);
  const [selectedJobId, setSelectedJobId] = useState('');
  const [selectedLevel, setSelectedLevel] = useState<ExperienceLevel>('Mid Level');
  const [roleTitle, setRoleTitle] = useState('Senior Business Analyst');
  const [sections, setSections] = useState<SectionBlueprint[]>(() => copyTemplate('Mid Level'));
  const [blueprint, setBlueprint] = useState<AssessmentBlueprint | null>(null);
  const [blueprintDirty, setBlueprintDirty] = useState(false);
  const [jobsLoading, setJobsLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [newSectionType, setNewSectionType] = useState('');
  const [showQuestionModal, setShowQuestionModal] = useState(false);
  const [manualSectionId, setManualSectionId] = useState('');
  const [manualQuestionText, setManualQuestionText] = useState('');
  const [manualQuestionType, setManualQuestionType] = useState<QuestionType>('MCQ');
  const [manualDifficulty, setManualDifficulty] = useState('Medium');
  const [manualMarks, setManualMarks] = useState(5);
  const [manualOptions, setManualOptions] = useState(['Option A', 'Option B', 'Option C', 'Option D']);
  const [manualCorrect, setManualCorrect] = useState('Option A');
  const [editingQuestion, setEditingQuestion] = useState<AssessmentQuestion | null>(null);
  const [editQuestionText, setEditQuestionText] = useState('');
  const [editDifficulty, setEditDifficulty] = useState('Medium');
  const [editMarks, setEditMarks] = useState(5);

  const activeJob = jobs.find((job) => String(job.id) === selectedJobId);
  const demoMode = !selectedJobId || !activeJob;
  const targetQuestionCount = useMemo(() => sections.reduce((total, section) => total + section.questionCount, 0), [sections]);
  const totalDuration = useMemo(() => sections.reduce((total, section) => total + section.durationMinutes, 0), [sections]);
  const totalMarks = useMemo(() => sections.reduce((total, section) => total + section.marks, 0), [sections]);
  const actualQuestionCount = useMemo(
    () => sections.reduce((total, section) => total + (section.questions || []).filter((question) => question.active !== false).length, 0),
    [sections],
  );

  const applyBlueprint = (payload: AssessmentBlueprint) => {
    const levelFromTitle = LEVELS.find((item) => payload.title.startsWith(item.name + ' -'))?.name || selectedLevel;
    setSelectedLevel(levelFromTitle);
    setRoleTitle(activeJob?.title || roleTitle);
    setBlueprint(mapBlueprint(payload));
    setBlueprintDirty(false);
    setSections(payload.sections.map((section, index) => decodeSection(section, levelFromTitle, index)));
  };

  const loadBlueprints = async (jobId: string) => {
    if (!jobId) {
      setSavedBlueprints([]);
      return;
    }
    const response = await api.get('/assessments/', { params: { job_id: jobId } });
    const items = response.data?.assessments || [];
    setSavedBlueprints(items);
  };

  const openSavedBlueprint = async (id: string) => {
    if (blueprintDirty && !window.confirm('Discard unsaved assessment draft changes and switch assessments?')) return;
    if (!id) {
      setBlueprint(null);
      setBlueprintDirty(false);
      setSections(copyTemplate(selectedLevel));
      return;
    }
    setBusy(true);
    setError('');
    try {
      const response = await api.get('/assessments/blueprint/' + id);
      applyBlueprint(response.data);
      toast.success('Saved assessment loaded.');
    } catch (requestError: any) {
      const message = requestError?.response?.data?.detail || 'Saved assessment could not be opened.';
      setError(message);
      toast.error(message);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    let mounted = true;
    api.get('/jobs/')
      .then((response) => {
        if (!mounted) return;
        const items = response.data?.jobs || response.data?.items || [];
        setJobs(Array.isArray(items) ? items : []);
        if (Array.isArray(items) && items.length) {
          setSelectedJobId(String(items[0].id));
          setRoleTitle(items[0].title || 'Senior Business Analyst');
        }
      })
      .catch(() => {
        if (mounted) setError('Live jobs are unavailable. You can still review the sample assessment layout below.');
      })
      .finally(() => { if (mounted) setJobsLoading(false); });
    return () => { mounted = false; };
  }, []);

  useEffect(() => {
    if (!selectedJobId) return;
    loadBlueprints(selectedJobId).catch((requestError: any) => {
      setError(requestError?.response?.data?.detail || 'Saved assessments could not be loaded.');
    });
  }, [selectedJobId]);

  const updateSection = (localId: string, patch: Partial<SectionBlueprint>) => {
    if (blueprint?.status === 'PUBLISHED') return;
    if (blueprint) setBlueprintDirty(true);
    setSections((current) => current.map((section) => section.localId === localId ? { ...section, ...patch } : section));
  };

  const resetDefaults = () => {
    if (blueprint) {
      toast.error('This blueprint is already saved. Create a new draft to reset its level defaults.');
      return;
    }
    setSections(copyTemplate(selectedLevel));
    toast.success(selectedLevel + ' defaults restored.');
  };

  const selectLevel = (level: ExperienceLevel) => {
    if (blueprint) {
      toast.error('Level settings are locked after the blueprint is saved.');
      return;
    }
    setSelectedLevel(level);
    setSections(copyTemplate(level));
  };

  const addSection = () => {
    if (!newSectionType || blueprint?.status === 'PUBLISHED') return;
    const name = newSectionType;
    if (sections.some((section) => section.name.toLowerCase() === name.toLowerCase())) {
      toast.error('This section is already included.');
      return;
    }
    const type: QuestionType[] = name.toLowerCase().includes('coding')
      ? ['CODING', 'DEBUGGING']
      : name.toLowerCase().includes('communication') || name.toLowerCase().includes('behavioral')
        ? ['SITUATIONAL', 'SUBJECTIVE']
        : ['MCQ', 'SCENARIO'];
    if (blueprint) setBlueprintDirty(true);
    setSections((current) => [...current, {
      localId: 'custom-' + String(Date.now()),
      name,
      description: 'Evaluation of ' + name + ' skills for ' + roleTitle,
      questionCount: 4,
      difficulty: 'Level-Default',
      marks: 20,
      durationMinutes: 15,
      questionTypes: type,
      isMandatory: false,
      questions: [],
    }]);
    setNewSectionType('');
  };

  const ensureBlueprint = async (): Promise<AssessmentBlueprint | null> => {
    if (blueprint?.status === 'PUBLISHED') return blueprint;

    const sectionsPayload = sections.map((section) => ({
      name: section.name,
      description: encodeSectionDescription(section, selectedLevel),
      duration_minutes: Math.max(1, section.durationMinutes),
      questions: [],
    }));

    if (blueprint) {
      if (!blueprintDirty) return blueprint;
      const response = await api.put('/assessments/' + blueprint.id, {
        title: blueprint.title,
        description: blueprint.description || '',
        duration_minutes: Math.max(1, totalDuration),
        passing_score: blueprint.passing_score,
        sections: sectionsPayload,
      });
      const updated: AssessmentBlueprint = response.data;
      applyBlueprint(updated);
      await loadBlueprints(selectedJobId);
      toast.success('Assessment draft changes saved as version ' + updated.version + '.');
      return updated;
    }

    if (!selectedJobId || !activeJob) {
      toast.error('Select an available job opening before saving or generating a live assessment.');
      return null;
    }
    const title = selectedLevel + ' - ' + activeJob.title;
    const description = 'Level-calibrated assessment for ' + activeJob.title + '. Candidate experience level: ' + selectedLevel + '.';
    const response = await api.post('/assessments/', {
      job_id: Number(selectedJobId),
      title,
      description,
      duration_minutes: Math.max(1, totalDuration),
      passing_score: 70,
      sections: sectionsPayload,
    });
    const created: AssessmentBlueprint = response.data;
    applyBlueprint(created);
    await loadBlueprints(selectedJobId);
    return created;
  };

  const generateQuestions = async () => {
    if (busy || blueprint?.status === 'PUBLISHED') return;
    setBusy(true);
    setError('');
    try {
      const activeBlueprint = await ensureBlueprint();
      if (!activeBlueprint) return;
      const response = await api.post('/assessments/' + activeBlueprint.id + '/generate');
      const generated: AssessmentBlueprint = response.data.assessment;
      applyBlueprint(generated);
      toast.success(String(response.data.generated_count || 0) + ' AI questions saved to this assessment.');
    } catch (requestError: any) {
      const message = requestError?.response?.data?.detail || 'Question generation failed. Check the assessment AI provider settings.';
      setError(message);
      toast.error(message);
    } finally {
      setBusy(false);
    }
  };

  const addManualQuestion = async () => {
    if (busy) return;
    const text = manualQuestionText.trim();
    if (text.length < 8) {
      toast.error('Enter a complete question with at least 8 characters.');
      return;
    }
    const selectedSection = sections.find((section) => String(section.id || section.localId) === manualSectionId);
    if (!selectedSection) {
      toast.error('Select a section for this question.');
      return;
    }
    const options = manualQuestionType === 'MCQ' ? manualOptions.map((option) => option.trim()).filter(Boolean) : [];
    if (manualQuestionType === 'MCQ' && (options.length < 2 || !options.includes(manualCorrect.trim()))) {
      toast.error('MCQ questions need at least two options and a correct answer that matches one option.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const activeBlueprint = await ensureBlueprint();
      if (!activeBlueprint) return;
      const apiSection = activeBlueprint.sections.find((section) => section.name === selectedSection.name);
      if (!apiSection) throw new Error('The selected section could not be matched to the saved blueprint.');
      const response = await api.post('/assessments/' + activeBlueprint.id + '/sections/' + apiSection.id + '/questions', {
        question_text: text,
        question_type: manualQuestionType,
        difficulty: manualDifficulty,
        marks: manualMarks,
        options,
        answer_key: manualQuestionType === 'MCQ' ? manualCorrect.trim() : null,
        rubric: manualQuestionType === 'MCQ' ? null : { criteria: ['Accuracy', 'Completeness', 'Reasoning'] },
        source: 'MANUAL',
      });
      applyBlueprint(response.data.assessment);
      setShowQuestionModal(false);
      setManualQuestionText('');
      toast.success('Manual question saved with version history.');
    } catch (requestError: any) {
      const message = requestError?.response?.data?.detail || requestError.message || 'Question could not be saved.';
      setError(message);
      toast.error(message);
    } finally {
      setBusy(false);
    }
  };

  const editQuestion = (question: AssessmentQuestion) => {
    setEditingQuestion(question);
    setEditQuestionText(question.question_text);
    setEditDifficulty(question.difficulty);
    setEditMarks(question.marks);
  };

  const saveQuestionEdit = async () => {
    if (!editingQuestion || editQuestionText.trim().length < 8) return;
    setBusy(true);
    try {
      await api.put('/assessments/questions/' + editingQuestion.id, {
        question_text: editQuestionText.trim(),
        question_type: editingQuestion.question_type,
        difficulty: editDifficulty,
        marks: editMarks,
        options: editingQuestion.options || [],
        answer_key: editingQuestion.answer_key ?? null,
        rubric: editingQuestion.rubric ?? null,
        source: editingQuestion.source,
      });
      if (blueprint) {
        const response = await api.get('/assessments/blueprint/' + blueprint.id);
        applyBlueprint(response.data);
      }
      setEditingQuestion(null);
      toast.success('Question updated. A new version snapshot was saved.');
    } catch (requestError: any) {
      toast.error(requestError?.response?.data?.detail || 'Question could not be updated.');
    } finally {
      setBusy(false);
    }
  };

  const deactivateQuestion = async (questionId: number) => {
    if (!blueprint || !window.confirm('Deactivate this question? Its version history will remain stored.')) return;
    setBusy(true);
    try {
      await api.delete('/assessments/questions/' + questionId);
      const response = await api.get('/assessments/blueprint/' + blueprint.id);
      applyBlueprint(response.data);
      toast.success('Question deactivated.');
    } catch (requestError: any) {
      toast.error(requestError?.response?.data?.detail || 'Question could not be deactivated.');
    } finally {
      setBusy(false);
    }
  };

  const publishAssessment = async (redirectToInvitations = false) => {
    if (!blueprint) {
      toast.error('Generate or save the assessment before publishing.');
      return;
    }
    if (blueprint.status === 'PUBLISHED') {
      if (redirectToInvitations) navigate('/invitations');
      return;
    }
    if (!window.confirm('Publish this assessment? Published questions cannot be edited.')) return;
    setBusy(true);
    try {
      const response = await api.post('/assessments/' + blueprint.id + '/publish');
      applyBlueprint(response.data.assessment);
      toast.success('Assessment published successfully.');
      if (redirectToInvitations) navigate('/invitations');
    } catch (requestError: any) {
      const message = requestError?.response?.data?.detail || 'Assessment could not be published.';
      setError(message);
      toast.error(message);
    } finally {
      setBusy(false);
    }
  };

  const openQuestionModal = async () => {
    if (blueprint?.status === 'PUBLISHED') {
      toast.error('Published assessments cannot be edited.');
      return;
    }
    if (demoMode) {
      toast.error('Select a live job before adding a question to a saved assessment.');
      return;
    }
    try {
      const activeBlueprint = await ensureBlueprint();
      if (!activeBlueprint) return;
      const firstSection = activeBlueprint.sections[0];
      setManualSectionId(firstSection ? String(firstSection.id) : '');
      setShowQuestionModal(true);
    } catch (requestError: any) {
      toast.error(requestError?.response?.data?.detail || 'Assessment draft could not be saved.');
    }
  };

  const questionSections = sections.filter((section) => section.questions.some((question) => question.active !== false));
  const isPublished = blueprint?.status === 'PUBLISHED';

  return (
    <div style={{ width: '100%', maxWidth: 1500, margin: '0 auto', paddingBottom: 28 }}>
      <div className="page-header" style={{ alignItems: 'flex-start', gap: 14, flexWrap: 'wrap' }}>
        <div>
          <div style={{ color: '#788398', fontSize: 12, marginBottom: 7 }}>Assessment Setup</div>
          <h1 style={{ fontFamily: 'Georgia, serif', fontSize: 25, fontWeight: 700, color: '#1e293b', margin: 0 }}>
            Level-Based Dynamic Assessment Builder
            <span style={{ display: 'inline-block', marginLeft: 10, verticalAlign: 'middle', borderRadius: 20, padding: '4px 10px', background: '#fff2d6', color: '#a96813', fontFamily: 'Inter, sans-serif', fontSize: 10, fontWeight: 800, letterSpacing: '.04em' }}>
              LEVEL: {selectedLevel.toUpperCase()}
            </span>
          </h1>
          <div style={{ color: '#778196', fontSize: 12, marginTop: 7 }}>Dynamic template generator · Level-calibrated sections · AI + Manual question authoring</div>
        </div>
        <div style={{ display: 'flex', gap: 9, alignItems: 'center', flexWrap: 'wrap' }}>
          <button type="button" className="btn btn-outline" onClick={resetDefaults} disabled={!!blueprint || busy}>↻ Reset Level Defaults</button>
          <button type="button" className="btn btn-primary" onClick={() => void publishAssessment(true)} disabled={busy || !blueprint || isPublished && false}>
            ✓ Approve &amp; Send Invitations
          </button>
        </div>
      </div>

      {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
      {demoMode && !jobsLoading && (
        <div style={{ background: '#fff8e8', border: '1px solid #f3d59a', borderRadius: 9, padding: '10px 13px', marginBottom: 13, color: '#8a5a14', fontSize: 12 }}>
          <b>Demo preview:</b> The level templates below use sample configuration data. Select a live job opening to save, generate and publish a real assessment.
        </div>
      )}

      <section style={{ ...cardStyle, padding: '18px 18px 14px', marginBottom: 14 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 14, alignItems: 'center', flexWrap: 'wrap', marginBottom: 13 }}>
          <div>
            <div style={{ fontSize: 13, fontWeight: 800, color: '#243044' }}>1. Candidate / Job Experience Level</div>
            <div style={{ fontSize: 11, color: '#7b8495', marginTop: 3 }}>Difficulty, section recommendations and evaluation criteria adapt dynamically to this level.</div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <label htmlFor="assessment-target-role" style={{ fontSize: 11, color: '#7b8495', fontWeight: 700 }}>Target Role:</label>
            <select id="assessment-target-role" value={selectedJobId} onChange={(event) => {
              const job = jobs.find((item) => String(item.id) === event.target.value);
              setSelectedJobId(event.target.value);
              if (job) setRoleTitle(job.title);
              setBlueprint(null);
              setSections(copyTemplate(selectedLevel));
            }} disabled={!!blueprint || jobsLoading} style={{ ...fieldStyle, width: 220, padding: '7px 9px' }}>
              <option value="">{jobsLoading ? 'Loading job openings…' : 'Demo: Senior Business Analyst'}</option>
              {jobs.map((job) => <option key={job.id} value={String(job.id)}>{job.title}</option>)}
            </select>
            <label htmlFor="assessment-saved-draft" style={{ fontSize: 11, color: '#7b8495', fontWeight: 700 }}>Saved Assessment:</label>
            <select id="assessment-saved-draft" value={blueprint?.id ? String(blueprint.id) : ''} onChange={(event) => void openSavedBlueprint(event.target.value)} disabled={!selectedJobId || busy} style={{ ...fieldStyle, width: 210, padding: '7px 9px' }}>
              <option value="">New level-based draft</option>
              {savedBlueprints.map((item) => <option key={item.id} value={String(item.id)}>{item.title} · {item.status}</option>)}
            </select>
          </div>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(155px, 1fr))', gap: 9 }}>
          {LEVELS.map((level) => {
            const active = selectedLevel === level.name;
            return (
              <button
                key={level.name}
                type="button"
                onClick={() => selectLevel(level.name)}
                disabled={!!blueprint || busy}
                style={{
                  textAlign: 'left',
                  padding: '12px 13px',
                  minHeight: 62,
                  borderRadius: 9,
                  border: active ? '1px solid #36a4c7' : '1px solid #e7eaf0',
                  background: active ? '#eef9fc' : '#fff',
                  boxShadow: active ? '0 0 0 2px rgba(14,165,233,.07)' : 'none',
                  cursor: blueprint ? 'not-allowed' : 'pointer',
                  color: '#2e394b',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 5, alignItems: 'center' }}>
                  <b style={{ fontSize: 12, color: active ? '#087ca7' : '#303b4d' }}>{level.name}</b>
                  {active && <span style={{ fontSize: 9, color: '#0783ae', fontWeight: 800 }}>● ACTIVE</span>}
                </div>
                <div style={{ color: '#7c8797', fontSize: 10, marginTop: 5 }}>{level.years} · {level.focus}</div>
              </button>
            );
          })}
        </div>
      </section>

      <section style={{ background: '#17253f', borderRadius: 12, padding: '13px 17px', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 15, flexWrap: 'wrap', marginBottom: 16, boxShadow: '0 5px 16px rgba(15,23,42,.12)' }}>
        <div style={{ minWidth: 220 }}>
          <div style={{ color: '#66c8ec', fontSize: 10, letterSpacing: '.07em', fontWeight: 800 }}>ASSESSMENT BLUEPRINT</div>
          <div style={{ color: '#fff', fontSize: 17, fontWeight: 800, marginTop: 3 }}>{selectedLevel} - {activeJob?.title || roleTitle}</div>
          {blueprint && <div style={{ color: '#a8b7ca', fontSize: 10, marginTop: 4 }}>Saved as {blueprint.status} · Version {blueprint.version}</div>}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 0, flex: 1, flexWrap: 'wrap' }}>
          {[
            { label: 'Sections', value: String(sections.length) },
            { label: 'Total Questions', value: String(targetQuestionCount) + ' Qs' },
            { label: 'Duration', value: String(totalDuration) + ' min' },
            { label: 'Total Marks', value: String(totalMarks) + ' pts' },
          ].map((metric) => (
            <div key={metric.label} style={{ padding: '3px 16px', borderLeft: '1px solid rgba(255,255,255,.2)', minWidth: 91 }}>
              <div style={{ color: '#a9b5c8', fontSize: 10 }}>{metric.label}</div>
              <div style={{ color: '#fff', fontWeight: 800, fontSize: 16, marginTop: 2 }}>{metric.value}</div>
            </div>
          ))}
        </div>
        <button type="button" onClick={() => void generateQuestions()} disabled={busy || demoMode || isPublished} style={{ border: 0, borderRadius: 8, background: busy ? '#a5a5a5' : '#f18b16', color: '#fff', fontSize: 12, fontWeight: 800, padding: '11px 15px', cursor: busy || demoMode || isPublished ? 'not-allowed' : 'pointer', opacity: demoMode || isPublished ? .65 : 1 }}>
          {busy ? 'Working…' : isPublished ? 'Assessment Published' : '✦ Generate Questions with AI'}
        </button>
      </section>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.18fr) minmax(310px, .82fr)', gap: 16, alignItems: 'start' }}>
        <section style={{ ...cardStyle, padding: 16 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginBottom: 12 }}>
            <div>
              <div style={{ fontSize: 13, fontWeight: 800, color: '#263246' }}>2. Assessment Sections Structure</div>
              <div style={{ color: '#7c8797', fontSize: 11, marginTop: 3 }}>Reorder, customize properties, or add new mandatory/optional sections.</div>
            </div>
            <span style={{ color: '#7c8797', fontSize: 10 }}>{blueprint ? 'Saved structure' : 'Editable template'}</span>
          </div>

          <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
            <select aria-label="Available section types" value={newSectionType} onChange={(event) => setNewSectionType(event.target.value)} disabled={isPublished || busy} style={{ ...fieldStyle, flex: 1, minWidth: 150 }}>
              <option value="">Choose a section type to add</option>
              {AVAILABLE_SECTION_TYPES.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
            <button type="button" className="btn btn-outline" onClick={addSection} disabled={isPublished || busy || !newSectionType}>+ Add Section</button>
          </div>

          {sections.map((section, index) => (
            <article key={section.localId} style={{ border: '1px solid #e7eaf0', borderRadius: 10, padding: '12px 12px 11px', marginBottom: 10, background: '#fff' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                <div style={{ display: 'flex', gap: 10, minWidth: 0 }}>
                  <span style={{ width: 22, height: 22, borderRadius: 6, background: '#edf6fa', color: '#187e9f', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', fontSize: 11, fontWeight: 800, flexShrink: 0 }}>{index + 1}</span>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ display: 'flex', gap: 7, alignItems: 'center', flexWrap: 'wrap' }}>
                      <b style={{ fontSize: 12, color: '#283449' }}>{section.name}</b>
                      <span style={{ borderRadius: 20, padding: '2px 7px', background: section.isMandatory ? '#eaf7ef' : '#f1f3f6', color: section.isMandatory ? '#26734d' : '#667085', fontSize: 9, fontWeight: 700 }}>{section.isMandatory ? 'Mandatory' : 'Optional'}</span>
                    </div>
                    <div style={{ fontSize: 10, color: '#7c8797', marginTop: 3, lineHeight: 1.4 }}>{section.description}</div>
                  </div>
                </div>
                <div style={{ display: 'flex', gap: 2, alignItems: 'center', flexShrink: 0 }}>
                  <button type="button" title="Move section up" aria-label="Move section up" onClick={() => { setSections((current) => current.map((item, i) => i === index ? current[index - 1] : i === index - 1 ? current[index] : item)); if (blueprint) setBlueprintDirty(true); }} disabled={isPublished || busy || index === 0} style={{ border: 0, background: 'transparent', color: blueprint || index === 0 ? '#c7ccd5' : '#303b4d', cursor: 'pointer', fontSize: 16 }}>▲</button>
                  <button type="button" title="Move section down" aria-label="Move section down" onClick={() => { setSections((current) => current.map((item, i) => i === index ? current[index + 1] : i === index + 1 ? current[index] : item)); if (blueprint) setBlueprintDirty(true); }} disabled={isPublished || busy || index === sections.length - 1} style={{ border: 0, background: 'transparent', color: blueprint || index === sections.length - 1 ? '#c7ccd5' : '#303b4d', cursor: 'pointer', fontSize: 16 }}>▼</button>
                  <button type="button" title={section.isMandatory ? 'Make optional' : 'Make mandatory'} onClick={() => updateSection(section.localId, { isMandatory: !section.isMandatory })} disabled={isPublished || busy} style={{ border: 0, background: 'transparent', color: isPublished || busy ? '#c7ccd5' : '#667085', cursor: 'pointer', fontSize: 12 }}>◉</button>
                  <button type="button" title="Remove section" aria-label="Remove section" onClick={() => setSections((current) => current.filter((item) => item.localId !== section.localId))} disabled={!!blueprint || sections.length === 1} style={{ border: 0, background: 'transparent', color: blueprint || sections.length === 1 ? '#c7ccd5' : '#c45c5c', cursor: 'pointer', fontSize: 16 }}>×</button>
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 8, marginTop: 12 }}>
                <label style={{ fontSize: 10, color: '#737f91', fontWeight: 700 }}>Question Count
                  <input type="number" min={1} max={10} value={section.questionCount} disabled={isPublished || busy} onChange={(event) => updateSection(section.localId, { questionCount: Math.min(10, Math.max(1, Number(event.target.value) || 1)) })} style={{ ...fieldStyle, marginTop: 5, padding: '7px 8px' }} />
                </label>
                <label style={{ fontSize: 10, color: '#737f91', fontWeight: 700 }}>Difficulty Override
                  <select value={section.difficulty} disabled={isPublished || busy} onChange={(event) => updateSection(section.localId, { difficulty: event.target.value as Difficulty })} style={{ ...fieldStyle, marginTop: 5, padding: '7px 8px' }}>
                    {['Level-Default', 'Easy', 'Medium', 'Hard', 'Advanced'].map((value) => <option key={value}>{value}</option>)}
                  </select>
                </label>
                <label style={{ fontSize: 10, color: '#737f91', fontWeight: 700 }}>Marks
                  <input type="number" min={1} max={100} value={section.marks} disabled={isPublished || busy} onChange={(event) => updateSection(section.localId, { marks: Math.min(100, Math.max(1, Number(event.target.value) || 1)) })} style={{ ...fieldStyle, marginTop: 5, padding: '7px 8px' }} />
                </label>
                <label style={{ fontSize: 10, color: '#737f91', fontWeight: 700 }}>Duration (min)
                  <input type="number" min={1} max={240} value={section.durationMinutes} disabled={isPublished || busy} onChange={(event) => updateSection(section.localId, { durationMinutes: Math.min(240, Math.max(1, Number(event.target.value) || 1)) })} style={{ ...fieldStyle, marginTop: 5, padding: '7px 8px' }} />
                </label>
              </div>
              <div style={{ marginTop: 9, display: 'flex', alignItems: 'center', gap: 5, flexWrap: 'wrap' }}>
                <span style={{ color: '#7c8797', fontSize: 10, fontWeight: 700 }}>Question Types:</span>
                {QUESTION_TYPE_OPTIONS.map((type) => {
                  const active = section.questionTypes.includes(type.value);
                  return (
                    <button key={type.value} type="button" disabled={isPublished || busy} onClick={() => updateSection(section.localId, { questionTypes: active ? section.questionTypes.filter((value) => value !== type.value) : [...section.questionTypes, type.value] })} style={{ border: active ? '1px solid #8bc6d8' : '1px solid #e1e5eb', borderRadius: 20, padding: '3px 7px', fontSize: 9, color: active ? '#126b88' : '#8992a1', background: active ? '#edf8fb' : '#fff', cursor: blueprint ? 'not-allowed' : 'pointer' }}>
                      {type.label}
                    </button>
                  );
                })}
              </div>
            </article>
          ))}
          {blueprint && blueprint.status === 'DRAFT' && (
            <div style={{ borderRadius: 8, background: '#f5f8fb', color: '#64748b', fontSize: 11, padding: 10, marginBottom: 10 }}>
              Saved drafts remain editable. Section removal stays disabled after the first save so existing question and version history is retained.
            </div>
          )}
          {(!blueprint || blueprint.status === 'DRAFT') && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 9, flexWrap: 'wrap', paddingTop: 3 }}>
              <span style={{ color: '#7b8495', fontSize: 10 }}>
                {blueprintDirty ? 'You have unsaved changes to this draft.' : blueprint ? 'Draft changes are saved.' : 'Save the structure before generating questions or adding manual questions.'}
              </span>
              <button type="button" className="btn btn-outline"
                onClick={() => void ensureBlueprint().then((saved) => { if (saved && !blueprint) toast.success('Assessment draft saved.'); }).catch((requestError: any) => toast.error(requestError?.response?.data?.detail || 'Draft could not be saved.'))}
                disabled={busy || demoMode || (Boolean(blueprint) && !blueprintDirty)}>
                {busy ? 'Saving…' : blueprint ? (blueprintDirty ? 'Save Draft Changes' : 'Draft Saved') : 'Save Draft'}
              </button>
            </div>
          )}
        </section>

        <section style={{ ...cardStyle, padding: 16, minHeight: 480 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8, marginBottom: 13 }}>
            <div>
              <div style={{ fontSize: 13, fontWeight: 800, color: '#263246' }}>3. Generated &amp; Custom Questions ({actualQuestionCount})</div>
              <div style={{ color: '#7c8797', fontSize: 11, marginTop: 3 }}>Review AI-generated questions, or add and edit questions manually.</div>
            </div>
            <button type="button" className="btn btn-outline" onClick={() => void openQuestionModal()} disabled={busy || isPublished || demoMode}>+ Add Question</button>
          </div>

          {questionSections.length === 0 ? (
            <div style={{ minHeight: 360, display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center', textAlign: 'center', padding: 18, color: '#7c8797' }}>
              <div style={{ width: 48, height: 48, borderRadius: 16, background: '#f0f6fa', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 25, marginBottom: 12 }}>🤖</div>
              <b style={{ color: '#3b4657', fontSize: 13 }}>No Questions Generated Yet</b>
              <p style={{ fontSize: 11, lineHeight: 1.6, maxWidth: 270, margin: '8px 0 12px' }}>Click the Generate Questions with AI button above to run the level-calibrated Question Generation Agent, or add manual questions.</p>
              <button type="button" onClick={() => void generateQuestions()} disabled={busy || demoMode || isPublished} style={{ border: 0, borderRadius: 8, background: '#ed8619', color: '#fff', padding: '9px 14px', fontSize: 11, fontWeight: 800, cursor: demoMode || busy || isPublished ? 'not-allowed' : 'pointer', opacity: demoMode || isPublished ? .6 : 1 }}>
                Generate for {selectedLevel} Level
              </button>
              {demoMode && <div style={{ color: '#9b7a45', fontSize: 10, marginTop: 9 }}>Select a live job to enable AI generation.</div>}
            </div>
          ) : (
            <div>
              {questionSections.map((section) => (
                <div key={section.localId} style={{ marginBottom: 15 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, borderBottom: '1px solid #edf0f4', paddingBottom: 7, marginBottom: 5 }}>
                    <b style={{ fontSize: 11, color: '#344054' }}>{section.name}</b>
                    <span style={{ color: '#7c8797', fontSize: 10 }}>{section.questions.filter((question) => question.active !== false).length} questions</span>
                  </div>
                  {section.questions.filter((question) => question.active !== false).map((question, index) => (
                    <div key={question.id} style={{ padding: '9px 0', borderBottom: '1px solid #f0f2f5' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'flex-start' }}>
                        <div style={{ minWidth: 0 }}>
                          <div style={{ color: '#344054', fontSize: 11, fontWeight: 700, lineHeight: 1.5 }}>{index + 1}. {question.question_text}</div>
                          <div style={{ color: '#8992a1', fontSize: 9, marginTop: 4 }}>{question.question_type} · {question.difficulty} · {question.marks} marks · {question.source} · v{question.version}</div>
                          {question.options && question.options.length > 0 && <div style={{ color: '#737f91', fontSize: 10, marginTop: 4 }}>{question.options.join('  ·  ')}</div>}
                        </div>
                        <div style={{ display: 'flex', gap: 3, flexShrink: 0 }}>
                          <button type="button" className="btn btn-ghost btn-sm" title="Edit question" onClick={() => editQuestion(question)} disabled={isPublished}>Edit</button>
                          <button type="button" className="btn btn-ghost btn-sm" title="Deactivate question" onClick={() => void deactivateQuestion(question.id)} disabled={isPublished}>×</button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          )}
          {blueprint?.status === 'PUBLISHED' && <div className="alert alert-success mt-12">Assessment published. Open Invitations to select applications and send candidate invitations.</div>}
          {blueprint && blueprint.status === 'DRAFT' && actualQuestionCount > 0 && (
            <button type="button" className="btn btn-primary w-full mt-12" onClick={() => void publishAssessment()} disabled={busy}>Publish Assessment</button>
          )}
        </section>
      </div>

      {showQuestionModal && (
        <div role="presentation" onClick={(event) => { if (event.target === event.currentTarget) setShowQuestionModal(false); }} style={{ position: 'fixed', inset: 0, zIndex: 1000, background: 'rgba(15,23,42,.45)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 18 }}>
          <div role="dialog" aria-modal="true" aria-label="Add manual question" style={{ ...cardStyle, width: '100%', maxWidth: 590, padding: 22, boxShadow: '0 20px 50px rgba(15,23,42,.2)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
              <b style={{ fontSize: 16, color: '#243044' }}>✍ Author Manual Question</b>
              <button type="button" onClick={() => setShowQuestionModal(false)} style={{ border: 0, background: 'transparent', fontSize: 22, cursor: 'pointer', color: '#687385' }}>×</button>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0,1fr))', gap: 9, marginBottom: 12 }}>
              <label style={{ color: '#6b7587', fontSize: 11, fontWeight: 700 }}>Assign to Section
                <select value={manualSectionId} onChange={(event) => setManualSectionId(event.target.value)} style={{ ...fieldStyle, marginTop: 5 }}>
                  {sections.filter((section) => section.id).map((section) => <option key={section.id} value={String(section.id)}>{section.name}</option>)}
                </select>
              </label>
              <label style={{ color: '#6b7587', fontSize: 11, fontWeight: 700 }}>Question Type
                <select value={manualQuestionType} onChange={(event) => setManualQuestionType(event.target.value as QuestionType)} style={{ ...fieldStyle, marginTop: 5 }}>
                  {QUESTION_TYPE_OPTIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </select>
              </label>
              <label style={{ color: '#6b7587', fontSize: 11, fontWeight: 700 }}>Marks
                <input type="number" min={1} max={100} value={manualMarks} onChange={(event) => setManualMarks(Math.max(1, Number(event.target.value) || 1))} style={{ ...fieldStyle, marginTop: 5 }} />
              </label>
            </div>
            <label style={{ display: 'block', color: '#6b7587', fontSize: 11, fontWeight: 700, marginBottom: 11 }}>Question Statement
              <textarea rows={3} value={manualQuestionText} onChange={(event) => setManualQuestionText(event.target.value)} placeholder="Enter a detailed assessment question…" style={{ ...fieldStyle, display: 'block', marginTop: 5, resize: 'vertical' }} />
            </label>
            {manualQuestionType === 'MCQ' && (
              <div style={{ marginBottom: 12 }}>
                <div style={{ color: '#6b7587', fontSize: 11, fontWeight: 700, marginBottom: 6 }}>Multiple Choice Options &amp; Correct Answer</div>
                {manualOptions.map((option, index) => (
                  <div key={index} style={{ display: 'flex', gap: 7, alignItems: 'center', marginBottom: 6 }}>
                    <input type="radio" name="manual-correct-answer" checked={manualCorrect === option} onChange={() => setManualCorrect(option)} aria-label="Mark as correct answer" />
                    <input value={option} onChange={(event) => {
                      const next = [...manualOptions];
                      next[index] = event.target.value;
                      setManualOptions(next);
                      if (manualCorrect === option) setManualCorrect(event.target.value);
                    }} style={fieldStyle} />
                  </div>
                ))}
              </div>
            )}
            <label style={{ display: 'block', color: '#6b7587', fontSize: 11, fontWeight: 700, marginBottom: 12 }}>Difficulty
              <select value={manualDifficulty} onChange={(event) => setManualDifficulty(event.target.value)} style={{ ...fieldStyle, display: 'block', marginTop: 5 }}>
                {['Easy', 'Medium', 'Hard', 'Advanced'].map((value) => <option key={value}>{value}</option>)}
              </select>
            </label>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button type="button" className="btn btn-outline" onClick={() => setShowQuestionModal(false)}>Cancel</button>
              <button type="button" className="btn btn-primary" onClick={() => void addManualQuestion()} disabled={busy || !manualSectionId || manualQuestionText.trim().length < 8}>{busy ? 'Saving…' : 'Save Question to Assessment'}</button>
            </div>
          </div>
        </div>
      )}

      {editingQuestion && (
        <div role="presentation" onClick={(event) => { if (event.target === event.currentTarget) setEditingQuestion(null); }} style={{ position: 'fixed', inset: 0, zIndex: 1000, background: 'rgba(15,23,42,.45)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 18 }}>
          <div role="dialog" aria-modal="true" aria-label="Edit assessment question" style={{ ...cardStyle, width: '100%', maxWidth: 540, padding: 22 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
              <b style={{ fontSize: 16, color: '#243044' }}>Edit Question (v{editingQuestion.version})</b>
              <button type="button" onClick={() => setEditingQuestion(null)} style={{ border: 0, background: 'transparent', fontSize: 22, cursor: 'pointer', color: '#687385' }}>×</button>
            </div>
            <label style={{ display: 'block', color: '#6b7587', fontSize: 11, fontWeight: 700, marginBottom: 12 }}>Question Text
              <textarea rows={4} value={editQuestionText} onChange={(event) => setEditQuestionText(event.target.value)} style={{ ...fieldStyle, display: 'block', marginTop: 5, resize: 'vertical' }} />
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 14 }}>
              <label style={{ color: '#6b7587', fontSize: 11, fontWeight: 700 }}>Marks
                <input type="number" min={1} max={100} value={editMarks} onChange={(event) => setEditMarks(Math.max(1, Number(event.target.value) || 1))} style={{ ...fieldStyle, marginTop: 5 }} />
              </label>
              <label style={{ color: '#6b7587', fontSize: 11, fontWeight: 700 }}>Difficulty
                <select value={editDifficulty} onChange={(event) => setEditDifficulty(event.target.value)} style={{ ...fieldStyle, marginTop: 5 }}>
                  {['Easy', 'Medium', 'Hard', 'Advanced'].map((value) => <option key={value}>{value}</option>)}
                </select>
              </label>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button type="button" className="btn btn-outline" onClick={() => setEditingQuestion(null)}>Cancel</button>
              <button type="button" className="btn btn-primary" onClick={() => void saveQuestionEdit()} disabled={busy || editQuestionText.trim().length < 8}>Save New Version</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
