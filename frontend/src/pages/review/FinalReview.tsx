import React from 'react';
import { useNavigate } from 'react-router-dom';
import { legacyHelpers } from '../../lib/legacy-html';

export default function FinalReview() {
  const navigate = useNavigate();

  const candidates = [
    {name:'Jaswanth Varma',ats:94,assess:92,final:93,risk:'Low',rec:'Strong Hire'},
    {name:'Harika Rao',ats:91,assess:88,final:89,risk:'Low',rec:'Hire'},
    {name:'Priya Sharma',ats:87,assess:86,final:86,risk:'Low',rec:'Hire'},
    {name:'Venkat Raman',ats:84,assess:82,final:83,risk:'Low',rec:'Hire'},
    {name:'Sandeep Kumar',ats:78,assess:72,final:75,risk:'Medium',rec:'Review'},
    {name:'Ananya Reddy',ats:89,assess:85,final:86,risk:'Low',rec:'Hire'},
    {name:'Karthik Raju',ats:75,assess:70,final:72,risk:'Low',rec:'Hold'},
  ];

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Final Weighted Scores</h1>
          <div className="sub">Combined ATS + Assessment + Proctoring scores · ranked for HR decision</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline">📥 Export Report</button>
          <button className="btn btn-primary" onClick={() => navigate('/decisions')}>Proceed to Decisions →</button>
        </div>
      </div>

      <div className="alert alert-indigo mb-20">
        <span className="alert-icon">ℹ️</span>
        <span><b>Scoring Formula:</b> Final Score = (ATS × 20%) + (Assessment × 50%) + (Interview × 30%) — configurable per job. Proctoring flags are shown as risk indicators.</span>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>#</th><th>Candidate</th><th>ATS Score</th><th>Assessment</th><th>Final Score</th><th>Proctoring Risk</th><th>AI Recommendation</th><th></th>
            </tr>
          </thead>
          <tbody>
            {candidates.map((c, i) => (
              <tr key={i}>
                <td className="mono text-slate">{i + 1}</td>
                <td>
                  <div className="name-cell">
                    <div className="mini-avatar">{c.name.split(' ').map((x: string) => x[0]).join('').substring(0, 2).toUpperCase()}</div>
                    {c.name}
                  </div>
                </td>
                <td className="mono"><b>{c.ats}</b>/100</td>
                <td className="mono"><b>{c.assess}</b>/100</td>
                <td>
                  <div className="flex items-center gap-8">
                    <div dangerouslySetInnerHTML={{ __html: legacyHelpers.ring(c.final, 44, 'var(--gold)', false, '') }} />
                    <b className="mono" style={{fontSize: '16px'}}>{c.final}</b>
                  </div>
                </td>
                <td>
                  <span className={`badge ${c.risk === 'Low' ? 'badge-green' : c.risk === 'Medium' ? 'badge-amber' : 'badge-red'}`}>
                    {c.risk} Risk
                  </span>
                </td>
                <td>
                  <span className={`badge ${c.rec === 'Hire' ? 'badge-green' : c.rec === 'Hold' ? 'badge-gold' : 'badge-amber'}`}>
                    {c.rec}
                  </span>
                </td>
                <td>
                  <button className="btn btn-ghost btn-sm">View →</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
