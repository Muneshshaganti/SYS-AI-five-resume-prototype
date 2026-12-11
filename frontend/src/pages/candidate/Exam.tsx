import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';

type Question = {
  id: number;
  section: string;
  question_text: string;
  question_type: string;
  difficulty: string;
  marks: number;
  options: string[];
};
const TOKEN_KEY = 'sysai_assessment_token';

export default function Exam() {
  const navigate = useNavigate();
  const [questions, setQuestions] = useState<Question[]>([]);
  const [answers, setAnswers] = useState<Record<number, any>>({});
  const [expiresAt, setExpiresAt] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const tokenRef = useRef('');
  const timers = useRef<Map<number, ReturnType<typeof setTimeout>>>(new Map());

  const saveAnswer = useCallback(async (questionId: number, answer: any) => {
    const token = tokenRef.current;
    if (!token) throw new Error('Assessment invitation token is missing.');
    await api.put('/candidate-assessments/invitation/answers', { question_id: questionId, answer }, {
      headers: { 'X-Assessment-Token': token },
    });
  }, []);

  useEffect(() => {
    const pendingTimers = timers.current;
    const token = sessionStorage.getItem(TOKEN_KEY) || '';
    tokenRef.current = token;
    if (!token) {
      setError('Assessment token is missing. Reopen your invitation link.');
      setLoading(false);
      return;
    }
    api.post('/candidate-assessments/invitation/start', null, { headers: { 'X-Assessment-Token': token } })
      .then(() => api.get('/candidate-assessments/invitation/questions', { headers: { 'X-Assessment-Token': token } }))
      .then((response) => {
        setQuestions(response.data?.questions || []);
        setAnswers(response.data?.answers || {});
        setExpiresAt(response.data?.expires_at || '');
      })
      .catch((requestError: any) => setError(requestError?.response?.data?.detail || 'Assessment could not be started.'))
      .finally(() => setLoading(false));
    return () => pendingTimers.forEach((timer) => clearTimeout(timer));
  }, []);

  const changeAnswer = (questionId: number, answer: any) => {
    setAnswers((current) => ({ ...current, [questionId]: answer }));
    const existing = timers.current.get(questionId);
    if (existing) clearTimeout(existing);
    const timer = setTimeout(() => {
      void saveAnswer(questionId, answer).catch((requestError: any) => {
        setError(requestError?.response?.data?.detail || 'An answer could not be saved. Check your connection and retry.');
      });
      timers.current.delete(questionId);
    }, 700);
    timers.current.set(questionId, timer);
  };

  const submit = async () => {
    if (!window.confirm('Submit the assessment now? You cannot change your answers after submission.')) return;
    setSubmitting(true); setError('');
    try {
      timers.current.forEach((timer) => clearTimeout(timer));
      timers.current.clear();
      setSaving(true);
      await Promise.all(Object.entries(answers).map(([questionId, answer]) => saveAnswer(Number(questionId), answer)));
      setSaving(false);
      await api.post('/candidate-assessments/invitation/submit', null, {
        headers: { 'X-Assessment-Token': tokenRef.current },
      });
      sessionStorage.setItem('sysai_assessment_submitted', 'true');
      navigate('/candidate-view/submitted?type=assessment');
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Assessment submission failed. Your previously saved answers remain on the server.');
    } finally { setSaving(false); setSubmitting(false); }
  };

  if (loading) return <div className="cand-shell"><div className="cand-card">Opening your assessment…</div></div>;

  return <div className="cand-shell"><div className="cand-card" style={{ maxWidth: '900px' }}>
    <h2 style={{ fontSize: '22px', marginBottom: '8px' }}>Assessment workspace</h2>
    {expiresAt && <p className="text-xs text-slate mb-12">Attempt expires: {new Date(expiresAt).toLocaleString('en-IN')}</p>}
    <div className="alert alert-amber mb-16" role="status">Answers are saved to the server as you work. Coding answers are stored as text only; code execution, webcam monitoring and proctoring are not enabled.</div>
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    {questions.map((question, index) => <div className="card card-pad mb-16" key={question.id}>
      <div className="flex justify-between flex-wrap gap-8 mb-8"><b>Question {index + 1} · {question.section}</b><span className="text-xs text-slate">{question.question_type} · {question.marks} marks</span></div>
      <p className="mb-12">{question.question_text}</p>
      {question.question_type === 'MCQ' ? <div className="flex flex-col gap-8">
        {question.options.map((option) => <label key={option} className="flex items-start gap-8"><input type="radio" name={'question-' + question.id} checked={answers[question.id] === option} onChange={() => changeAnswer(question.id, option)} />{option}</label>)}
      </div> : <div className="field">
        <textarea rows={question.question_type === 'CODING' ? 10 : 5} value={answers[question.id] ?? ''} onChange={(event) => changeAnswer(question.id, event.target.value)} placeholder={question.question_type === 'CODING' ? 'Write your code here. It will be stored for review, not executed.' : 'Enter your answer…'} />
        <span className="text-xs text-slate">Autosave runs shortly after you stop typing.</span>
      </div>}
    </div>)}
    {questions.length === 0 && <p className="text-sm text-slate">No active questions are available in this assessment. Contact the recruitment team.</p>}
    <div className="flex items-center justify-between gap-8 flex-wrap">
      <span className="text-xs text-slate">{Object.keys(answers).length} answer(s) saved or queued{saving ? ' · saving' : ''}</span>
      <button className="btn btn-primary" disabled={submitting || saving || questions.length === 0} onClick={() => void submit()}>{submitting ? 'Submitting…' : 'Submit assessment'}</button>
    </div>
  </div></div>;
}
