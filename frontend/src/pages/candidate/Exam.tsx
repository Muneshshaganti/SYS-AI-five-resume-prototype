import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';

type Question = { id: number; section: string; question_text: string; question_type: string; difficulty: string; marks: number; options: string[] };
const TOKEN_KEY = 'sysai_assessment_token';
const LANGUAGES = ['python', 'java', 'javascript', 'cpp'];
const eventId = () => (typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2));

export default function Exam() {
  const navigate = useNavigate();
  const [questions, setQuestions] = useState<Question[]>([]);
  const [answers, setAnswers] = useState<Record<number, any>>({});
  const [expiresAt, setExpiresAt] = useState('');
  const [proctoringEnabled, setProctoringEnabled] = useState(false);
  const [languages, setLanguages] = useState<Record<number, string>>({});
  const [stdin, setStdin] = useState<Record<number, string>>({});
  const [results, setResults] = useState<Record<number, any>>({});
  const [runErrors, setRunErrors] = useState<Record<number, string>>({});
  const [runningId, setRunningId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const tokenRef = useRef('');
  const timers = useRef<Map<number, ReturnType<typeof setTimeout>>>(new Map());
  const fullscreenRef = useRef(false);

  const saveAnswer = useCallback(async (questionId: number, answer: any) => {
    if (!tokenRef.current) throw new Error('Assessment invitation token is missing.');
    await api.put('/candidate-assessments/invitation/answers', { question_id: questionId, answer }, { headers: { 'X-Assessment-Token': tokenRef.current } });
  }, []);

  useEffect(() => {
    const pending = timers.current;
    const token = sessionStorage.getItem(TOKEN_KEY) || '';
    tokenRef.current = token;
    if (!token) {
      setError('Assessment token is missing. Reopen your invitation link.');
      setLoading(false);
      return;
    }
    api.post('/candidate-assessments/invitation/start', null, { headers: { 'X-Assessment-Token': token } })
      .then((start) => {
        setProctoringEnabled(Boolean(start.data?.proctoring_enabled));
        return api.get('/candidate-assessments/invitation/questions', { headers: { 'X-Assessment-Token': token } });
      })
      .then((response) => {
        const rows: Question[] = response.data?.questions || [];
        setQuestions(rows);
        setAnswers(response.data?.answers || {});
        setExpiresAt(response.data?.expires_at || '');
        setLanguages(Object.fromEntries(rows.filter((row) => row.question_type === 'CODING').map((row) => [row.id, 'python'])));
      })
      .catch((requestError: any) => setError(requestError?.response?.data?.detail || 'Assessment could not be started.'))
      .finally(() => setLoading(false));
    return () => pending.forEach((timer) => clearTimeout(timer));
  }, []);

  const report = useCallback((type: string) => {
    if (!proctoringEnabled || !tokenRef.current) return;
    void api.post('/candidate-assessments/monitoring/events', {
      client_event_id: eventId(), event_type: type, occurred_at: new Date().toISOString(),
    }, { headers: { 'X-Assessment-Token': tokenRef.current } }).catch(() => undefined);
  }, [proctoringEnabled]);

  useEffect(() => {
    if (!proctoringEnabled) return undefined;
    const visibility = () => report(document.hidden ? 'TAB_HIDDEN' : 'TAB_VISIBLE');
    const fullscreen = () => {
      if (document.fullscreenElement) fullscreenRef.current = true;
      else if (fullscreenRef.current) { fullscreenRef.current = false; report('FULLSCREEN_EXIT'); }
    };
    const events: Array<[string, EventListener]> = [
      ['copy', () => report('COPY')], ['paste', () => report('PASTE')],
      ['visibilitychange', visibility], ['fullscreenchange', fullscreen],
      ['blur', () => report('WINDOW_BLUR')], ['focus', () => report('WINDOW_FOCUS')],
      ['offline', () => report('OFFLINE')], ['online', () => report('ONLINE')],
    ];
    events.forEach(([name, handler]) => (name === 'blur' || name === 'focus' || name === 'offline' || name === 'online' ? window : document).addEventListener(name, handler));
    return () => events.forEach(([name, handler]) => (name === 'blur' || name === 'focus' || name === 'offline' || name === 'online' ? window : document).removeEventListener(name, handler));
  }, [proctoringEnabled, report]);

  const changeAnswer = (id: number, value: any) => {
    setAnswers((current) => ({ ...current, [id]: value }));
    const old = timers.current.get(id);
    if (old) clearTimeout(old);
    const timer = setTimeout(() => {
      void saveAnswer(id, value).catch((e: any) => setError(e?.response?.data?.detail || 'An answer could not be saved. Check your connection.'));
      timers.current.delete(id);
    }, 700);
    timers.current.set(id, timer);
  };

  const runCode = async (question: Question) => {
    const source = String(answers[question.id] || '');
    if (!source.trim()) { setRunErrors((current) => ({ ...current, [question.id]: 'Enter code before running it.' })); return; }
    setRunningId(question.id);
    setRunErrors((current) => ({ ...current, [question.id]: '' }));
    try {
      await saveAnswer(question.id, source);
      const response = await api.post('/candidate-assessments/invitation/execute', {
        question_id: question.id, language: languages[question.id] || 'python', source_code: source, stdin: stdin[question.id] || '',
      }, { headers: { 'X-Assessment-Token': tokenRef.current } });
      setResults((current) => ({ ...current, [question.id]: response.data }));
    } catch (e: any) {
      setResults((current) => ({ ...current, [question.id]: null }));
      setRunErrors((current) => ({ ...current, [question.id]: e?.response?.data?.detail || 'Remote code runner is unavailable.' }));
    } finally { setRunningId(null); }
  };

  const submit = async () => {
    if (!window.confirm('Submit the assessment now? You cannot change your answers after submission.')) return;
    setSubmitting(true); setError('');
    try {
      timers.current.forEach(clearTimeout); timers.current.clear();
      setSaving(true);
      await Promise.all(Object.entries(answers).map(([id, answer]) => saveAnswer(Number(id), answer)));
      setSaving(false);
      await api.post('/candidate-assessments/invitation/submit', null, { headers: { 'X-Assessment-Token': tokenRef.current } });
      sessionStorage.setItem('sysai_assessment_submitted', 'true');
      navigate('/candidate-view/submitted?type=assessment');
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Assessment submission failed. Previously saved answers remain on the server.');
    } finally { setSaving(false); setSubmitting(false); }
  };

  if (loading) return <div className="cand-shell"><div className="cand-card">Opening your assessment…</div></div>;
  return <div className="cand-shell"><div className="cand-card" style={{ maxWidth: '900px' }}>
    <h2 style={{ fontSize: '22px', marginBottom: '8px' }}>Assessment workspace</h2>
    {expiresAt && <p className="text-xs text-slate mb-12">Attempt expires: {new Date(expiresAt).toLocaleString('en-IN')}</p>}
    <div className="alert alert-amber mb-16" role="status">Code execution is optional and uses a separately configured remote sandbox; the API server never runs candidate code and output is not automatically graded. {proctoringEnabled ? 'Optional browser telemetry is active; events are client-reported indicators, not proof of misconduct.' : 'Browser telemetry is not enabled for this attempt.'}</div>
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    {questions.map((question, index) => <div className="card card-pad mb-16" key={question.id}>
      <div className="flex justify-between flex-wrap gap-8 mb-8"><b>Question {index + 1} · {question.section}</b><span className="text-xs text-slate">{question.question_type} · {question.marks} marks</span></div>
      <p className="mb-12">{question.question_text}</p>
      {question.question_type === 'MCQ' ? <div className="flex flex-col gap-8">
        {question.options.map((option) => <label key={option} className="flex items-start gap-8"><input type="radio" name={'question-' + question.id} checked={answers[question.id] === option} onChange={() => changeAnswer(question.id, option)} />{option}</label>)}
      </div> : <div className="field">
        <textarea rows={question.question_type === 'CODING' ? 10 : 5} value={answers[question.id] ?? ''} onChange={(event) => changeAnswer(question.id, event.target.value)} placeholder={question.question_type === 'CODING' ? 'Write your code here. It will be stored for review.' : 'Enter your answer…'} />
        <span className="text-xs text-slate">Autosave runs shortly after you stop typing.</span>
        {question.question_type === 'CODING' && <div className="mt-12">
          <div className="flex gap-8 flex-wrap items-center"><label htmlFor={'lang-' + question.id}>Language</label>
            <select id={'lang-' + question.id} value={languages[question.id] || 'python'} onChange={(event) => setLanguages((current) => ({ ...current, [question.id]: event.target.value }))}>
              {LANGUAGES.map((language) => <option key={language} value={language}>{language}</option>)}
            </select>
            <button type="button" className="btn btn-outline btn-sm" disabled={runningId === question.id} onClick={() => void runCode(question)}>{runningId === question.id ? 'Running remotely…' : 'Run code'}</button>
          </div>
          <div className="field mt-8"><label htmlFor={'stdin-' + question.id}>Standard input (optional)</label><textarea id={'stdin-' + question.id} rows={2} value={stdin[question.id] || ''} onChange={(event) => setStdin((current) => ({ ...current, [question.id]: event.target.value }))} /></div>
          {runErrors[question.id] && <div className="alert alert-amber mt-8" role="alert">{runErrors[question.id]}</div>}
          {results[question.id] && <div className="card card-pad mt-8"><b>Runner: {results[question.id].status}</b><div className="text-xs text-slate mt-8">Output</div><pre className="text-xs whitespace-pre-wrap">{results[question.id].stdout || '(no standard output)'}</pre><div className="text-xs text-slate mt-8">Execution status: not graded</div>{(results[question.id].stderr || results[question.id].compile_output || results[question.id].message) && <pre className="text-xs whitespace-pre-wrap">{[results[question.id].compile_output, results[question.id].stderr, results[question.id].message].filter(Boolean).join('\n')}</pre>}</div>}
        </div>}
      </div>}
    </div>)}
    {questions.length === 0 && <p className="text-sm text-slate">No active questions are available. Contact the recruitment team.</p>}
    <div className="flex items-center justify-between gap-8 flex-wrap"><span className="text-xs text-slate">{Object.keys(answers).length} answer(s) saved or queued{saving ? ' · saving' : ''}</span><button className="btn btn-primary" disabled={submitting || saving || questions.length === 0} onClick={() => void submit()}>{submitting ? 'Submitting…' : 'Submit assessment'}</button></div>
  </div></div>;
}
