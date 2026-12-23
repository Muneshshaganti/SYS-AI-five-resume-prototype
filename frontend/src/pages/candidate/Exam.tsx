import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import { assessmentWebcamStream } from './DeviceCheck';
import Editor from '@monaco-editor/react';

type TestCase = {
  id?: number | string;
  input?: string;
  is_hidden?: boolean;
};

type Question = {
  id: number;
  section: string;
  question_text: string;
  question_type: string;
  difficulty: string;
  marks: number;
  options: string[];
  test_cases?: TestCase[];
};

type CodingAnswer = {
  source_code: string;
  language: string;
};

const TOKEN_KEY = 'sysai_assessment_token';
const LANGUAGES = ['python', 'bash', 'java', 'javascript', 'cpp'];
const MAX_TAB_SWITCHES = 3;

const eventId = () =>
  typeof crypto !== 'undefined' && crypto.randomUUID
    ? crypto.randomUUID()
    : Date.now().toString(36) + Math.random().toString(36).slice(2);

const getCodingSource = (answer: any): string => {
  if (typeof answer === 'string') return answer;
  if (answer && typeof answer === 'object') {
    return String(answer.source_code ?? '');
  }
  return '';
};

const getCodingLanguage = (answer: any): string => {
  if (
    answer &&
    typeof answer === 'object' &&
    typeof answer.language === 'string' &&
    LANGUAGES.includes(answer.language)
  ) {
    return answer.language;
  }
  return 'python';
};

const createCodingPayload = (
  source_code: string,
  language: string
): CodingAnswer => ({
  source_code,
  language: LANGUAGES.includes(language) ? language : 'python',
});

const normalizeAnswers = (
  questions: Question[],
  savedAnswers: Record<number, any>
): Record<number, any> => {
  const normalized: Record<number, any> = {};

  questions.forEach((question) => {
    const answer = savedAnswers?.[question.id];

    if (question.question_type === 'CODING') {
      normalized[question.id] = createCodingPayload(
        getCodingSource(answer),
        getCodingLanguage(answer)
      );
    } else {
      normalized[question.id] = answer ?? '';
    }
  });

  return normalized;
};

