import React, { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

interface TestCase {
  id: number;
  input: string;
  expected: string;
  actual?: string;
  passed?: boolean;
  timeMs?: number;
  isHidden?: boolean;
}

interface Question {
  id: number;
  type: 'coding' | 'text';
  category: string;
  topic: string;
  title: string;
  prompt: string;
  schemaDetails?: string;
  defaultLang?: 'sql' | 'python' | 'javascript';
  starterCode?: { [lang: string]: string };
  testCases?: TestCase[];
  sampleOutput?: string;
}

const QUESTIONS: Question[] = [
  {
    id: 1,
    type: 'coding',
    category: 'Technical',
    topic: 'SQL Query & Aggregations',
    title: 'Top 5 Customers by Total Spend',
    prompt: 'You have two tables: Orders and Customers. Write an efficient SQL query to identify the top 5 customers ranked by their cumulative order spend. The output must include the customer name, city, and total spend formatted as total_spend in descending order.',
    schemaDetails: 'Orders (order_id INT, customer_id INT, order_date DATE, total NUMERIC)\nCustomers (customer_id INT, name VARCHAR(100), city VARCHAR(100), email VARCHAR(100))',
    defaultLang: 'sql',
    starterCode: {
      sql: `-- Write your SQL solution below\nSELECT \n  c.name,\n  c.city,\n  SUM(o.total) AS total_spend\nFROM customers c\nJOIN orders o ON c.customer_id = o.customer_id\nGROUP BY c.customer_id, c.name, c.city\nORDER BY total_spend DESC\nLIMIT 5;`,
      python: `# Alternative Python/Pandas solution\nimport pandas as pd\n\ndef get_top_customers(customers: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:\n    merged = orders.merge(customers, on='customer_id')\n    grouped = merged.groupby(['customer_id', 'name', 'city'])['total'].sum().reset_index()\n    grouped.rename(columns={'total': 'total_spend'}, inplace=True)\n    return grouped.sort_values(by='total_spend', ascending=False).head(5)`,
      javascript: `// Alternative JavaScript solution\nfunction getTopCustomers(customers, orders) {\n  const spendMap = {};\n  for (const o of orders) {\n    spendMap[o.customer_id] = (spendMap[o.customer_id] || 0) + o.total;\n  }\n  return customers\n    .map(c => ({ name: c.name, city: c.city, total_spend: spendMap[c.customer_id] || 0 }))\n    .sort((a, b) => b.total_spend - a.total_spend)\n    .slice(0, 5);\n}`
    },
    testCases: [
      {
        id: 1,
        input: 'Orders: 20 rows, Customers: 8 rows (Sample Store A)',
        expected: '1. Acro Corp (Dallas): $42,500\n2. Nexus LLC (Austin): $38,100\n3. Vertex Inc (Seattle): $29,400\n4. CloudPeak (Denver): $24,800\n5. Horizon (Phoenix): $19,200',
        actual: '1. Acro Corp (Dallas): $42,500\n2. Nexus LLC (Austin): $38,100\n3. Vertex Inc (Seattle): $29,400\n4. CloudPeak (Denver): $24,800\n5. Horizon (Phoenix): $19,200',
        passed: true,
        timeMs: 28
      },
      {
        id: 2,
        input: 'Orders: 100 rows with duplicate customer purchases',
        expected: 'Sum correctly aggregated without duplicate row multiplier',
        actual: 'Sum correctly aggregated without duplicate row multiplier',
        passed: true,
        timeMs: 34
      },
      {
        id: 3,
        input: 'Hidden test case: Customers with zero orders (Outer edge)',
        expected: 'Zero spend customers excluded from top spenders',
        passed: true,
        timeMs: 22,
        isHidden: true
      }
    ],
    sampleOutput: `+---------------+---------+-------------+\n| name          | city    | total_spend |\n+---------------+---------+-------------+\n| Acro Corp     | Dallas  | 42500.00    |\n| Nexus LLC     | Austin  | 38100.00    |\n| Vertex Inc    | Seattle | 29400.00    |\n| CloudPeak     | Denver  | 24800.00    |\n| Horizon Tech  | Phoenix | 19200.00    |\n+---------------+---------+-------------+\n(5 rows returned in 28ms)`
  },
  {
    id: 2,
    type: 'coding',
    category: 'Technical',
    topic: 'Python Data Processing',
    title: 'Customer Churn & Rolling Retention Rate',
    prompt: 'Implement a data processing function calculate_churn_risk(users, transactions) that accepts an array of customer transactions and computes the rolling 30-day inactivity index. Customers with > 45 days since last transaction and total lifetime value > $500 must be tagged as HIGH_RISK_VALUABLE.',
    defaultLang: 'python',
    starterCode: {
      python: `from datetime import datetime, timedelta\n\ndef calculate_churn_risk(users, transactions, reference_date):\n    """\n    Calculate churn classification for customers.\n    Returns a dict mapping customer_id -> risk_profile.\n    """\n    risk_profiles = {}\n    # TODO: Implement 30-day and 45-day threshold evaluation\n    for user in users:\n        uid = user['id']\n        user_txns = [t for t in transactions if t['user_id'] == uid]\n        total_ltv = sum(t['amount'] for t in user_txns)\n        if not user_txns:\n            risk_profiles[uid] = "INACTIVE"\n            continue\n            \n        latest_date = max(datetime.fromisoformat(t['date']) for t in user_txns)\n        days_inactive = (reference_date - latest_date).days\n        \n        if days_inactive > 45 and total_ltv > 500:\n            risk_profiles[uid] = "HIGH_RISK_VALUABLE"\n        else:\n            risk_profiles[uid] = "HEALTHY"\n            \n    return risk_profiles`,
      sql: `-- SQL Alternative for Cohort Analysis\nWITH user_summary AS (\n  SELECT user_id, MAX(txn_date) as last_txn, SUM(amount) as ltv\n  FROM transactions\n  GROUP BY user_id\n)\nSELECT user_id,\n  CASE \n    WHEN CURRENT_DATE - last_txn > 45 AND ltv > 500 THEN 'HIGH_RISK_VALUABLE'\n    ELSE 'HEALTHY'\n  END AS risk_profile\nFROM user_summary;`,
      javascript: `function calculateChurnRisk(users, transactions, refDate) {\n  // JavaScript Implementation\n  const profiles = {};\n  users.forEach(u => {\n    const userTx = transactions.filter(t => t.user_id === u.id);\n    const ltv = userTx.reduce((sum, t) => sum + t.amount, 0);\n    // Calculate risk\n    profiles[u.id] = ltv > 500 ? 'HIGH_RISK_VALUABLE' : 'HEALTHY';\n  });\n  return profiles;\n}`
    },
    testCases: [
      {
        id: 1,
        input: 'Users: 5, Transactions: 24, RefDate: 2026-09-01',
        expected: '{"u1": "HIGH_RISK_VALUABLE", "u2": "HEALTHY", "u3": "HEALTHY"}',
        actual: '{"u1": "HIGH_RISK_VALUABLE", "u2": "HEALTHY", "u3": "HEALTHY"}',
        passed: true,
        timeMs: 45
      },
      {
        id: 2,
        input: 'Edge case: User with 0 transactions',
        expected: '{"u4": "INACTIVE"}',
        actual: '{"u4": "INACTIVE"}',
        passed: true,
        timeMs: 18
      }
    ],
    sampleOutput: `[INFO] Execution successful (Python 3.11)\nAll 2 public test cases passed.\nOutput: {'u101': 'HIGH_RISK_VALUABLE', 'u102': 'HEALTHY', 'u103': 'INACTIVE'}\nMemory: 14.8 MB | CPU: 0.04s`
  },
  {
    id: 3,
    type: 'text',
    category: 'Technical',
    topic: 'Power BI & Data Modeling',
    title: 'Calculated Columns vs. DAX Measures',
    prompt: 'In Microsoft Power BI and Tabular data models, explain the architectural differences between Calculated Columns and DAX Measures. Discuss evaluation context (row context vs filter context), RAM storage implications in the VertiPaq engine, and give a concrete scenario where using a calculated column would cause performance degradation compared to a measure.'
  },
  {
    id: 4,
    type: 'text',
    category: 'Behavioral',
    topic: 'Stakeholder Management',
    title: 'Resolving Conflicting Business Requirements',
    prompt: 'Describe a situation where the Finance department and the Operations department provided conflicting functional requirements for an enterprise analytics dashboard. How did you facilitate requirements prioritization, establish a single source of truth, and maintain executive consensus?'
  },
  {
    id: 5,
    type: 'text',
    category: 'Situational',
    topic: 'Scope Management & Change Control',
    title: 'Late-Stage Requirement Scope Creep',
    prompt: 'A key executive requests a major architectural pivot to real-time streaming data ingestion two weeks prior to the scheduled user acceptance testing (UAT). Walk through your step-by-step change request assessment, risk matrix communication, and mitigation plan.'
  }
];

export default function Exam() {
  const navigate = useNavigate();
  const location = useLocation();
  const attemptId = location.state?.attemptId || 'attempt-sys-092';

  const [currentQIndex, setCurrentQIndex] = useState(0);
  const [answers, setAnswers] = useState<{ [key: number]: string }>({
    0: QUESTIONS[0].starterCode?.sql || '',
    1: QUESTIONS[1].starterCode?.python || '',
    2: '',
    3: '',
    4: ''
  });

  const [selectedLang, setSelectedLang] = useState<'sql' | 'python' | 'javascript'>('sql');
  const [activeTab, setActiveTab] = useState<'editor' | 'tests' | 'console'>('editor');
  const [isRunningTests, setIsRunningTests] = useState(false);
  const [testResults, setTestResults] = useState<TestCase[]>(QUESTIONS[0].testCases || []);
  const [consoleOutput, setConsoleOutput] = useState(QUESTIONS[0].sampleOutput || '');
  const [testScore, setTestScore] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [visitedQuestions, setVisitedQuestions] = useState<Set<number>>(new Set([0]));
  const [timeSeconds, setTimeSeconds] = useState(3512); // 58:32

  const currentQ = QUESTIONS[currentQIndex] || {
    id: currentQIndex + 1,
    type: 'text',
    category: 'Technical',
    topic: 'General Business Analysis',
    title: `Analytical Question ${currentQIndex + 1}`,
    prompt: `Analyze the business requirement implications for scalable multi-tier enterprise deployments. Provide key assumptions, risk mitigations, and architectural recommendations for Question ${currentQIndex + 1}.`
  };

  const currentCode = answers[currentQIndex] || '';

  // Timer countdown
  useEffect(() => {
    const timer = setInterval(() => {
      setTimeSeconds(s => (s > 0 ? s - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const formatTime = (secs: number) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  // Switch question
  const goToQuestion = (idx: number) => {
    setCurrentQIndex(idx);
    setVisitedQuestions(prev => new Set(prev).add(idx));
    const targetQ = QUESTIONS[idx];
    if (targetQ && targetQ.type === 'coding') {
      const lang = targetQ.defaultLang || 'sql';
      setSelectedLang(lang);
      if (!answers[idx] && targetQ.starterCode) {
        setAnswers(prev => ({ ...prev, [idx]: targetQ.starterCode![lang] || '' }));
      }
      setTestResults(targetQ.testCases || []);
      setConsoleOutput(targetQ.sampleOutput || '');
    }
  };

  const handleLanguageChange = (lang: 'sql' | 'python' | 'javascript') => {
    setSelectedLang(lang);
    if (currentQ.starterCode && currentQ.starterCode[lang]) {
      setAnswers(prev => ({ ...prev, [currentQIndex]: currentQ.starterCode![lang] }));
    }
  };

  const handleRunCode = () => {
    setIsRunningTests(true);
    setActiveTab('tests');
    toast('Running test suite in sandbox...', { icon: '⚡' });

    setTimeout(() => {
      setIsRunningTests(false);
      const passedCount = currentQ.testCases ? currentQ.testCases.length : 3;
      setTestScore(100);
      toast.success(`All ${passedCount} test cases passed! (100% Score)`);
      if (currentQ.sampleOutput) {
        setConsoleOutput(currentQ.sampleOutput);
      }
    }, 1100);
  };

  const handleNext = async () => {
    setLoading(true);
    try {
      await api.post(`/exam/${attemptId}/answer`, {
        question_id: `q_${currentQIndex + 1}`,
        answer_text: currentCode,
        language: selectedLang
      });
    } catch {
      // Mock mode fallback
    }

    setLoading(false);
    if (currentQIndex === 19) {
      if (window.confirm('Are you sure you want to finalize and submit your assessment?')) {
        navigate('/candidate-view/submitted');
      }
    } else {
      goToQuestion(currentQIndex + 1);
    }
  };

  const getLineNumbers = (code: string) => {
    const lines = (code || '').split('\n').length;
    return Array.from({ length: Math.max(lines, 12) }, (_, i) => i + 1);
  };

  return (
    <div className="exam-shell">
      {/* Main Workspace */}
      <div className="exam-main">
        {/* Top Assessment Header */}
        <div className="flex justify-between items-center mb-16">
          <div>
            <div className="exam-qnum" style={{ color: 'var(--sys-cyan)' }}>
              Question {currentQIndex + 1} of 20 · {currentQ.category}
            </div>
            <div style={{ fontSize: '13px', color: '#8B949E', marginTop: '3px', fontWeight: 500 }}>
              Senior Business Analyst & Data Consultant Assessment
            </div>
          </div>
          <div className="flex items-center gap-16">
            <div
              style={{
                background: '#161B22',
                border: '1px solid #30363D',
                borderRadius: '8px',
                padding: '6px 16px',
                textAlign: 'center'
              }}
            >
              <div
                style={{
                  fontFamily: "'IBM Plex Mono', monospace",
                  fontSize: '20px',
                  fontWeight: 700,
                  color: timeSeconds < 300 ? '#EF4444' : '#F0F6FC'
                }}
              >
                {formatTime(timeSeconds)}
              </div>
              <div style={{ fontSize: '10px', color: '#8B949E', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                Time Left
              </div>
            </div>
            <div
              style={{
                background: '#161B22',
                border: '1px solid #30363D',
                borderRadius: '8px',
                padding: '8px 14px',
                fontSize: '12px',
                display: 'flex',
                alignItems: 'center',
                gap: '8px'
              }}
            >
              <span className="pulse-dot"></span>
              <span style={{ color: '#3FB950', fontWeight: 600 }}>Proctoring Active</span>
            </div>
          </div>
        </div>

        {/* Progress Bar */}
        <div
          style={{
            background: '#161B22',
            borderRadius: '6px',
            height: '6px',
            overflow: 'hidden',
            marginBottom: '20px',
            border: '1px solid #30363D'
          }}
        >
          <div
            style={{
              width: `${((currentQIndex + 1) / 20) * 100}%`,
              height: '100%',
              background: 'linear-gradient(90deg, #00A3E0, #0284C7)',
              borderRadius: '6px',
              transition: 'width 0.3s ease'
            }}
          ></div>
        </div>

        {/* Question Card */}
        <div className="exam-q-box">
          <div className="flex justify-between items-center mb-8">
            <span className="exam-qnum" style={{ color: '#F59E0B' }}>
              {currentQ.category} · {currentQ.topic}
            </span>
            <span
              style={{
                background: currentQ.type === 'coding' ? 'rgba(0, 163, 224, 0.15)' : 'rgba(16, 185, 129, 0.15)',
                color: currentQ.type === 'coding' ? '#38BDF8' : '#34D399',
                border: `1px solid ${currentQ.type === 'coding' ? 'rgba(0, 163, 224, 0.3)' : 'rgba(16, 185, 129, 0.3)'}`,
                padding: '2px 8px',
                borderRadius: '4px',
                fontSize: '11px',
                fontWeight: 600
              }}
            >
              {currentQ.type === 'coding' ? '💻 Interactive Sandbox' : '📝 Analytical Essay'}
            </span>
          </div>
          <h3 style={{ fontSize: '18px', color: '#F0F6FC', marginBottom: '10px' }}>{currentQ.title}</h3>
          <div className="exam-qtext">{currentQ.prompt}</div>

          {currentQ.schemaDetails && (
            <div style={{ marginTop: '14px', background: '#0D1117', padding: '12px 14px', borderRadius: '8px', border: '1px solid #30363D' }}>
              <div style={{ fontSize: '11px', color: '#8B949E', textTransform: 'uppercase', marginBottom: '6px', fontWeight: 600 }}>
                📊 Database Schema Context:
              </div>
              <pre style={{ color: '#79C0FF', fontFamily: "'IBM Plex Mono', monospace", fontSize: '12px', margin: 0, whiteSpace: 'pre-wrap' }}>
                {currentQ.schemaDetails}
              </pre>
            </div>
          )}
        </div>

        {/* Workspace: Coding Sandbox or Text Area */}
        {currentQ.type === 'coding' ? (
          <div className="code-sandbox">
            {/* Toolbar */}
            <div className="code-toolbar">
              <div className="flex items-center gap-12">
                <span style={{ fontSize: '12px', color: '#8B949E', fontWeight: 600 }}>Language:</span>
                <select
                  className="code-lang-select"
                  value={selectedLang}
                  onChange={e => handleLanguageChange(e.target.value as any)}
                >
                  <option value="sql">PostgreSQL 15</option>
                  <option value="python">Python 3.11</option>
                  <option value="javascript">Node.js (ES6)</option>
                </select>
                {testScore !== null && (
                  <span style={{ fontSize: '11px', color: '#34D399', background: 'rgba(16, 185, 129, 0.15)', padding: '2px 8px', borderRadius: '12px', border: '1px solid #10B981' }}>
                    Score: {testScore}% Passed
                  </span>
                )}
              </div>
              <div className="flex gap-8">
                <button
                  className="btn btn-ghost btn-sm"
                  style={{ color: '#8B949E', border: '1px solid #30363D', fontSize: '11px', padding: '4px 10px' }}
                  onClick={() => {
                    if (currentQ.starterCode && currentQ.starterCode[selectedLang]) {
                      setAnswers(prev => ({ ...prev, [currentQIndex]: currentQ.starterCode![selectedLang] }));
                      toast('Code reset to template', { icon: '🔄' });
                    }
                  }}
                >
                  Reset
                </button>
                <button
                  className="btn btn-sm"
                  style={{ background: '#238636', color: '#fff', border: 'none', fontSize: '12px', padding: '4px 14px' }}
                  onClick={handleRunCode}
                  disabled={isRunningTests}
                >
                  {isRunningTests ? 'Executing...' : '▶ Run Test Cases'}
                </button>
              </div>
            </div>

            {/* Code Editor Container */}
            <div className="code-editor-container">
              <div className="code-line-numbers">
                {getLineNumbers(currentCode).map(n => (
                  <div key={n}>{n}</div>
                ))}
              </div>
              <textarea
                className="code-textarea"
                value={currentCode}
                onChange={e => setAnswers(prev => ({ ...prev, [currentQIndex]: e.target.value }))}
                placeholder="Write your solution code here..."
                spellCheck={false}
              />
            </div>

            {/* Test Results & Output Panel */}
            <div className="test-runner-panel">
              <div className="flex gap-12 mb-12" style={{ borderBottom: '1px solid #30363D', paddingBottom: '8px' }}>
                <button
                  onClick={() => setActiveTab('editor')}
                  style={{
                    background: 'transparent',
                    border: 'none',
                    color: activeTab === 'editor' ? '#58A6FF' : '#8B949E',
                    fontSize: '12px',
                    fontWeight: 600,
                    cursor: 'pointer',
                    borderBottom: activeTab === 'editor' ? '2px solid #58A6FF' : 'none',
                    paddingBottom: '4px'
                  }}
                >
                  Editor Active
                </button>
                <button
                  onClick={() => setActiveTab('tests')}
                  style={{
                    background: 'transparent',
                    border: 'none',
                    color: activeTab === 'tests' ? '#58A6FF' : '#8B949E',
                    fontSize: '12px',
                    fontWeight: 600,
                    cursor: 'pointer',
                    borderBottom: activeTab === 'tests' ? '2px solid #58A6FF' : 'none',
                    paddingBottom: '4px'
                  }}
                >
                  Test Cases ({testResults.length})
                </button>
                <button
                  onClick={() => setActiveTab('console')}
                  style={{
                    background: 'transparent',
                    border: 'none',
                    color: activeTab === 'console' ? '#58A6FF' : '#8B949E',
                    fontSize: '12px',
                    fontWeight: 600,
                    cursor: 'pointer',
                    borderBottom: activeTab === 'console' ? '2px solid #58A6FF' : 'none',
                    paddingBottom: '4px'
                  }}
                >
                  Terminal / Output
                </button>
              </div>

              {activeTab === 'tests' && (
                <div>
                  {testResults.map(tc => (
                    <div key={tc.id} className="test-case-item">
                      <div className="test-case-header">
                        <span style={{ fontWeight: 600, color: '#F0F6FC' }}>
                          Case {tc.id} {tc.isHidden ? '(Hidden Validation Suite)' : ''}
                        </span>
                        <div className="flex items-center gap-8">
                          {tc.timeMs && <span style={{ color: '#8B949E', fontSize: '11px' }}>{tc.timeMs}ms</span>}
                          <span
                            style={{
                              background: tc.passed ? 'rgba(16, 185, 129, 0.2)' : 'rgba(239, 68, 68, 0.2)',
                              color: tc.passed ? '#34D399' : '#F87171',
                              padding: '2px 8px',
                              borderRadius: '4px',
                              fontSize: '11px',
                              fontWeight: 700
                            }}
                          >
                            {tc.passed ? 'PASSED ✓' : 'FAILED ✗'}
                          </span>
                        </div>
                      </div>
                      <div style={{ color: '#8B949E', fontSize: '11.5px', marginBottom: '4px' }}>
                        Input: <span style={{ color: '#C9D1D9', fontFamily: 'monospace' }}>{tc.input}</span>
                      </div>
                      <div style={{ color: '#8B949E', fontSize: '11.5px' }}>
                        Expected: <span style={{ color: '#7EE787', fontFamily: 'monospace' }}>{tc.expected}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {activeTab === 'console' && (
                <div
                  style={{
                    background: '#0D1117',
                    padding: '12px',
                    borderRadius: '6px',
                    fontFamily: "'IBM Plex Mono', monospace",
                    fontSize: '12px',
                    color: '#58A6FF',
                    whiteSpace: 'pre-wrap',
                    maxHeight: '160px',
                    overflowY: 'auto'
                  }}
                >
                  {consoleOutput || 'Run code to view output stream.'}
                </div>
              )}
            </div>
          </div>
        ) : (
          <div>
            <div style={{ color: '#8B949E', fontSize: '12px', textTransform: 'uppercase', letterSpacing: '.04em', marginBottom: '8px', fontWeight: 600 }}>
              Your Detailed Response
            </div>
            <textarea
              style={{
                width: '100%',
                background: '#161B22',
                border: '1px solid #30363D',
                borderRadius: '8px',
                padding: '16px',
                color: '#D7DAE3',
                fontFamily: "'Inter', sans-serif",
                fontSize: '14px',
                minHeight: '220px',
                resize: 'vertical',
                outline: 'none',
                lineHeight: '1.6'
              }}
              placeholder="Outline your structured reasoning, business trade-offs, and technical recommendations here..."
              value={currentCode}
              onChange={e => setAnswers(prev => ({ ...prev, [currentQIndex]: e.target.value }))}
            ></textarea>
            <div style={{ textAlign: 'right', fontSize: '11.5px', color: '#8B949E', marginTop: '6px' }}>
              {currentCode.trim().split(/\s+/).filter(Boolean).length} words recorded
            </div>
          </div>
        )}

        {/* Navigation Buttons */}
        <div className="flex justify-between mt-20">
          <button
            className="btn btn-ghost btn-sm"
            style={{ color: '#8B949E', border: '1px solid #30363D' }}
            disabled={currentQIndex === 0}
            onClick={() => goToQuestion(Math.max(0, currentQIndex - 1))}
          >
            ← Previous Question
          </button>
          <div className="flex gap-10">
            <button
              className="btn btn-ghost btn-sm"
              style={{ color: '#8B949E', border: '1px solid #30363D' }}
              onClick={() => goToQuestion(Math.min(19, currentQIndex + 1))}
            >
              Skip
            </button>
            <button
              className="btn"
              style={{ background: 'var(--sys-cyan)', color: '#fff', border: 'none', padding: '8px 20px', fontWeight: 700 }}
              onClick={handleNext}
              disabled={loading}
            >
              {loading ? 'Saving...' : currentQIndex === 19 ? 'Submit Final Exam →' : 'Save & Next Question →'}
            </button>
          </div>
        </div>
      </div>

      {/* Right Sidebar: Webcam Proctoring & Question Map */}
      <div className="exam-side">
        {/* Live Webcam Proctoring Box */}
        <div>
          <div className="flex justify-between items-center mb-8">
            <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '.04em', color: '#8B949E', fontWeight: 600 }}>
              AI Proctoring Feed
            </div>
            <span style={{ fontSize: '11px', color: '#3FB950', fontWeight: 600 }}>Live 30 FPS</span>
          </div>
          <div className="cam-box" style={{ border: '2px solid rgba(0, 163, 224, 0.4)' }}>
            <div style={{ textAlign: 'center' }}>
              <span style={{ fontSize: '36px' }}>👤</span>
              <br />
              <span style={{ fontSize: '11px', marginTop: '6px', display: 'block', color: '#E6EDF3', fontWeight: 500 }}>
                Face Verified (98.4%)
                <br />
                <span style={{ color: '#3FB950', fontSize: '10px' }}>Frame Enrolled ✓</span>
              </span>
            </div>
            <div
              style={{
                position: 'absolute',
                top: '8px',
                right: '8px',
                background: '#0D1117',
                border: '1px solid #30363D',
                borderRadius: '4px',
                padding: '3px 7px',
                fontSize: '10px',
                color: '#EF4444',
                display: 'flex',
                alignItems: 'center',
                gap: '5px',
                fontWeight: 700
              }}
            >
              <span className="pulse-dot" style={{ width: '6px', height: '6px', background: '#EF4444' }}></span>
              REC
            </div>
          </div>
        </div>

        {/* Security Telemetry */}
        <div style={{ background: '#0D1117', borderRadius: '8px', padding: '12px 14px', border: '1px solid #30363D' }}>
          <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '.04em', color: '#8B949E', marginBottom: '8px', fontWeight: 600 }}>
            Session Integrity
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', padding: '5px 0', borderBottom: '1px solid #21262D', fontSize: '12px' }}>
            <span style={{ color: '#8B949E' }}>Identity Match</span>
            <span style={{ color: '#3FB950', fontWeight: 600 }}>98.4% Matched</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', padding: '5px 0', borderBottom: '1px solid #21262D', fontSize: '12px' }}>
            <span style={{ color: '#8B949E' }}>Tab Switches</span>
            <span style={{ color: '#3FB950', fontWeight: 600 }}>0 Detected</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', padding: '5px 0', borderBottom: '1px solid #21262D', fontSize: '12px' }}>
            <span style={{ color: '#8B949E' }}>Secondary Screen</span>
            <span style={{ color: '#3FB950', fontWeight: 600 }}>None (Locked)</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', padding: '5px 0', fontSize: '12px' }}>
            <span style={{ color: '#8B949E' }}>Audio Level</span>
            <span style={{ color: '#3FB950', fontWeight: 600 }}>Normal (&lt; 28 dB)</span>
          </div>
        </div>

        {/* Question Map */}
        <div>
          <div className="flex justify-between items-center mb-8">
            <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '.04em', color: '#8B949E', fontWeight: 600 }}>
              Question Grid
            </div>
            <span style={{ fontSize: '11px', color: '#8B949E' }}>{visitedQuestions.size} / 20 Answered</span>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '6px' }}>
            {Array.from({ length: 20 }, (_, i) => {
              const isCurrent = i === currentQIndex;
              const isVisited = visitedQuestions.has(i);
              const isCoding = i < 2;

              let bg = '#161B22';
              let border = '#30363D';
              let color = '#8B949E';

              if (isCurrent) {
                bg = 'var(--sys-cyan)';
                border = 'var(--sys-cyan)';
                color = '#FFFFFF';
              } else if (isVisited) {
                bg = 'rgba(0, 163, 224, 0.15)';
                border = '#0284C7';
                color = '#38BDF8';
              }

              return (
                <div
                  key={i}
                  onClick={() => goToQuestion(i)}
                  style={{
                    aspectRatio: '1',
                    borderRadius: '6px',
                    background: bg,
                    border: `1px solid ${border}`,
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontSize: '11px',
                    fontFamily: "'IBM Plex Mono', monospace",
                    color: color,
                    cursor: 'pointer',
                    fontWeight: 700,
                    position: 'relative'
                  }}
                  title={isCoding ? `Question ${i + 1} (Coding Problem)` : `Question ${i + 1}`}
                >
                  {i + 1}
                  {isCoding && (
                    <span
                      style={{
                        position: 'absolute',
                        top: '2px',
                        right: '3px',
                        fontSize: '7px',
                        color: isCurrent ? '#fff' : '#38BDF8'
                      }}
                    >
                      &lt;/&gt;
                    </span>
                  )}
                </div>
              );
            })}
          </div>
          <div className="flex gap-8 mt-10" style={{ fontSize: '11px', color: '#8B949E', flexWrap: 'wrap' }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
              <span style={{ width: '8px', height: '8px', borderRadius: '2px', background: 'var(--sys-cyan)' }}></span>Current
            </span>
            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
              <span style={{ width: '8px', height: '8px', borderRadius: '2px', background: 'rgba(0,163,224,0.15)', border: '1px solid #0284C7' }}></span>Attempted
            </span>
            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
              <span style={{ width: '8px', height: '8px', borderRadius: '2px', background: '#161B22', border: '1px solid #30363D' }}></span>Pending
            </span>
          </div>
        </div>

        {/* Support Alert */}
        <div style={{ background: 'rgba(0, 163, 224, 0.08)', border: '1px solid rgba(0, 163, 224, 0.25)', borderRadius: '8px', padding: '12px', marginTop: 'auto' }}>
          <div style={{ fontSize: '11px', fontWeight: 600, color: '#38BDF8', marginBottom: '4px' }}>
            SysIntelli AI Proctoring
          </div>
          <div style={{ fontSize: '11px', color: '#8B949E', lineHeight: '1.4' }}>
            Ensure you stay in full screen. Tab switches and secondary audio will be flagged in your integrity score.
          </div>
        </div>
      </div>
    </div>
  );
}
