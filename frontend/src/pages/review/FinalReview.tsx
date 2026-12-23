import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';
import { useNavigate } from 'react-router-dom';

type AssessmentResult = {
  id: number;
  attempt_id: number;
  candidate_name: string;
  candidate_email: string;
  application_id: number;
  assessment_title: string;
  auto_score: number;
  total_marks: number;
  percentage?: number | null;
  breakdown: { objective_max_marks?: number; questions?: { question_id: number; question_type: string; marks: number; awarded: number | null; grading: string }[] };
  requires_hr_review: boolean;
  review_status: string;
  hr_score?: number | null;
  hr_review_notes?: string | null;
  created_at: string;
};

export default function FinalReview() {
  const navigate = useNavigate();
  const [results, setResults] = useState<AssessmentResult[]>([]);
  const [scores, setScores] = useState<Record<number, string>>({});
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState('');
  const [filter, setFilter] = useState('ALL');

  const loadResults = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const response = await api.get('/assessments/results');
      const rows: AssessmentResult[] = response.data?.results || [];
      setResults(rows);
      setScores((current) => {
        const next = { ...current };
        rows.forEach((item) => { if (next[item.id] === undefined) next[item.id] = ''; });
        return next;
      });
    } catch (requestError: any) {
      setError(requestError?.response?.data?.detail || 'Assessment results could not be loaded. Check reviewer permissions.');
      setResults([]);
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { void loadResults(); }, [loadResults]);

  const review = async (resultId: number) => {
    const scoreText = scores[resultId] ?? '';
    const score = Number(scoreText);
    const reviewNotes = (notes[resultId] || '').trim();
    if (scoreText.trim() === '' || !Number.isFinite(score) || score < 0 || score > 100) {
      toast.error('Enter an HR score between 0 and 100.'); return;
    }
    if (reviewNotes.length < 3) { toast.error('Add HR review notes (at least 3 characters).'); return; }
    setBusyId(resultId); setError('');
    try {
      await api.post('/assessments/results/' + resultId + '/review', { score, notes: reviewNotes });
      toast.success('HR assessment review saved.');
      await loadResults();
    } catch (requestError: any) {
      toast.error(requestError?.response?.data?.detail || 'HR review could not be saved.');
    } finally { setBusyId(null); }
  };

  const visible = results.filter((item) => {
    if (filter === 'PENDING') return item.requires_hr_review && item.review_status !== 'REVIEWED';
    if (filter === 'REVIEWED') return item.review_status === 'REVIEWED';
    if (filter === 'AUTO_GRADED') return item.review_status === 'AUTO_GRADED';
    return true;
  });

  const exportCsv = () => {
    const rows = [
      ['Result ID', 'Application ID', 'Candidate', 'Email', 'Assessment', 'Objective Points', 'Objective Max Marks', 'Objective Percentage', 'Review Status', 'HR Score', 'HR Notes'],
      ...visible.map((item) => [
        item.id, item.application_id, item.candidate_name, item.candidate_email, item.assessment_title,
        item.auto_score, item.breakdown?.objective_max_marks ?? 0, item.percentage ?? '', item.review_status,
        item.hr_score ?? '', item.hr_review_notes ?? '',
      ]),
    ];
    const csv = rows.map((row) => row.map((value) => '"' + String(value ?? '').replace(/"/g, '""') + '"').join(',')).join('\n');
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }));
    const link = document.createElement('a');
    link.href = url; link.download = 'assessment-review-results.csv'; link.click();
    URL.revokeObjectURL(url);
  };

  return <div className="w-full">
    <div className="page-header">
      <div><h1>Assessment Results & HR Review</h1><div className="sub">Review persisted candidate answers and record human scores for subjective, scenario and coding questions.</div></div>
      <div className="flex gap-8">
        <button className="btn btn-outline" onClick={exportCsv} disabled={!visible.length}>Export CSV</button>
        <button className="btn btn-outline" onClick={() => void loadResults()} disabled={loading}>Refresh</button>
        <button className="btn btn-outline" onClick={() => navigate('/final-scoring')}>Combined Final Scoring</button>
        <button className="btn btn-primary" onClick={() => navigate('/decisions')}>Proceed to Decisions</button>
      </div>
    </div>
    <div className="alert alert-amber mb-16" role="status">
      Objective MCQ questions are scored by the API. Written, scenario, debugging and coding answers need HR review. Candidate code is stored as text and is never executed by this server. No proctoring or face-matching score is generated.
    </div>
    {error && <div className="alert alert-amber mb-16" role="alert">{error}</div>}
    <div className="card card-pad mb-16">
      <div className="flex items-center justify-between gap-8 flex-wrap">
        <div className="section-title">Assessment review queue</div>
        <div className="flex gap-8 flex-wrap">
          <select aria-label="Filter assessment results" value={filter} onChange={(event) => setFilter(event.target.value)}>
            <option value="ALL">All results</option>
            <option value="PENDING">Pending HR review</option>
            <option value="REVIEWED">HR reviewed</option>
            <option value="AUTO_GRADED">Auto graded</option>
          </select>
          <span className="text-sm text-slate">{visible.length} result(s)</span>
        </div>
      </div>
      {loading ? <div className="text-sm text-slate p-16">Loading assessment results…</div> : visible.length === 0 ? <div className="text-sm text-slate p-16">No assessment results match this filter.</div> : (
        <div className="flex flex-col gap-16">
          {visible.map((item) => <section key={item.id} className="card card-pad">
            <div className="flex items-start justify-between gap-8 flex-wrap">
              <div><b>{item.candidate_name}</b><div className="text-xs text-slate">{item.candidate_email} · Application #{item.application_id}</div><div className="text-sm mt-8">{item.assessment_title}</div></div>
              <span className="badge">{item.review_status.replaceAll('_', ' ')}</span>
            </div>
            <div className="grid-2 mt-12">
              <div><span className="text-xs text-slate">Objective points</span><div><b>{item.auto_score} / {item.breakdown?.objective_max_marks ?? 0}</b></div></div>
              <div><span className="text-xs text-slate">Objective percentage</span><div><b>{item.percentage == null ? 'Not finalised — manual review required' : item.percentage + '%'}</b></div></div>
              <div><span className="text-xs text-slate">HR score</span><div><b>{item.hr_score == null ? 'Pending' : item.hr_score + '%'}</b></div></div>
              <div><span className="text-xs text-slate">Submitted</span><div><b>{new Date(item.created_at).toLocaleString()}</b></div></div>
            </div>
            {item.breakdown?.questions && <div className="mt-12">
              <div className="text-sm font-semibold mb-8">Question scoring</div>
              {item.breakdown.questions.map((question) => <div key={question.question_id} className="flex justify-between border-b py-6 text-sm">
                <span>Question #{question.question_id} · {question.question_type} · {question.marks} marks</span>
                <b>{question.grading === 'OBJECTIVE' ? question.awarded + ' awarded' : 'HR review required'}</b>
              </div>)}
            </div>}
            {item.review_status === 'REVIEWED' ? <div className="alert alert-success mt-12">
              HR review saved: {item.hr_score}% · {item.hr_review_notes}
            </div> : item.requires_hr_review ? <div className="mt-16">
              <div className="section-title">HR scoring</div>
              <div className="grid-2">
                <div className="field"><label htmlFor={'hr-score-' + item.id}>Score (%)</label><input id={'hr-score-' + item.id} type="number" min="0" max="100" step="0.5" value={scores[item.id] ?? ''} onChange={(event) => setScores((current) => ({ ...current, [item.id]: event.target.value }))} placeholder="0-100" /></div>
                <div className="field"><label htmlFor={'hr-notes-' + item.id}>Review notes</label><textarea id={'hr-notes-' + item.id} rows={2} value={notes[item.id] ?? ''} onChange={(event) => setNotes((current) => ({ ...current, [item.id]: event.target.value }))} placeholder="Evidence-based assessment notes…" /></div>
              </div>
              <button className="btn btn-primary" disabled={busyId === item.id} onClick={() => void review(item.id)}>{busyId === item.id ? 'Saving…' : 'Submit HR review'}</button>
            </div> : <div className="text-sm text-slate mt-12">Objective-only result. No manual review is required by the current grading policy.</div>}
          </section>)}
        </div>
      )}
    </div>
  </div>;
};
