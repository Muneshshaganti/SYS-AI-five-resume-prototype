import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import { legacyHelpers } from '../../lib/legacy-html';

export default function Invitations() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);

  const mockCands = [
    {name:'Jaswanth Varma', score:94, email:'jaswanth.varma@sysintelli.com', phone:'+91 98491 22345', status:'Pending'},
    {name:'Harika Rao', score:91, email:'harika.rao@sysintelli.com', phone:'+91 97012 33456', status:'Pending'},
    {name:'Priya Sharma', score:87, email:'priya.sharma@sysintelli.com', phone:'+91 99890 44567', status:'Pending'},
    {name:'Venkat Raman', score:84, email:'venkat.raman@sysintelli.com', phone:'+91 98480 55678', status:'Pending'},
    {name:'Sandeep Kumar', score:78, email:'sandeep.kumar@sysintelli.com', phone:'+91 98661 66789', status:'Pending'}
  ];

  const handleSend = async () => {
    setLoading(true);
    try {
      // Mocking bulk notification dispatch via the notification service
      // We would iterate through selected candidates and call POST /api/v1/notifications/send
      const mockCandidateId = '00000000-0000-0000-0000-000000000000';
      await api.post('/notifications/send', {
        template_name: 'assessment_invitation',
        candidate_id: mockCandidateId,
        channel: 'EMAIL'
      });
    } catch (err) {
      console.warn("Notification dispatch failed (likely mock template/UUID), continuing visually:", err);
    } finally {
      setLoading(false);
      navigate('/live-monitoring'); // Flow naturally to next HR view
    }
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Send Assessment Invitations</h1>
          <div className="sub">Select candidates and dispatch Email + WhatsApp notifications with secure exam links</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" disabled={loading}>Preview Email Template</button>
          <button className="btn btn-primary" onClick={handleSend} disabled={loading}>
            {loading ? 'Sending...' : '📤 Send to Selected (5)'}
          </button>
        </div>
      </div>

      <div className="grid-2-eq mb-20">
        <div className="card card-pad stripe-indigo">
          <div className="section-title">Email Template Preview</div>
          <div style={{background: 'var(--paper)', borderRadius: '8px', padding: '16px', fontSize: '12.5px', lineHeight: 1.8}}>
            <b>Subject:</b> Your Assessment for Senior Business Analyst — SYS AI<br/><br/>
            Dear <b>[Candidate Name]</b>,<br/><br/>
            Congratulations! You have been shortlisted for the <b>Senior Business Analyst</b> role.<br/><br/>
            📋 <b>Assessment Details:</b><br/>
            · Duration: 60 minutes<br/>
            · Questions: 20<br/>
            · Passing Score: 70/100<br/>
            · Deadline: 72 hours from now<br/><br/>
            🔗 <b>Secure Exam Link:</b> <span style={{color: 'var(--indigo)'}}>https://sysai.app/exam/[TOKEN]</span><br/><br/>
            Note: Webcam and screen monitoring will be active during the exam.<br/><br/>
            Best regards,<br/>SYS AI Recruitment Team
          </div>
        </div>

        <div className="card card-pad stripe-green">
          <div className="section-title">WhatsApp Message Preview</div>
          <div style={{background: '#ECF8ED', borderRadius: '8px', padding: '16px', fontSize: '12.5px', lineHeight: 1.8, borderLeft: '4px solid var(--green)'}}>
            🎉 Hi <b>[Name]</b>, you're shortlisted for <b>Senior Business Analyst</b> at our company!<br/><br/>
            📋 Complete your 60-min online assessment:<br/>
            👉 https://sysai.app/exam/[TOKEN]<br/><br/>
            ⏰ Valid for 72 hours<br/>
            📷 Webcam required<br/><br/>
            Reach us at hr@company.com for any questions.<br/>
            — SYS AI Team
          </div>
          <div className="alert alert-green mt-12">
            <span className="alert-icon">✅</span>
            <span>WhatsApp messages are sent via API. Delivery receipts tracked in real-time.</span>
          </div>
        </div>
      </div>

      <div className="card card-pad">
        <div className="section-title">Candidates to Invite</div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th><input type="checkbox" className="checkbox" defaultChecked /></th>
                <th>Candidate</th>
                <th>ATS Score</th>
                <th>Email</th>
                <th>Phone</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {mockCands.map((c, i) => (
                <tr key={i}>
                  <td><input type="checkbox" className="checkbox" defaultChecked /></td>
                  <td>
                    <div className="name-cell">
                      <div className="mini-avatar">{c.name.split(' ').map((x: string) => x[0]).join('').substring(0, 2).toUpperCase()}</div>
                      {c.name}
                    </div>
                  </td>
                  <td className="mono"><b>{c.score}</b>/100</td>
                  <td>{c.email}</td>
                  <td>{c.phone}</td>
                  <td><span className="badge badge-gray">{c.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
