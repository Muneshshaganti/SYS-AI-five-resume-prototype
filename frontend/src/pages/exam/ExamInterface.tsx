import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Webcam from 'react-webcam';
import Editor from '@monaco-editor/react';
import { AlertCircle, Clock, Send, ShieldAlert, CheckCircle2, Loader2 } from 'lucide-react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

export default function ExamInterface() {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const [timeLeft, setTimeLeft] = useState(3600); // 60 mins
  const [code, setCode] = useState('def solution():\n    # Write your code here\n    pass');
  const [warnings, setWarnings] = useState(0);
  const [examComplete, setExamComplete] = useState(false);
  const [attemptId, setAttemptId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [examData, setExamData] = useState<any>(null);

  const webcamRef = useRef<Webcam>(null);
  const handleSubmitRef = useRef<() => Promise<void>>(async () => {});

  // Fetch Exam Attempt
  useEffect(() => {
    async function startExam() {
      try {
        const res = await api.post('/exam/start', { token: sessionId });
        setAttemptId(res.data.attempt_id);
        setTimeLeft(res.data.time_remaining || 3600);
        setExamData(res.data);
      } catch {
        toast.error("Failed to start exam. Invalid or expired token.");
        navigate('/');
      } finally {
        setLoading(false);
      }
    }
    startExam();
  }, [sessionId, navigate]);

  // Tab visibility checking (Lockdown simulation)
  useEffect(() => {
    const handleVisibilityChange = () => {
      if (document.hidden && !examComplete && attemptId) {
        setWarnings(w => w + 1);
        api.post(`/exam/${attemptId}/lockdown-event`, {
          attempt_id: attemptId,
          event_type: "TAB_SWITCH",
          timestamp: new Date().toISOString()
        }).catch(() => {});
        alert('Warning: You switched tabs. This activity has been logged.');
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => {
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [examComplete, attemptId]);

  // Timer
  useEffect(() => {
    let timerId: NodeJS.Timeout;
    if (timeLeft > 0 && !examComplete) {
      timerId = setTimeout(() => setTimeLeft(timeLeft - 1), 1000);
    } else if (timeLeft === 0 && !examComplete) {
      handleSubmitRef.current();
    }
    return () => {
      if (timerId) clearTimeout(timerId);
    };
  }, [timeLeft, examComplete]);

  const formatTime = (seconds: number) => {
    const m = Math.floor(seconds / 60).toString().padStart(2, '0');
    const s = (seconds % 60).toString().padStart(2, '0');
    return `${m}:${s}`;
  };

  const handleSubmit = async () => {
    if (!attemptId) return;
    try {
      const toastId = toast.loading("Submitting exam...");
      // Save Answer First
      const questionId = examData?.questions?.[0]?.id || "00000000-0000-0000-0000-000000000000";
      await api.post(`/exam/${attemptId}/answer`, {
        question_id: questionId,
        code_submission: code
      });
      // Submit Exam
      await api.post(`/exam/${attemptId}/submit`);
      toast.success("Exam submitted successfully", { id: toastId });
      setExamComplete(true);
    } catch {
      toast.error("Failed to submit exam");
    }
  };
  handleSubmitRef.current = handleSubmit;

  if (loading) {
    return (
      <div className="min-h-screen bg-[#07070e] flex items-center justify-center text-white flex-col gap-4">
        <Loader2 className="w-8 h-8 animate-spin text-indigo-500" />
        <p className="text-slate-400">Loading Secure Environment...</p>
      </div>
    );
  }

  if (examComplete) {
    return (
      <div className="min-h-screen bg-[#07070e] flex items-center justify-center text-white">
        <div className="text-center p-8 max-w-md w-full bg-white/5 border border-white/10 rounded-2xl">
          <div className="w-16 h-16 bg-green-500/20 text-green-400 rounded-full flex items-center justify-center mx-auto mb-6">
            <CheckCircle2 className="w-8 h-8" />
          </div>
          <h2 className="text-3xl font-bold mb-4">Exam Completed</h2>
          <p className="text-slate-400 mb-8">
            Your answers and proctoring session logs have been submitted successfully. Our AI and HR team will review your application.
          </p>
          <button
            onClick={() => navigate('/')}
            className="px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg font-medium transition-colors w-full"
          >
            Return to Home
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-[#07070e] text-white overflow-hidden">
      {/* Header */}
      <header className="h-16 border-b border-white/10 bg-white/5 flex items-center justify-between px-6 shrink-0">
        <div className="flex items-center gap-4">
          <span className="font-semibold">SYS AI Secure Assessment ({sessionId})</span>
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-red-500/10 text-red-400 text-sm font-medium">
            <div className="w-2 h-2 rounded-full bg-red-500 animate-pulse"></div>
            Proctoring Active
          </div>
        </div>

        <div className="flex items-center gap-6">
          {warnings > 0 && (
            <div className="flex items-center gap-2 text-amber-400 text-sm">
              <ShieldAlert className="w-4 h-4" />
              {warnings} Warning(s)
            </div>
          )}
          <div className={`flex items-center gap-2 font-mono text-lg ${timeLeft < 300 ? 'text-red-400' : 'text-slate-200'}`}>
            <Clock className="w-5 h-5" />
            {formatTime(timeLeft)}
          </div>
          <button
            onClick={handleSubmit}
            className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 rounded-lg text-sm font-medium transition-colors"
          >
            Submit Assessment
            <Send className="w-4 h-4" />
          </button>
        </div>
      </header>

      <div className="flex-1 flex overflow-hidden">
        {/* Left Column: Question */}
        <div className="w-1/3 border-r border-white/10 flex flex-col">
          <div className="p-6 flex-1 overflow-y-auto">
            <h2 className="text-xl font-bold mb-4">Question 1: Optimal Path</h2>
            <div className="prose prose-invert max-w-none">
              <p className="text-slate-300">
                You are given a 2D grid representing a maze. Write a function that finds the shortest path from the top-left corner (0,0) to the bottom-right corner (n-1, m-1).
              </p>
              <h3 className="text-lg font-semibold mt-6 mb-2">Constraints</h3>
              <ul className="list-disc list-inside text-slate-400 space-y-1">
                <li>1 &lt;= n, m &lt;= 100</li>
                <li>Grid contains 0 (open) and 1 (wall)</li>
              </ul>

              <div className="mt-8 p-4 rounded-lg bg-indigo-900/20 border border-indigo-500/20">
                <div className="flex items-start gap-3">
                  <AlertCircle className="w-5 h-5 text-indigo-400 shrink-0 mt-0.5" />
                  <p className="text-sm text-indigo-200">
                    Your code will be evaluated automatically on hidden test cases. Ensure optimal time complexity (O(N*M)).
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* Webcam PIP */}
          <div className="p-4 border-t border-white/10 bg-white/5">
            <p className="text-xs text-slate-400 mb-2 uppercase tracking-wider font-semibold">Live Identity Verification</p>
            <div className="rounded-lg overflow-hidden border-2 border-indigo-500/30 aspect-video relative">
              <Webcam
                ref={webcamRef}
                audio={false}
                className="w-full h-full object-cover transform scale-x-[-1]" // mirror
              />
              <div className="absolute inset-0 ring-1 ring-inset ring-white/10 rounded-lg pointer-events-none"></div>
            </div>
          </div>
        </div>

        {/* Right Column: Code Editor */}
        <div className="flex-1 flex flex-col">
          <div className="h-10 border-b border-white/10 bg-[#1e1e1e] flex items-center px-4 gap-4">
            <span className="text-sm font-medium text-slate-400">solution.py</span>
          </div>
          <div className="flex-1 relative">
            <Editor
              height="100%"
              defaultLanguage="python"
              theme="vs-dark"
              value={code}
              onChange={(value) => setCode(value || '')}
              options={{
                minimap: { enabled: false },
                fontSize: 15,
                lineHeight: 24,
                padding: { top: 16 },
                scrollBeyondLastLine: false,
              }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