export default function Exam() {
  const navigate = useNavigate();

  const webcamVideoRef = useRef<HTMLVideoElement | null>(null);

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

  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState('');

  // Browser proctoring state
  const [tabSwitchCount, setTabSwitchCount] = useState(0);
  const [warningMessage, setWarningMessage] = useState('');
  const [finalWarning, setFinalWarning] = useState(false);
  const [assessmentFlagged, setAssessmentFlagged] = useState(false);
  const [internetDisconnected, setInternetDisconnected] = useState(false);

  const tokenRef = useRef('');
  const timers = useRef<Map<number, ReturnType<typeof setTimeout>>>(new Map());
  const fullscreenRef = useRef(false);
  const tabSwitchRef = useRef(0);
  const assessmentStartedRef = useRef(false);

  // Attach the webcam stream after the assessment loads.
  useEffect(() => {
    if (loading) return;

    const stream = assessmentWebcamStream;

    if (!stream) {
      setCameraActive(false);
      setCameraError(
        'Webcam stream is unavailable. Please check camera permission.'
      );
      return;
    }

    const video = webcamVideoRef.current;

    if (!video) return;

    video.srcObject = stream;

    const handleTrackEnded = () => {
      setCameraActive(false);
      setCameraError('Your webcam connection was interrupted.');
    };

    const videoTracks = stream.getVideoTracks();

    videoTracks.forEach((track) => {
      if (track.readyState === 'ended') {
        handleTrackEnded();
      } else {
        track.addEventListener('ended', handleTrackEnded);
      }
    });

    void video.play()
      .then(() => {
        setCameraActive(true);
        setCameraError('');
      })
      .catch(() => {
        setCameraActive(false);
        setCameraError('Unable to display the webcam preview.');
      });

    return () => {
      videoTracks.forEach((track) => {
        track.removeEventListener('ended', handleTrackEnded);
      });

      stream.getTracks().forEach((track) => track.stop());
      video.srcObject = null;
    };
  }, [loading]);

  // Save an answer using the assessment invitation token.
  const saveAnswer = useCallback(
    async (questionId: number, answer: any) => {
      if (!tokenRef.current) {
        throw new Error('Assessment invitation token is missing.');
      }

      await api.put(
        '/candidate-assessments/invitation/answers',
        {
          question_id: questionId,
          answer,
        },
        {
          headers: {
            'X-Assessment-Token': tokenRef.current,
          },
        }
      );
    },
    []
  );

  // Start assessment and load questions and saved answers.
  useEffect(() => {
    const pending = timers.current;
    const token = sessionStorage.getItem(TOKEN_KEY) || '';

    tokenRef.current = token;

    if (!token) {
      setError('Assessment token is missing. Reopen your invitation link.');
      setLoading(false);
      return;
    }

    api.post(
      '/candidate-assessments/invitation/start',
      null,
      {
        headers: {
          'X-Assessment-Token': token,
        },
      }
    )
      .then((start) => {
        setProctoringEnabled(Boolean(start.data?.proctoring_enabled));

        return api.get(
          '/candidate-assessments/invitation/questions',
          {
            headers: {
              'X-Assessment-Token': token,
            },
          }
        );
      })
      .then((response) => {
        const rows: Question[] = response.data?.questions || [];
        const savedAnswers = response.data?.answers || {};

        const normalizedAnswers = normalizeAnswers(rows, savedAnswers);

        setQuestions(rows);
        setAnswers(normalizedAnswers);
        setExpiresAt(response.data?.expires_at || '');

        const restoredLanguages: Record<number, string> = {};

        rows
          .filter((row) => row.question_type === 'CODING')
          .forEach((row) => {
            restoredLanguages[row.id] = getCodingLanguage(
              savedAnswers[row.id]
            );
          });

        setLanguages(restoredLanguages);

        assessmentStartedRef.current = true;
      })
      .catch((requestError: any) => {
        setError(
          requestError?.response?.data?.detail ||
          'Assessment could not be started.'
        );
      })
      .finally(() => setLoading(false));

    return () => pending.forEach((timer) => clearTimeout(timer));
  }, []);

  // Report browser events to the backend.
  const report = useCallback(
    (type: string) => {
      if (!proctoringEnabled || !tokenRef.current) return;

      void api.post(
        '/candidate-assessments/monitoring/events',
        {
          client_event_id: eventId(),
          event_type: type,
          occurred_at: new Date().toISOString(),
        },
        {
          headers: {
            'X-Assessment-Token': tokenRef.current,
          },
        }
      ).catch(() => undefined);
    },
    [proctoringEnabled]
  );

  // Display candidate warnings.
  const showWarning = useCallback((message: string) => {
    setWarningMessage(message);
  }, []);

  // Browser proctoring event listeners.
  useEffect(() => {
    if (!proctoringEnabled) return undefined;

    const handleVisibilityChange = () => {
      if (document.hidden) {
        report('TAB_HIDDEN');

        const count = tabSwitchRef.current + 1;
        tabSwitchRef.current = count;

        setTabSwitchCount(count);

        if (count < MAX_TAB_SWITCHES) {
          showWarning(
            `Warning ${count}/${MAX_TAB_SWITCHES}: You switched away from the assessment. Please stay on the assessment tab.`
          );
        } else {
          setFinalWarning(true);
          setAssessmentFlagged(true);

          showWarning(
            'Final warning: You have switched tabs 3 times. This assessment has been flagged for reviewer attention. Please remain on the assessment page.'
          );
        }
      } else {
        report('TAB_VISIBLE');
      }
    };

    const handleBlur = () => {
      report('WINDOW_BLUR');
      showWarning(
        'Warning: The assessment window lost focus. Please keep the assessment window active.'
      );
    };

    const handleFocus = () => {
      report('WINDOW_FOCUS');
      showWarning('');
    };

    const handleFullscreenChange = () => {
      if (document.fullscreenElement) {
        fullscreenRef.current = true;
      } else if (fullscreenRef.current) {
        fullscreenRef.current = false;
        report('FULLSCREEN_EXIT');

        showWarning(
          'Warning: You exited fullscreen mode. Please return to fullscreen if required by your assessment.'
        );
      }
    };

    const handleCopy = () => {
      report('COPY');

      showWarning(
        'Warning: Copying content during the assessment has been recorded.'
      );
    };

    const handlePaste = () => {
      report('PASTE');

      showWarning(
        'Warning: Pasting content during the assessment has been recorded.'
      );
    };

    const handleOffline = () => {
      report('OFFLINE');
      setInternetDisconnected(true);

      showWarning(
        'Internet connection lost. Your answers may not save until the connection is restored.'
      );
    };

    const handleOnline = () => {
      report('ONLINE');
      setInternetDisconnected(false);

      showWarning(
        'Internet connection restored. Please verify that your answers are saved.'
      );
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    document.addEventListener('fullscreenchange', handleFullscreenChange);
    document.addEventListener('copy', handleCopy);
    document.addEventListener('paste', handlePaste);

    window.addEventListener('blur', handleBlur);
    window.addEventListener('focus', handleFocus);
    window.addEventListener('offline', handleOffline);
    window.addEventListener('online', handleOnline);

    return () => {
      document.removeEventListener(
        'visibilitychange',
        handleVisibilityChange
      );
      document.removeEventListener(
        'fullscreenchange',
        handleFullscreenChange
      );
      document.removeEventListener('copy', handleCopy);
      document.removeEventListener('paste', handlePaste);

      window.removeEventListener('blur', handleBlur);
      window.removeEventListener('focus', handleFocus);
      window.removeEventListener('offline', handleOffline);
      window.removeEventListener('online', handleOnline);
    };
  }, [proctoringEnabled, report, showWarning]);

  // Autosave answers.
  const changeAnswer = (id: number, value: any) => {
    setAnswers((current) => ({
      ...current,
      [id]: value,
    }));

    const old = timers.current.get(id);

    if (old) clearTimeout(old);

    const timer = setTimeout(() => {
      void saveAnswer(id, value).catch((e: any) =>
        setError(
          e?.response?.data?.detail ||
          'An answer could not be saved. Check your connection.'
        )
      );

      timers.current.delete(id);
    }, 700);

    timers.current.set(id, timer);
  };

  // Change coding source and save it with the selected language.
  const changeCodingAnswer = (
    questionId: number,
    sourceCode: string,
    language: string
  ) => {
    const payload = createCodingPayload(sourceCode, language);
    changeAnswer(questionId, payload);
  };

  // Change coding language and persist it together with the code.
  const changeCodingLanguage = (questionId: number, language: string) => {
    setLanguages((current) => ({
      ...current,
      [questionId]: language,
    }));

    const sourceCode = getCodingSource(answers[questionId]);
    const payload = createCodingPayload(sourceCode, language);

    changeAnswer(questionId, payload);
  };

  // Remote code execution.
  const runCode = async (question: Question) => {
    const source = getCodingSource(answers[question.id]);
    const language = languages[question.id] || 'python';

    if (!source.trim()) {
      setRunErrors((current) => ({
        ...current,
        [question.id]: 'Enter code before running it.',
      }));
      return;
    }

    setRunningId(question.id);

    setRunErrors((current) => ({
      ...current,
      [question.id]: '',
    }));

    try {
      const codingPayload = createCodingPayload(source, language);

      // Save structured code answer before executing.
      await saveAnswer(question.id, codingPayload);

      const response = await api.post(
        '/candidate-assessments/invitation/execute',
        {
          question_id: question.id,
          language,
          source_code: source,
          stdin: stdin[question.id] || '',
        },
        {
          headers: {
            'X-Assessment-Token': tokenRef.current,
          },
        }
      );

      setResults((current) => ({
        ...current,
        [question.id]: response.data,
      }));
    } catch (e: any) {
      setResults((current) => ({
        ...current,
        [question.id]: null,
      }));

      setRunErrors((current) => ({
        ...current,
        [question.id]:
          e?.response?.data?.detail ||
          'Remote code runner is unavailable.',
      }));
    } finally {
      setRunningId(null);
    }
  };

  // Submit assessment.
  const submit = async () => {
    if (
      !window.confirm(
        'Submit the assessment now? You cannot change your answers after submission.'
      )
    ) {
      return;
    }

    setSubmitting(true);
    setError('');

    try {
      timers.current.forEach(clearTimeout);
      timers.current.clear();

      setSaving(true);

      // Ensure coding answers are submitted as { source_code, language }.
      const finalAnswers = questions.reduce<Record<number, any>>(
        (accumulator, question) => {
          const answer = answers[question.id];

          if (question.question_type === 'CODING') {
            accumulator[question.id] = createCodingPayload(
              getCodingSource(answer),
              languages[question.id] || getCodingLanguage(answer)
            );
          } else {
            accumulator[question.id] = answer ?? '';
          }

          return accumulator;
        },
        {}
      );

      await Promise.all(
        Object.entries(finalAnswers).map(([id, answer]) =>
          saveAnswer(Number(id), answer)
        )
      );

      setSaving(false);

      await api.post(
        '/candidate-assessments/invitation/submit',
        null,
        {
          headers: {
            'X-Assessment-Token': tokenRef.current,
          },
        }
      );

      sessionStorage.setItem('sysai_assessment_submitted', 'true');

      navigate('/candidate-view/submitted?type=assessment');
    } catch (e: any) {
      setError(
        e?.response?.data?.detail ||
        'Assessment submission failed. Previously saved answers remain on the server.'
      );
    } finally {
      setSaving(false);
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="cand-shell">
        <div className="cand-card">
          Opening your assessment…
        </div>
      </div>
    );
  }

  return (
    <div className="cand-shell">
      <div
        className="cand-card"
        style={{ maxWidth: '900px' }}
      >
        <h2 style={{ fontSize: '22px', marginBottom: '8px' }}>
          Assessment workspace
        </h2>

        {expiresAt && (
          <p className="text-xs text-slate mb-12">
            Attempt expires: {new Date(expiresAt).toLocaleString('en-IN')}
          </p>
        )}

        {/* Browser proctoring status */}
        {proctoringEnabled && (
          <section className="card card-pad mb-16">
            <div className="flex justify-between items-center gap-8 flex-wrap">
              <b>Browser proctoring active</b>

              <span className="text-xs text-slate">
                Tab switches: {tabSwitchCount}/{MAX_TAB_SWITCHES}
              </span>
            </div>

            {assessmentFlagged && (
              <div className="alert alert-amber mt-8" role="alert">
                This assessment has been flagged for reviewer attention due to
                repeated tab switching.
              </div>
            )}

            {internetDisconnected && (
              <div className="alert alert-amber mt-8" role="alert">
                Internet connection is currently unavailable.
              </div>
            )}

            <p className="text-xs text-slate mt-8">
              Browser activity events are recorded for reviewer assessment.
              These events are indicators and are not proof of misconduct.
            </p>
          </section>
        )}

        {/* Candidate warning */}
        {warningMessage && (
          <div
            className="alert alert-amber mb-16"
            role="alert"
            aria-live="assertive"
          >
            {warningMessage}
          </div>
        )}

        {/* Webcam preview */}
        {assessmentWebcamStream && (
          <section
            className="card card-pad"
            style={{ position: 'fixed', top: '120px', right: '20px', width: '220px', maxWidth: 'calc(100vw - 24px)', zIndex: 1000, boxShadow: '0 8px 24px rgba(0, 0, 0, 0.18)' }}
          >
            <div className="flex justify-between items-center gap-8 mb-8 flex-wrap">
              <b>Live webcam</b>

              <span className="text-xs text-slate">
                {cameraActive ? 'Camera active' : 'Camera unavailable'}
              </span>
            </div>

            <video
              ref={webcamVideoRef}
              autoPlay
              muted
              playsInline
              style={{
                width: '100%',
                height: '150px',
                objectFit: 'cover',
                borderRadius: '10px',
                background: '#111',
              }}
            />

            {cameraError && (
              <div className="alert alert-amber mt-8" role="status">
                {cameraError}
              </div>
            )}

          </section>
        )}

        {error && (
          <div className="alert alert-amber mb-16" role="alert">
            {error}
          </div>
        )}

        {questions.map((question, index) => (
          <div className="card card-pad mb-16" key={question.id}>
            <div className="flex justify-between flex-wrap gap-8 mb-8">
              <b>
                Question {index + 1} · {question.section}
              </b>

              <span className="text-xs text-slate">
                {question.question_type} · {question.marks} marks
              </span>
            </div>

            <p className="mb-12">{question.question_text}</p>

            {question.question_type === 'MCQ' ? (
              <div className="flex flex-col gap-8">
                {(question.options || []).map((option) => (
                  <label
                    key={option}
                    className="flex items-start gap-8"
                  >
                    <input
                      type="radio"
                      name={'question-' + question.id}
                      checked={answers[question.id] === option}
                      onChange={() =>
                        changeAnswer(question.id, option)
                      }
                    />
                    {option}
                  </label>
                ))}
              </div>
            ) : (
              <div className="field">
                {/* Monaco editor for coding questions */}
                {question.question_type === 'CODING' ? (
                  <>
                    {/* Show only visible test case inputs.
                        Never display expected output or hidden test cases. */}
                    {question.test_cases &&
                      question.test_cases.filter(
                        (testCase) => !testCase.is_hidden
                      ).length > 0 && (
                        <section className="card card-pad mb-12">
                          <b>Sample test cases</b>

                          {question.test_cases
                            .filter((testCase) => !testCase.is_hidden)
                            .map((testCase, testIndex) => (
                              <div
                                key={testCase.id ?? testIndex}
                                className="mt-8"
                              >
                                <div className="text-xs text-slate">
                                  Test case {testIndex + 1} · Input
                                </div>

                                <pre className="text-xs whitespace-pre-wrap">
                                  {testCase.input || '(no input)'}
                                </pre>
                              </div>
                            ))}
                        </section>
                      )}

                    <div
                      style={{
                        border: '1px solid #334155',
                        borderRadius: '8px',
                        overflow: 'hidden',
                      }}
                    >
                      <Editor
                        height="350px"
                        language={languages[question.id] || 'python'}
                        theme="vs-dark"
                        value={getCodingSource(answers[question.id])}
                        onChange={(value) =>
                          changeCodingAnswer(
                            question.id,
                            value ?? '',
                            languages[question.id] || 'python'
                          )
                        }
                        options={{
                          fontSize: 14,
                          minimap: { enabled: false },
                          lineNumbers: 'on',
                          automaticLayout: true,
                          tabSize: 4,
                          scrollBeyondLastLine: false,
                          wordWrap: 'on',
                          padding: { top: 12 },
                        }}
                      />
                    </div>
                  </>
                ) : (
                  <textarea
                    rows={5}
                    value={answers[question.id] ?? ''}
                    onChange={(event) =>
                      changeAnswer(question.id, event.target.value)
                    }
                    placeholder="Enter your answer…"
                  />
                )}

                <span className="text-xs text-slate">
                  Autosave runs shortly after you stop typing.
                </span>

                {question.question_type === 'CODING' && (
                  <div className="mt-12">
                    <div className="flex gap-8 flex-wrap items-center">
                      <label htmlFor={'lang-' + question.id}>
                        Language
                      </label>

                      <select
                        id={'lang-' + question.id}
                        value={languages[question.id] || 'python'}
                        onChange={(event) =>
                          changeCodingLanguage(
                            question.id,
                            event.target.value
                          )
                        }
                      >
                        {LANGUAGES.map((language) => (
                          <option key={language} value={language}>
                            {language}
                          </option>
                        ))}
                      </select>

                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        disabled={runningId === question.id}
                        onClick={() => void runCode(question)}
                      >
                        {runningId === question.id
                          ? 'Running remotely…'
                          : 'Run code'}
                      </button>
                    </div>

                    <div className="field mt-8">
                      <label htmlFor={'stdin-' + question.id}>
                        Standard input (optional)
                      </label>

                      <textarea
                        id={'stdin-' + question.id}
                        rows={2}
                        value={stdin[question.id] || ''}
                        onChange={(event) =>
                          setStdin((current) => ({
                            ...current,
                            [question.id]: event.target.value,
                          }))
                        }
                      />
                    </div>

                    {runErrors[question.id] && (
                      <div className="alert alert-amber mt-8" role="alert">
                        {runErrors[question.id]}
                      </div>
                    )}

                    {results[question.id] && (
                      <div className="card card-pad mt-8">
                        <b>Runner: {results[question.id].status}</b>

                        <div className="text-xs text-slate mt-8">
                          Run output (not final grade)
                        </div>

                        <pre className="text-xs whitespace-pre-wrap">
                          {results[question.id].stdout || '(no standard output)'}
                        </pre>

                        <div className="text-xs text-slate mt-8">
                          Final coding marks are determined during assessment
                          submission by the backend grader, if configured.
                        </div>

                        {(results[question.id].stderr ||
                          results[question.id].compile_output ||
                          results[question.id].message) && (
                          <pre className="text-xs whitespace-pre-wrap">
                            {[
                              results[question.id].compile_output,
                              results[question.id].stderr,
                              results[question.id].message,
                            ]
                              .filter(Boolean)
                              .join('\n')}
                          </pre>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        ))}

        {questions.length === 0 && (
          <p className="text-sm text-slate">
            No active questions are available. Contact the recruitment team.
          </p>
        )}

        <div className="flex items-center justify-between gap-8 flex-wrap">
          <span className="text-xs text-slate">
            {Object.keys(answers).length} answer(s) saved or queued
            {saving ? ' · saving' : ''}
          </span>

          <button
            className="btn btn-primary"
            disabled={submitting || saving || questions.length === 0}
            onClick={() => void submit()}
          >
            {submitting ? 'Submitting…' : 'Submit assessment'}
          </button>
        </div>
      </div>
    </div>
  );
}