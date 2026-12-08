import React, { useEffect, useMemo, useState } from 'react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

type Job = { id: number; title: string; department?: string; status?: string };
type Question = { id: number; question_text: string; question_type: string; difficulty: string; marks: number; options: string[]; source: string; version: number; active?: boolean };
type Section = { id?: number; name: string; description: string; duration_minutes: number; questions: Question[] };
type Blueprint = { id: number; job_id: number; title: string; description?: string | null; duration_minutes: number; passing_score: number; status: string; version: number; sections: Section[]; question_count: number };
const defaultSections: Section[] = [
  { name: 'Technical Knowledge', description: 'Core role-specific concepts and fundamentals', duration_minutes: 15, questions: [] },
  { name: 'Problem Solving', description: 'Practical reasoning, debugging and applied scenarios', duration_minutes: 20, questions: [] },
  { name: 'Communication & Scenarios', description: 'Workplace judgement and communication', duration_minutes: 15, questions: [] },
];

export default function AssessmentSetup() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [blueprints, setBlueprints] = useState<Blueprint[]>([]);
  const [jobId, setJobId] = useState('');
  const [blueprint, setBlueprint] = useState<Blueprint | null>(null);
  const [title, setTitle] = useState('Technical Assessment');
  const [description, setDescription] = useState('');
  const [duration, setDuration] = useState(60);
  const [passingScore, setPassingScore] = useState(70);
  const [sections, setSections] = useState<Section[]>(defaultSections);
  const [newSection, setNewSection] = useState('');
  const [questionText, setQuestionText] = useState('');
  const [questionType, setQuestionType] = useState('MCQ');
  const [difficulty, setDifficulty] = useState('Medium');
  const [marks, setMarks] = useState(5);
  const [optionsText, setOptionsText] = useState('Option A\nOption B\nOption C\nOption D');
  const [answerKey, setAnswerKey] = useState('Option A');
  const [selectedSectionId, setSelectedSectionId] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const questionCount = useMemo(
    () => blueprint?.sections.reduce((sum, section) => sum + section.questions.filter((question) => question.active !== false).length, 0) ?? 0,
    [blueprint],
  );

  const loadBlueprints = async (selectedJob: string) => {
    if (!selectedJob) { setBlueprints([]); return; }
    const response = await api.get('/assessments/', { params: { job_id: selectedJob } });
    setBlueprints(response.data?.assessments || []);
  };

  useEffect(() => {
    api.get('/jobs/')
      .then((response) => {
        const items = response.data?.jobs || [];
        setJobs(items);
        if (items.length) setJobId(String(items[0].id));
      })
      .catch((requestError: any) => setError(requestError?.response?.data?.detail || 'Jobs could not be loaded.'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!jobId) return;
    loadBlueprints(jobId).catch((requestError: any) => setError(requestError?.response?.data?.detail || 'Saved assessments could not be loaded.'));
  }, [jobId]);

  const selectBlueprint = async (id: string) => {
    if (!id) { setBlueprint(null); setSections(defaultSections); setTitle('Technical Assessment'); return; }
    setBusy(true); setError('');
    try {
      const response = await api.get('/assessments/blueprint/' + id);
      const item: Blueprint = response.data;
      setBlueprint(item); setTitle(item.title); setDescription(item.description || '');
      setDuration(item.duration_minutes); setPassingScore(item.passing_score); setSections(item.sections || []);
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Assessment could not be opened.');
    } finally { setBusy(false); }
  };

  const createBlueprint = async () => {
    if (!jobId) { toast.error('Select a job first.'); return; }
    if (!title.trim() || sections.length === 0) { toast.error('Add an assessment title and at least one section.'); return; }
    setBusy(true); setError('');
    try {
      const response = await api.post('/assessments/', {
        job_id: Number(jobId), title: title.trim(), description: description.trim() || null,
        duration_minutes: duration, passing_score: passingScore,
        sections: sections.map((section) => ({ name: section.name, description: section.description, duration_minutes: section.duration_minutes, questions: [] })),
      });
      setBlueprint(response.data); setSections(response.data.sections);
      await loadBlueprints(jobId);
      toast.success('Assessment blueprint saved to the database.');
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Assessment could not be saved.');
    } finally { setBusy(false); }
  };

  const generateQuestions = async () => {
    if (!blueprint || blueprint.status !== 'DRAFT') { toast.error('Save a draft assessment before generating questions.'); return; }
    setBusy(true); setError('');
    try {
      const response = await api.post('/assessments/' + blueprint.id + '/generate');
      setBlueprint(response.data.assessment); setSections(response.data.assessment.sections);
      toast.success(String(response.data.generated_count) + ' questions generated and saved.');
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Question generation failed. Check the assessment AI provider settings.');
    } finally { setBusy(false); }
  };

  const addSection = () => {
    const name = newSection.trim();
    if (!name) return;
    if (blueprint) { toast.error('Section structure is locked after the draft is saved.'); return; }
    if (sections.some((section) => section.name.toLowerCase() === name.toLowerCase())) { toast.error('A section with that name already exists.'); return; }
    setSections((items) => [...items, { name, description: 'Evaluation of ' + name, duration_minutes: 15, questions: [] }]);
    setNewSection('');
  };

  const addManualQuestion = async () => {
    if (!blueprint) { toast.error('Save the assessment blueprint first.'); return; }
    if (!selectedSectionId || questionText.trim().length < 8) { toast.error('Select a section and enter a question of at least 8 characters.'); return; }
    const options = questionType === 'MCQ' ? optionsText.split('\n').map((value) => value.trim()).filter(Boolean) : [];
    if (questionType === 'MCQ' && (options.length < 2 || !options.includes(answerKey.trim()))) { toast.error('MCQ requires at least two options and a matching correct answer.'); return; }
    setBusy(true); setError('');
    try {
      const response = await api.post('/assessments/' + blueprint.id + '/sections/' + selectedSectionId + '/questions', {
        question_text: questionText.trim(), question_type: questionType, difficulty, marks, options,
        answer_key: questionType === 'MCQ' ? answerKey.trim() : null,
        rubric: questionType === 'MCQ' ? null : { criteria: ['Accuracy', 'Completeness', 'Reasoning'] },
        source: 'MANUAL',
      });
      setBlueprint(response.data.assessment); setSections(response.data.assessment.sections); setQuestionText('');
      toast.success('Question saved with version history.');
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Question could not be saved.');
    } finally { setBusy(false); }
  };

  const publish = async () => {
    if (!blueprint || !window.confirm('Publish this assessment? Published questions cannot be edited.')) return;
    setBusy(true); setError('');
    try {
      const response = await api.post('/assessments/' + blueprint.id + '/publish');
      setBlueprint(response.data.assessment); await loadBlueprints(jobId);
      toast.success('Assessment published. You can now invite candidates.');
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Assessment could not be published.');
    } finally { setBusy(false); }
  };

  const deactivateQuestion = async (questionId: number) => {
    if (!blueprint || !window.confirm('Deactivate this question? Its history will remain stored.')) return;
    setBusy(true);
    try {
      await api.delete('/assessments/questions/' + questionId);
      const response = await api.get('/assessments/blueprint/' + blueprint.id);
      setBlueprint(response.data); setSections(response.data.sections); toast.success('Question deactivated.');
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Question could not be deactivated.');
    } finally { setBusy(false); }
  };

  if (loading) return <div className="card card-pad">Loading jobs and assessment tools…</div>;

  return <div className="w-full">
    <div className="page-header">
      <div><h1>Assessment Builder</h1><div className="sub">Create and persist assessment blueprints, questions and publication state.</div></div>
      <button className="btn btn-outline" onClick={() => window.location.assign('/invitations')}>Manage invitations</button>
    </div>
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    <div className="card card-pad mb-16">
      <div className="section-title">1. Select job and draft</div>
      <div className="grid-2">
        <div className="field"><label>Job</label><select value={jobId} onChange={(event) => { setJobId(event.target.value); setBlueprint(null); setTitle('Technical Assessment'); setSections(defaultSections); }}>
          <option value="">Select a job</option>{jobs.map((job) => <option key={job.id} value={String(job.id)}>{job.title} · {job.department || 'General'}</option>)}
        </select></div>
        <div className="field"><label>Existing assessment</label><select value={blueprint?.id ? String(blueprint.id) : ''} onChange={(event) => void selectBlueprint(event.target.value)}>
          <option value="">Create a new draft</option>{blueprints.map((item) => <option key={item.id} value={String(item.id)}>{item.title} · {item.status}</option>)}
        </select></div>
        <div className="field"><label>Assessment title</label><input value={title} onChange={(event) => setTitle(event.target.value)} disabled={!!blueprint} /></div>
        <div className="field"><label>Duration (minutes)</label><input type="number" min={1} max={600} value={duration} onChange={(event) => setDuration(Number(event.target.value))} disabled={!!blueprint} /></div>
        <div className="field"><label>Passing score (%)</label><input type="number" min={0} max={100} value={passingScore} onChange={(event) => setPassingScore(Number(event.target.value))} disabled={!!blueprint} /></div>
        <div className="field"><label>Description</label><input value={description} onChange={(event) => setDescription(event.target.value)} disabled={!!blueprint} /></div>
      </div>
      {!blueprint && <>
        <div className="section-title mt-16">Assessment sections</div>
        {sections.map((section, index) => <div key={section.name} className="flex items-center justify-between gap-8 border-b py-8">
          <div><b>{index + 1}. {section.name}</b><div className="text-xs text-slate">{section.description} · {section.duration_minutes} min</div></div>
          <button className="btn btn-ghost btn-sm" onClick={() => setSections((items) => items.filter((item) => item.name !== section.name))}>Remove</button>
        </div>)}
        <div className="flex gap-8 mt-12"><input aria-label="New section name" placeholder="New section name" value={newSection} onChange={(event) => setNewSection(event.target.value)} /><button className="btn btn-outline" onClick={addSection}>Add section</button></div>
        <button className="btn btn-primary mt-16" disabled={busy || !jobId || !title.trim()} onClick={() => void createBlueprint()}>{busy ? 'Saving…' : 'Save assessment draft'}</button>
      </>}
      {blueprint && <div className="mt-12 flex items-center gap-8 flex-wrap">
        <span className="badge">{blueprint.status}</span><span className="text-sm text-slate">{questionCount} question(s) · Version {blueprint.version}</span>
        <button className="btn btn-outline" disabled={busy || blueprint.status !== 'DRAFT'} onClick={() => void generateQuestions()}>{busy ? 'Working…' : 'Generate questions with AI'}</button>
        <button className="btn btn-primary" disabled={busy || blueprint.status !== 'DRAFT' || questionCount === 0} onClick={() => void publish()}>Publish assessment</button>
      </div>}
    </div>
    {blueprint && <>
      <div className="card card-pad mb-16"><div className="section-title">2. Saved questions</div>
        {sections.map((section) => <div key={section.id} className="mb-16">
          <h3>{section.name}</h3>
          {section.questions.map((question) => <div key={question.id} className="border-b py-8">
            <div className="flex justify-between gap-8"><div>
              <b className={question.active === false ? 'text-slate line-through' : ''}>{question.question_text}</b>
              <div className="text-xs text-slate">{question.question_type} · {question.difficulty} · {question.marks} marks · {question.source} · v{question.version} · {question.active === false ? 'Inactive' : 'Active'}</div>
              {question.options?.length > 0 && <div className="text-xs text-slate">{question.options.join(' · ')}</div>}
            </div>
            {blueprint.status === 'DRAFT' && question.active !== false && <button className="btn btn-ghost btn-sm" onClick={() => void deactivateQuestion(question.id)}>Deactivate</button>}
            </div>
          </div>)}
          {section.questions.filter((question) => question.active !== false).length === 0 && <div className="text-sm text-slate">No active questions in this section yet.</div>}
        </div>)}
      </div>
      {blueprint.status === 'DRAFT' && <div className="card card-pad">
        <div className="section-title">3. Add a manual question</div>
        <div className="grid-2">
          <div className="field"><label>Section</label><select value={selectedSectionId} onChange={(event) => setSelectedSectionId(event.target.value)}>
            <option value="">Select section</option>{sections.filter((section) => section.id).map((section) => <option key={section.id} value={String(section.id)}>{section.name}</option>)}
          </select></div>
          <div className="field"><label>Question type</label><select value={questionType} onChange={(event) => setQuestionType(event.target.value)}>
            {['MCQ', 'SUBJECTIVE', 'SCENARIO', 'SITUATIONAL', 'CODING', 'DEBUGGING'].map((type) => <option key={type}>{type}</option>)}
          </select></div>
          <div className="field"><label>Difficulty</label><select value={difficulty} onChange={(event) => setDifficulty(event.target.value)}><option>Easy</option><option>Medium</option><option>Hard</option><option>Advanced</option></select></div>
          <div className="field"><label>Marks</label><input type="number" min={1} max={100} value={marks} onChange={(event) => setMarks(Number(event.target.value))} /></div>
        </div>
        <div className="field"><label>Question text</label><textarea rows={4} value={questionText} onChange={(event) => setQuestionText(event.target.value)} placeholder="Enter a complete assessment question…" /></div>
        {questionType === 'MCQ' && <>
          <div className="field"><label>Options (one per line)</label><textarea rows={4} value={optionsText} onChange={(event) => setOptionsText(event.target.value)} /></div>
          <div className="field"><label>Correct answer (must exactly match an option)</label><input value={answerKey} onChange={(event) => setAnswerKey(event.target.value)} /></div>
        </>}
        <button className="btn btn-primary" disabled={busy || !selectedSectionId || questionText.trim().length < 8} onClick={() => void addManualQuestion()}>Save manual question</button>
      </div>}
    </>}
    {blueprint?.status === 'PUBLISHED' && <div className="alert alert-success mt-16" role="status">Assessment published. Open Invitations to select applications and issue secure candidate invitations.</div>}
  </div>;
}
