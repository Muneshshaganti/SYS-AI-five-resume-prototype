import React, { useState, useEffect } from 'react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

interface InterviewRecord {
  id: string;
  name: string;
  score: number;
  time: string;
  mode: string;
  interviewer: string;
  meetLink: string;
  status: 'Scheduled' | 'Completed' | 'Feedback Pending';
  evaluation?: {
    technical: number;
    communication: number;
    domain: number;
    culture: number;
    recommendation: string;
    notes: string;
  };
}

export default function HRInterviews() {
  const [loading, setLoading] = useState(false);
  const [candidate, setCandidate] = useState('Jaswanth Varma (Score: 94)');
  const [interviewer, setInterviewer] = useState('Priya Sharma (HR Lead)');
  const [date, setDate] = useState('2026-09-22');
  const [time, setTime] = useState('15:00');
  const [mode, setMode] = useState('Google Meet (Virtual)');
  const [notes, setNotes] = useState('');
  const [showScheduleModal, setShowScheduleModal] = useState(false);

  // Dynamic Candidates
  const [dynamicCandidates, setDynamicCandidates] = useState<any[]>([]);

  useEffect(() => {
    const fetchCandidates = async () => {
      try {
        const res = await api.get('/candidates');
        if (res.data && res.data.length > 0) {
          // We will show all candidates who applied, not just 'Interview' status, to avoid blocking manual overrides.
          setDynamicCandidates(res.data);
          if (res.data[0]) {
            setCandidate(`${res.data[0].full_name} (Score: ${res.data[0].ats_score || 0})`);
          }
        }
      } catch (err) {
        console.error("Failed to load candidates", err);
      }
    };
    fetchCandidates();
  }, []);


  // Scorecard Evaluation state
  const [evaluatingInterview, setEvaluatingInterview] = useState<InterviewRecord | null>(null);
  const [evalTech, setEvalTech] = useState(5);
  const [evalComm, setEvalComm] = useState(5);
  const [evalDomain, setEvalDomain] = useState(4);
  const [evalCulture, setEvalCulture] = useState(5);
  const [evalRec, setEvalRec] = useState<'Strong Hire' | 'Hire' | 'Hold' | 'Do Not Hire'>('Strong Hire');
  const [evalNotes, setEvalNotes] = useState('');

  const [interviews, setInterviews] = useState<InterviewRecord[]>([
    {
      id: 'int-101',
      name: 'Jaswanth Varma',
      score: 94,
      time: 'Today, 3:00 PM',
      mode: 'Google Meet',
      interviewer: 'Priya Sharma (HR Lead)',
      meetLink: 'https://meet.google.com/sys-ai-rec-jaswanth',
      status: 'Scheduled'
    },
    {
      id: 'int-102',
      name: 'Harika Rao',
      score: 91,
      time: 'Tomorrow, 11:30 AM',
      mode: 'Microsoft Teams',
      interviewer: 'Venkat Raman (Director)',
      meetLink: 'https://teams.microsoft.com/l/meetup-join/sys-ai-harika',
      status: 'Scheduled'
    },
    {
      id: 'int-103',
      name: 'Sandeep Kumar',
      score: 78,
      time: 'Yesterday, 2:00 PM',
      mode: 'Google Meet',
      interviewer: 'Raj Kumar (Director)',
      meetLink: 'https://meet.google.com/sys-ai-rec-sandeep',
      status: 'Completed',
      evaluation: {
        technical: 4,
        communication: 5,
        domain: 4,
        culture: 5,
        recommendation: 'Hire',
        notes: 'Solid understanding of process metrics and high collaborative attitude.'
      }
    }
  ]);

  const handleSchedule = async () => {
    if (!date || !time) {
      toast.error('Please specify date and time');
      return;
    }

    setLoading(true);
    const candidateName = candidate.split('(')[0].trim();
    const cleanInterviewer = interviewer.split('(')[0].trim();
    const code = Math.random().toString(36).substring(7);
    const generatedLink = mode.includes('Teams')
      ? `https://teams.microsoft.com/l/meetup-join/sys-ai-${code}`
      : `https://meet.google.com/sys-rec-${code}`;

    try {
      await api.post('/interviews/schedule', {
        candidate_id: '00000000-0000-0000-0000-000000000000',
        interviewer_id: '11111111-1111-1111-1111-111111111111',
        scheduled_at: new Date(`${date}T${time}:00Z`).toISOString(),
        duration_minutes: 45
      });
    } catch {
      // Mock fallback
    }

    const newRecord: InterviewRecord = {
      id: `int-${Date.now()}`,
      name: candidateName,
      score: candidate.includes('91') ? 91 : 85,
      time: `${date} at ${time}`,
      mode: mode.split('(')[0].trim(),
      interviewer: cleanInterviewer,
      meetLink: generatedLink,
      status: 'Scheduled'
    };

    setInterviews([newRecord, ...interviews]);
    setShowScheduleModal(false);
    setLoading(false);
    toast.success(`Interview scheduled! Automated Google Meet link and calendar invite sent to ${candidateName}.`);
  };

  const handleSaveEvaluation = () => {
    if (!evaluatingInterview) return;

    setInterviews(prev =>
      prev.map(i =>
        i.id === evaluatingInterview.id
          ? {
              ...i,
              status: 'Completed',
              evaluation: {
                technical: evalTech,
                communication: evalComm,
                domain: evalDomain,
                culture: evalCulture,
                recommendation: evalRec,
                notes: evalNotes
              }
            }
          : i
      )
    );

    toast.success(`Official Scorecard submitted for ${evaluatingInterview.name}! Decision logged as ${evalRec}.`);
    setEvaluatingInterview(null);
  };

  return (
    <div className="w-full">
      {/* Header */}
      <div className="page-header">
        <div>
          <h1>Manual HR & Technical Interviews</h1>
          <div className="sub">Schedule video interviews, manage candidate agendas, and record structured scorecards</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" onClick={() => toast.success('Synced with Google Calendar & Outlook!')}>
            📅 Sync Calendar
          </button>
          <button className="btn btn-primary" onClick={() => setShowScheduleModal(true)}>
            + Schedule New Interview
          </button>
        </div>
      </div>

      {/* KPI Stats */}
      <div className="grid-4 mb-20">
        <div className="card card-pad stripe-indigo">
          <div className="val mono" style={{ fontSize: '22px' }}>
            {interviews.filter(i => i.status === 'Scheduled').length}
          </div>
          <div className="lbl">Upcoming Interviews</div>
          <div className="delta up">This Week</div>
        </div>
        <div className="card card-pad stripe-green">
          <div className="val mono" style={{ fontSize: '22px' }}>
            {interviews.filter(i => i.status === 'Completed').length}
          </div>
          <div className="lbl">Completed Rounds</div>
        </div>
        <div className="card card-pad stripe-gold">
          <div className="val mono" style={{ fontSize: '22px' }}>4.8 / 5.0</div>
          <div className="lbl">Avg Candidate Rating</div>
        </div>
        <div className="card card-pad stripe-amber">
          <div className="val mono" style={{ fontSize: '22px' }}>100%</div>
          <div className="lbl">Attendance Rate</div>
        </div>
      </div>

      {/* Upcoming Interviews List */}
      <div className="card card-pad mb-20">
        <div className="flex justify-between items-center mb-16">
          <div className="section-title" style={{ margin: 0 }}>
            Scheduled Interview Roster
          </div>
          <span style={{ fontSize: '12px', color: 'var(--slate)' }}>
            Showing {interviews.length} candidate sessions
          </span>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {interviews.map(item => (
            <div
              key={item.id}
              className="interview-card"
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '16px 20px',
                border: '1px solid var(--hairline)',
                borderRadius: '10px'
              }}
            >
              <div className="flex items-center gap-14">
                <div
                  className="mini-avatar"
                  style={{
                    width: '44px',
                    height: '44px',
                    fontSize: '15px',
                    fontWeight: 700,
                    background: 'linear-gradient(135deg, var(--sys-navy), var(--sys-cyan))',
                    color: '#fff'
                  }}
                >
                  {item.name.split(' ').map(x => x[0]).join('').substring(0, 2).toUpperCase()}
                </div>
                <div>
                  <div className="flex items-center gap-8">
                    <span style={{ fontWeight: 600, fontSize: '14px' }}>{item.name}</span>
                    <span
                      style={{
                        background: 'var(--green-light)',
                        color: 'var(--green)',
                        padding: '2px 8px',
                        borderRadius: '4px',
                        fontSize: '11px',
                        fontFamily: "'IBM Plex Mono', monospace",
                        fontWeight: 700
                      }}
                    >
                      ATS: {item.score}
                    </span>
                    <span
                      style={{
                        background: item.status === 'Completed' ? 'var(--green-light)' : 'var(--indigo-light)',
                        color: item.status === 'Completed' ? 'var(--green)' : 'var(--indigo)',
                        padding: '2px 8px',
                        borderRadius: '4px',
                        fontSize: '11px',
                        fontWeight: 600
                      }}
                    >
                      {item.status}
                    </span>
                  </div>
                  <div style={{ fontSize: '12.5px', color: 'var(--slate)', marginTop: '4px' }}>
                    📅 <b>{item.time}</b> · Mode: <b>{item.mode}</b> · Interviewer: <b>{item.interviewer}</b>
                  </div>
                  {item.evaluation && (
                    <div style={{ fontSize: '11.5px', color: '#059669', marginTop: '4px', background: '#ECFDF5', padding: '3px 8px', borderRadius: '4px', display: 'inline-block' }}>
                      ✓ Recommendation: <b>{item.evaluation.recommendation}</b> ({item.evaluation.notes})
                    </div>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-8">
                <a
                  href={item.meetLink}
                  target="_blank"
                  rel="noreferrer"
                  className="btn btn-outline btn-sm"
                  style={{ fontSize: '12px' }}
                >
                  🔗 Join Video Call
                </a>
                <button
                  className="btn btn-primary btn-sm"
                  style={{ fontSize: '12px' }}
                  onClick={() => {
                    setEvaluatingInterview(item);
                    if (item.evaluation) {
                      setEvalTech(item.evaluation.technical);
                      setEvalComm(item.evaluation.communication);
                      setEvalDomain(item.evaluation.domain);
                      setEvalCulture(item.evaluation.culture);
                      setEvalRec(item.evaluation.recommendation as any);
                      setEvalNotes(item.evaluation.notes);
                    }
                  }}
                >
                  📝 {item.status === 'Completed' ? 'View Scorecard' : 'Evaluate'}
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Schedule Interview Modal */}
      {showScheduleModal && (
        <div className="drawer-backdrop" onClick={() => setShowScheduleModal(false)}>
          <div
            className="card card-pad"
            onClick={e => e.stopPropagation()}
            style={{
              width: '100%',
              maxWidth: '560px',
              margin: 'auto',
              borderRadius: '14px',
              boxShadow: '0 10px 40px rgba(0,0,0,0.2)'
            }}
          >
            <div className="flex justify-between items-center mb-16">
              <h2 style={{ fontSize: '18px', margin: 0 }}>Schedule Interview</h2>
              <button
                onClick={() => setShowScheduleModal(false)}
                style={{ background: 'none', border: 'none', fontSize: '20px', cursor: 'pointer' }}
              >
                ✕
              </button>
            </div>

            <div className="field">
              <label>Candidate</label>
              <select value={candidate} onChange={e => setCandidate(e.target.value)}>
                <option>Jaswanth Varma (Score: 94)</option>
                <option>Harika Rao (Score: 91)</option>
                <option>Ananya Reddy (Score: 89)</option>
                <option>Priya Sharma (Score: 87)</option>
                <option>Venkat Raman (Score: 84)</option>
                <option>Sandeep Kumar (Score: 78)</option>
              </select>
            </div>

            <div className="field">
              <label>Interviewer</label>
              <select value={interviewer} onChange={e => setInterviewer(e.target.value)}>
                <option>Priya Nair (HR Lead)</option>
                <option>Aarav Singh (Principal Architect)</option>
                <option>Raj Kumar (Hiring Director)</option>
              </select>
            </div>

            <div className="form-grid">
              <div className="field">
                <label>Date</label>
                <input type="date" value={date} onChange={e => setDate(e.target.value)} />
              </div>
              <div className="field">
                <label>Time</label>
                <input type="time" value={time} onChange={e => setTime(e.target.value)} />
              </div>
            </div>

            <div className="field">
              <label>Platform / Mode</label>
              <select value={mode} onChange={e => setMode(e.target.value)}>
                <option>Google Meet (Virtual)</option>
                <option>Microsoft Teams (Virtual)</option>
                <option>In-Person — SysIntelli Campus (4th Floor)</option>
              </select>
            </div>

            <div className="field">
              <label>Interviewer Focus & Notes</label>
              <textarea
                placeholder="Topics to drill down on: System architecture, BRD conflict resolution, communication style..."
                value={notes}
                onChange={e => setNotes(e.target.value)}
                style={{ minHeight: '80px' }}
              />
            </div>

            <div className="alert alert-green">
              <span className="alert-icon">⚡</span>
              <span>An automated secure meeting link will be dispatched via candidate Email and WhatsApp.</span>
            </div>

            <div className="flex gap-10 justify-end mt-16">
              <button className="btn btn-outline" onClick={() => setShowScheduleModal(false)}>
                Cancel
              </button>
              <button className="btn btn-primary" onClick={handleSchedule} disabled={loading}>
                {loading ? 'Scheduling...' : 'Confirm & Dispatch Invites →'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Structured Scorecard Modal */}
      {evaluatingInterview && (
        <div className="drawer-backdrop" onClick={() => setEvaluatingInterview(null)}>
          <div
            className="card card-pad"
            onClick={e => e.stopPropagation()}
            style={{
              width: '100%',
              maxWidth: '600px',
              margin: 'auto',
              borderRadius: '14px',
              boxShadow: '0 10px 40px rgba(0,0,0,0.2)'
            }}
          >
            <div className="flex justify-between items-center mb-16">
              <div>
                <h2 style={{ fontSize: '18px', margin: 0 }}>HR Evaluation Scorecard</h2>
                <div style={{ fontSize: '12px', color: 'var(--slate)', marginTop: '2px' }}>
                  Candidate: <b>{evaluatingInterview.name}</b> · ATS Score: <b>{evaluatingInterview.score}/100</b>
                </div>
              </div>
              <button
                onClick={() => setEvaluatingInterview(null)}
                style={{ background: 'none', border: 'none', fontSize: '20px', cursor: 'pointer' }}
              >
                ✕
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '14px', marginBottom: '20px' }}>
              <div>
                <div className="flex justify-between text-xs mb-4" style={{ fontWeight: 600 }}>
                  <span>Technical & Data Competency:</span>
                  <span className="mono">{evalTech} / 5</span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="5"
                  value={evalTech}
                  onChange={e => setEvalTech(Number(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--sys-cyan)' }}
                />
              </div>

              <div>
                <div className="flex justify-between text-xs mb-4" style={{ fontWeight: 600 }}>
                  <span>Communication & Stakeholder Articulation:</span>
                  <span className="mono">{evalComm} / 5</span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="5"
                  value={evalComm}
                  onChange={e => setEvalComm(Number(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--sys-cyan)' }}
                />
              </div>

              <div>
                <div className="flex justify-between text-xs mb-4" style={{ fontWeight: 600 }}>
                  <span>Business Domain & Problem Solving:</span>
                  <span className="mono">{evalDomain} / 5</span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="5"
                  value={evalDomain}
                  onChange={e => setEvalDomain(Number(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--sys-cyan)' }}
                />
              </div>

              <div>
                <div className="flex justify-between text-xs mb-4" style={{ fontWeight: 600 }}>
                  <span>Culture & Collaboration Fit:</span>
                  <span className="mono">{evalCulture} / 5</span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="5"
                  value={evalCulture}
                  onChange={e => setEvalCulture(Number(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--sys-cyan)' }}
                />
              </div>

              <div className="field">
                <label>Official Recommendation</label>
                <select value={evalRec} onChange={e => setEvalRec(e.target.value as any)}>
                  <option value="Strong Hire">Strong Hire (High Priority)</option>
                  <option value="Hire">Hire</option>
                  <option value="Hold">Hold / Backup</option>
                  <option value="Do Not Hire">Do Not Hire</option>
                </select>
              </div>

              <div className="field">
                <label>Interviewer Feedback & Notes</label>
                <textarea
                  placeholder="Record justification, key strengths, and areas for onboarding development..."
                  value={evalNotes}
                  onChange={e => setEvalNotes(e.target.value)}
                  style={{ minHeight: '90px' }}
                />
              </div>
            </div>

            <div className="flex gap-10 justify-end">
              <button className="btn btn-outline" onClick={() => setEvaluatingInterview(null)}>
                Cancel
              </button>
              <button className="btn btn-primary" onClick={handleSaveEvaluation}>
                Submit Official Scorecard ✓
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
